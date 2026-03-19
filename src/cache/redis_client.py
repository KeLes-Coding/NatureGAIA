# -*- coding: utf-8 -*-
"""
Redis 客户端封装
用途1: LLM 响应缓存（TTL=1h），避免重复调用
用途2: 任务状态热存储，供 API 实时查询
"""
import os
import json
import hashlib
from typing import Optional
import redis
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


class RedisClient:
    def __init__(self):
        self._client: Optional[redis.Redis] = None
        self._available = False
        self._connect()

    def _connect(self):
        try:
            self._client = redis.from_url(REDIS_URL, decode_responses=True)
            self._client.ping()
            self._available = True
            print("[Redis] 连接成功")
        except Exception as e:
            print(f"[Redis] 连接失败，缓存功能不可用: {e}")
            self._available = False

    @property
    def available(self) -> bool:
        return self._available

    # --- LLM 缓存 ---
    def get_llm_cache(self, prompt: str) -> Optional[str]:
        if not self._available:
            return None
        key = f"llm_cache:{hashlib.md5(prompt.encode()).hexdigest()}"
        try:
            return self._client.get(key)
        except Exception:
            return None

    def set_llm_cache(self, prompt: str, response: str, ttl: int = 3600):
        if not self._available:
            return
        key = f"llm_cache:{hashlib.md5(prompt.encode()).hexdigest()}"
        try:
            self._client.setex(key, ttl, response)
        except Exception:
            pass

    # --- 任务状态热存储 ---
    def set_task_status(self, task_id: str, status: dict, ttl: int = 86400):
        if not self._available:
            return
        key = f"task_status:{task_id}"
        try:
            self._client.setex(key, ttl, json.dumps(status, ensure_ascii=False))
        except Exception:
            pass

    def get_task_status(self, task_id: str) -> Optional[dict]:
        if not self._available:
            return None
        key = f"task_status:{task_id}"
        try:
            val = self._client.get(key)
            return json.loads(val) if val else None
        except Exception:
            return None

    def delete_task_status(self, task_id: str):
        if not self._available:
            return
        try:
            self._client.delete(f"task_status:{task_id}")
        except Exception:
            pass

    # --- Agent 记忆热缓存 ---
    def set_memory(self, key: str, value: str, ttl: int = 86400):
        if not self._available:
            return
        try:
            self._client.setex(f"memory:{key}", ttl, value)
        except Exception:
            pass

    def get_memory(self, key: str) -> Optional[str]:
        if not self._available:
            return None
        try:
            return self._client.get(f"memory:{key}")
        except Exception:
            return None


# 全局单例
redis_client = RedisClient()
