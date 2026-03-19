# -*- coding: utf-8 -*-
"""
持久化记忆管理器
二级存储：Redis（热数据，TTL=24h）+ MySQL（冷数据，永久）
两层记忆：宏观层（task_pattern）+ 微观层（skill）+ 失败案例（error_case）
"""
import json
import re
import hashlib
from datetime import datetime
from typing import Optional, List, Dict

from sqlalchemy import or_

from src.cache.redis_client import redis_client
from src.db.database import SessionLocal
from src.db.models import AgentMemory

MEMORY_TTL = 86400
SEARCH_CACHE_TTL = 3600

_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "shall", "can", "to", "of", "in", "on",
    "at", "by", "for", "with", "about", "from", "and", "but", "or",
    "not", "that", "this", "what", "which", "who", "how", "when",
    "where", "all", "any", "it", "its", "if", "as", "use", "get",
    "find", "make", "give", "take", "come", "go", "see", "know",
}


def _extract_keywords(text: str, top_n: int = 5) -> List[str]:
    words = re.split(r"[\s\W]+", text.lower())
    seen: set = set()
    keywords: List[str] = []
    for w in words:
        if len(w) >= 3 and w not in _STOPWORDS and w not in seen:
            seen.add(w)
            keywords.append(w)
            if len(keywords) >= top_n:
                break
    return keywords


class AgentMemoryManager:
    def remember(self, key: str, value: dict, memory_type: str = "task_pattern"):
        """写入记忆：MySQL 持久 + Redis 热缓存"""
        value_str = json.dumps(value, ensure_ascii=False)
        redis_client.set_memory(key, value_str, ttl=MEMORY_TTL)
        db = SessionLocal()
        try:
            record = db.query(AgentMemory).filter(AgentMemory.memory_key == key).first()
            if record:
                record.memory_value = value_str
                record.memory_type = memory_type
                record.last_accessed = datetime.utcnow()
            else:
                record = AgentMemory(
                    memory_key=key,
                    memory_value=value_str,
                    memory_type=memory_type,
                )
                db.add(record)
            db.commit()
        except Exception as e:
            db.rollback()
            print(f"[Memory] 写入失败: {e}")
        finally:
            db.close()

    def recall(self, key: str) -> Optional[dict]:
        """读取记忆：先查 Redis，miss 则查 MySQL 并回写"""
        cached = redis_client.get_memory(key)
        if cached:
            try:
                return json.loads(cached)
            except Exception:
                pass
        db = SessionLocal()
        try:
            record = db.query(AgentMemory).filter(AgentMemory.memory_key == key).first()
            if record:
                record.hit_count += 1
                record.last_accessed = datetime.utcnow()
                db.commit()
                value = json.loads(record.memory_value)
                redis_client.set_memory(key, record.memory_value, ttl=MEMORY_TTL)
                return value
        except Exception as e:
            print(f"[Memory] 读取失败: {e}")
        finally:
            db.close()
        return None

    def search_similar(self, task_desc: str, memory_type: str = "task_pattern",
                       top_n: int = 3) -> List[Dict]:
        """OR LIKE 匹配关键词 + Python 层按命中数重排，结果 Redis 缓存 1h"""
        keywords = _extract_keywords(task_desc)
        if not keywords:
            return []

        cache_key = "search:" + hashlib.md5(
            f"{task_desc}{memory_type}".encode()
        ).hexdigest()
        cached = redis_client.get_memory(cache_key)
        if cached:
            try:
                return json.loads(cached)
            except Exception:
                pass

        db = SessionLocal()
        results: List[Dict] = []
        try:
            filters = [AgentMemory.memory_key.contains(kw) for kw in keywords]
            records = db.query(AgentMemory).filter(
                AgentMemory.memory_type == memory_type,
                or_(*filters)
            ).limit(20).all()

            scored = sorted(
                records,
                key=lambda r: sum(kw in r.memory_key for kw in keywords),
                reverse=True,
            )
            for r in scored[:top_n]:
                try:
                    results.append({
                        "key": r.memory_key,
                        "value": json.loads(r.memory_value),
                        "hit_count": r.hit_count,
                    })
                except Exception:
                    pass
        except Exception as e:
            print(f"[Memory] 搜索失败: {e}")
        finally:
            db.close()

        if results:
            redis_client.set_memory(
                cache_key,
                json.dumps(results, ensure_ascii=False),
                ttl=SEARCH_CACHE_TTL,
            )
        return results

    def remember_macro(self, task_id: str, task_desc: str, level,
                       final_answer: str, atomic_tasks: list):
        """写宏观记忆（task_pattern）：全部原子任务成功后调用"""
        keywords = _extract_keywords(task_desc)
        agent_sequence = list(dict.fromkeys(
            t.get("atomic_tasks_agent", "")
            for t in atomic_tasks
            if isinstance(t, dict) and t.get("atomic_tasks_agent")
        ))
        key = "macro:{}_{}".format("_".join(keywords[:3]), task_id)
        value = {
            "task_id": task_id,
            "task_desc": task_desc,
            "level": level,
            "final_answer": final_answer,
            "atomic_count": len(atomic_tasks),
            "agent_sequence": agent_sequence,
            "keywords": keywords,
            "success_rate": 1.0,
        }
        self.remember(key, value, "task_pattern")

    def remember_skill(self, task_id: str, atomic_id: int, desc: str,
                       answer: str, agent_type: str, keywords: List[str],
                       extra: Optional[Dict] = None):
        """写微观记忆（skill）：单个原子任务验证通过后调用。
        extra 可传入 agent 特有的执行细节（如 Jarvis 的 run_analytics、action_sequence）。
        """
        kw_str = "_".join(keywords[:2]) if keywords else "general"
        key = f"micro:{agent_type}:{kw_str}_{task_id}_{atomic_id}"
        value = {
            "task_id": task_id,
            "atomic_id": atomic_id,
            "description": desc,
            "answer": answer,
            "agent_type": agent_type,
            "validated": True,
            "keywords": keywords,
        }
        if extra:
            value.update(extra)
        self.remember(key, value, "skill")

    def remember_error(self, task_id: str, atomic_id: int, desc: str,
                       wrong_answer: str, fail_reason: str,
                       agent_type: str, keywords: List[str]):
        """写失败案例（error_case）：单个原子任务验证失败后调用"""
        kw_str = "_".join(keywords[:2]) if keywords else "general"
        key = f"error:{agent_type}:{kw_str}_{task_id}_{atomic_id}"
        value = {
            "task_id": task_id,
            "atomic_id": atomic_id,
            "description": desc,
            "wrong_answer": wrong_answer,
            "fail_reason": fail_reason,
            "agent_type": agent_type,
            "validated": False,
            "keywords": keywords,
        }
        self.remember(key, value, "error_case")


memory_manager = AgentMemoryManager()
