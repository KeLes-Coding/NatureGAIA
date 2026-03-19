# -*- coding: utf-8 -*-
"""
ORM 数据模型：Task、AtomicResult、AgentMemory
"""
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, Boolean,
    DateTime, Enum, ForeignKey
)
from src.db.database import Base


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String(50), unique=True, index=True, nullable=False)
    task_desc = Column(Text, nullable=False)
    level = Column(Integer, nullable=True)
    status = Column(
        Enum("pending", "running", "success", "failed"),
        default="pending",
        nullable=False
    )
    final_answer = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Task id={self.task_id} status={self.status}>"


class AtomicResult(Base):
    __tablename__ = "atomic_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String(50), ForeignKey("tasks.task_id"), nullable=False, index=True)
    atomic_id = Column(Integer, nullable=False)
    description = Column(Text, nullable=True)
    answer = Column(Text, nullable=True)
    validated = Column(Boolean, default=False)
    executed_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<AtomicResult task={self.task_id} atomic={self.atomic_id}>"


class AgentMemory(Base):
    __tablename__ = "agent_memory"

    id = Column(Integer, primary_key=True, autoincrement=True)
    memory_key = Column(String(255), unique=True, index=True, nullable=False)
    memory_value = Column(Text, nullable=False)  # JSON 字符串
    memory_type = Column(
        Enum("task_pattern", "error_case", "skill"),
        default="task_pattern"
    )
    hit_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_accessed = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<AgentMemory key={self.memory_key} type={self.memory_type}>"
