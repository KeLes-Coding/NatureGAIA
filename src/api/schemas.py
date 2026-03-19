# -*- coding: utf-8 -*-
"""Pydantic 请求/响应模型"""
from typing import Optional, List
from pydantic import BaseModel


class TaskCreate(BaseModel):
    task: str
    task_id: str
    level: Optional[int] = None


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    current_step: Optional[int] = None


class TaskResultResponse(BaseModel):
    task_id: str
    status: str
    final_answer: Optional[str] = None
    level: Optional[int] = None


class AtomicResultResponse(BaseModel):
    atomic_id: int
    description: Optional[str]
    answer: Optional[str]
    validated: bool

    class Config:
        from_attributes = True


class TaskListItem(BaseModel):
    task_id: str
    task_desc: str
    status: str
    level: Optional[int]

    class Config:
        from_attributes = True


class MemoryItem(BaseModel):
    key: str
    value: dict
    hit_count: int
