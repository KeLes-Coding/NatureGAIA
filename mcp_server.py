# -*- coding: utf-8 -*-
"""
MCP Server — 将 LightManus Agent 能力暴露为标准 MCP 工具
工具列表:
  - decompose_task(task, task_id) -> 原子任务列表
  - execute_task(task_id, log_dir) -> 执行结果
  - recall_memory(query) -> 历史记忆列表

运行: python mcp_server.py
"""
import sys
import os
import json

project_root = os.path.dirname(os.path.abspath(__file__))
src_path = os.path.join(project_root, "src")
for p in (project_root, src_path):
    if p not in sys.path:
        sys.path.insert(0, p)

from mcp.server.fastmcp import FastMCP
from src.memory.agent_memory import memory_manager

mcp = FastMCP("NatureGAIA")


@mcp.tool()
def decompose_task(task: str, task_id: str) -> str:
    """
    将复杂任务分解为原子子任务列表。
    返回 JSON 字符串，包含 atomic_tasks 数组。
    """
    from config_loader import ConfigLoader
    from Agent.task_decompose_agent import TaskDecomposer

    config_loader = ConfigLoader()
    td_config = config_loader.get_task_decomposer_config()

    decomposer = TaskDecomposer(
        td_config.get("api_url", ""),
        td_config.get("api_key", ""),
        td_config.get("model", ""),
        td_config.get("proxy", ""),
    )
    log_dir = decomposer.decompose(task, task_id)
    if not log_dir:
        return json.dumps({"error": "分解失败"}, ensure_ascii=False)

    result_file = os.path.join(log_dir, "Task_Split_Original.json")
    try:
        with open(result_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e), "log_dir": log_dir}, ensure_ascii=False)


@mcp.tool()
def execute_task(task_id: str, log_dir: str, task_desc: str = "") -> str:
    """
    执行已分解的任务流程。
    task_id: 任务唯一标识
    log_dir: decompose_task 返回的日志目录路径
    task_desc: 原始任务描述（用于构造 TaskData）
    返回 JSON 字符串，包含 status 和 final_answer。
    """
    from config_loader import ConfigLoader
    from Agent.task_execution_agent import TaskExecutionAgent
    from Agent.task_roader import TaskData
    from src.db.crud import update_task_status

    config_loader = ConfigLoader()
    te_config = config_loader.get_task_executor_config()
    av_config = config_loader.get_answer_validator_config()

    task_data_obj = TaskData(task=task_desc, task_id=task_id)
    try:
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
        final_answer = None
        if executor.task_data:
            final_answer = executor.task_data.get("final_answer")
        status = "success" if success else "failed"
        update_task_status(task_id, status, final_answer)
        return json.dumps({"status": status, "final_answer": final_answer}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"status": "error", "error": str(e)}, ensure_ascii=False)


@mcp.tool()
def recall_memory(query: str) -> str:
    """
    从 Agent 记忆库中检索与 query 相似的历史任务模式。
    返回 JSON 数组，每项包含 key、value、hit_count。
    """
    results = memory_manager.search_similar(query)
    return json.dumps(results, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run()
