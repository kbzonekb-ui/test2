"""Executor Agent — file operations, command execution, automation tasks."""

from __future__ import annotations

import json

from core.agent_base import BaseAgent
from models.agent import AgentType


class ExecutorAgent(BaseAgent):
    agent_type = AgentType.EXECUTOR

    async def execute_task(self, task_data: dict) -> str:
        task_title = task_data.get("title", "")
        task_desc = task_data.get("description", "")
        context = task_data.get("result", "")

        prompt = f"""你是一个任务执行专家。请根据以下任务完成具体的执行工作。

任务: {task_title}
详细描述: {task_desc}
已有上下文/中间结果: {context}

可用的文件操作工具:
- read_file: 读取文件内容
- write_file: 写入文件
- list_directory: 列出目录
- delete_file: 删除文件

可用的网络工具:
- http_get: HTTP GET 请求
- http_post: HTTP POST 请求

可用的通知工具:
- send_notification: 发送通知
- send_webhook: 发送 Webhook

请根据任务需求选择合适的工具完成执行，最后输出执行报告（JSON 格式）：
```json
{{
  "executed": true,
  "actions_taken": ["执行的操作列表"],
  "results": {{}},
  "summary": "执行总结"
}}
```"""

        return await self.think(prompt)

    async def handle_query(self, query: str) -> str:
        prompt = f"作为任务执行专家，请回答以下任务执行相关问题：\n{query}"
        return await self.think(prompt)
