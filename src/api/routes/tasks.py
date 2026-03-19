# -*- coding: utf-8 -*-
"""任务相关 REST 接口"""
import asyncio
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from src.db.database import get_db
from src.db.models import Task, AtomicResult
from src.cache.redis_client import redis_client
from src.api.schemas import (
    TaskCreate, TaskStatusResponse, TaskResultResponse,
    AtomicResultResponse, TaskListItem
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _run_agent(task_id: str, task_desc: str, level: Optional[int]):
    """后台执行 Agent 流程（同步包装）"""
    import sys, os
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    src_path = os.path.join(project_root, "src")
    if src_path not in sys.path:
        sys.path.insert(0, src_path)

    from src.db.crud import save_task, update_task_status
    from src.config_loader import ConfigLoader

    redis_client.set_task_status(task_id, {"status": "running", "current_step": 0})
    update_task_status(task_id, "running")

    try:
        config_loader = ConfigLoader()
        td_config = config_loader.get_task_decomposer_config()
        te_config = config_loader.get_task_executor_config()
        av_config = config_loader.get_answer_validator_config()

        from Agent.task_decompose_agent import TaskDecomposer
        from Agent.task_execution_agent import TaskExecutionAgent
        from Agent.task_roader import TaskData

        decomposer = TaskDecomposer(
            td_config.get("api_url", ""),
            td_config.get("api_key", ""),
            td_config.get("model", ""),
            td_config.get("proxy", ""),
        )
        task_data_obj = TaskData(task=task_desc, task_id=task_id, level=level)
        log_dir = decomposer.decompose(task_desc, task_id)

        if not log_dir:
            update_task_status(task_id, "failed")
            redis_client.set_task_status(task_id, {"status": "failed"})
            return

        executor = TaskExecutionAgent(
            api_url=te_config.get("api_url", ""),
            api_key=te_config.get("api_key", ""),
            original_task_data=task_data_obj,
            model=te_config.get("model", ""),
            proxy=te_config.get("proxy", ""),
            av_api_url=av_config.get("api_url", ""),
            av_api_key=av_config.get("api_key", ""),
            av_model=av_config.get("model", ""),
        )
        success = executor.execute_task_flow(log_dir)
        final_status = "success" if success else "failed"
        final_answer = None
        if success and executor.task_data:
            final_answer = executor.task_data.get("final_answer")
        update_task_status(task_id, final_status, final_answer)
        redis_client.set_task_status(task_id, {"status": final_status})
    except Exception as e:
        print(f"[API] 后台任务执行异常: {e}")
        update_task_status(task_id, "failed")
        redis_client.set_task_status(task_id, {"status": "failed", "error": str(e)})


@router.post("", response_model=TaskStatusResponse, status_code=202)
def submit_task(body: TaskCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    existing = db.query(Task).filter(Task.task_id == body.task_id).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"task_id '{body.task_id}' 已存在")
    from src.db.crud import save_task
    save_task(body.task_id, body.task, body.level)
    background_tasks.add_task(_run_agent, body.task_id, body.task, body.level)
    return TaskStatusResponse(task_id=body.task_id, status="pending")


@router.get("", response_model=List[TaskListItem])
def list_tasks(skip: int = 0, limit: int = 20, db: Session = Depends(get_db)):
    return db.query(Task).offset(skip).limit(limit).all()


@router.get("/{task_id}", response_model=TaskStatusResponse)
def get_task_status(task_id: str):
    cached = redis_client.get_task_status(task_id)
    if cached:
        return TaskStatusResponse(
            task_id=task_id,
            status=cached.get("status", "unknown"),
            current_step=cached.get("current_step"),
        )
    raise HTTPException(status_code=404, detail="任务不存在或状态已过期")


@router.get("/{task_id}/result", response_model=TaskResultResponse)
def get_task_result(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.task_id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return TaskResultResponse(
        task_id=task.task_id,
        status=task.status,
        final_answer=task.final_answer,
        level=task.level,
    )


@router.get("/{task_id}/atomics", response_model=List[AtomicResultResponse])
def get_atomic_results(task_id: str, db: Session = Depends(get_db)):
    results = db.query(AtomicResult).filter(AtomicResult.task_id == task_id).all()
    return results
