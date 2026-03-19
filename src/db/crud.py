# -*- coding: utf-8 -*-
"""
数据库操作辅助函数，供 Agent 模块调用
"""
from datetime import datetime
from typing import Optional
from src.db.database import SessionLocal
from src.db.models import Task, AtomicResult


def save_task(task_id: str, task_desc: str, level: Optional[int] = None):
    db = SessionLocal()
    try:
        existing = db.query(Task).filter(Task.task_id == task_id).first()
        if not existing:
            db.add(Task(task_id=task_id, task_desc=task_desc, level=level, status="pending"))
            db.commit()
    except Exception as e:
        db.rollback()
        print(f"[DB] save_task 失败: {e}")
    finally:
        db.close()


def update_task_status(task_id: str, status: str, final_answer: Optional[str] = None):
    db = SessionLocal()
    try:
        task = db.query(Task).filter(Task.task_id == task_id).first()
        if task:
            task.status = status
            task.updated_at = datetime.utcnow()
            if final_answer is not None:
                task.final_answer = final_answer
            db.commit()
    except Exception as e:
        db.rollback()
        print(f"[DB] update_task_status 失败: {e}")
    finally:
        db.close()


def save_atomic_result(task_id: str, atomic_id: int, description: str,
                       answer: Optional[str] = None, validated: bool = False):
    db = SessionLocal()
    try:
        db.add(AtomicResult(
            task_id=task_id,
            atomic_id=atomic_id,
            description=description,
            answer=answer,
            validated=validated,
        ))
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[DB] save_atomic_result 失败: {e}")
    finally:
        db.close()
