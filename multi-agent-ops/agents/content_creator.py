"""Content Creator Agent — generates copy, reports, and content."""

from __future__ import annotations

import json

from core.agent_base import BaseAgent
from models.agent import AgentType


class ContentCreatorAgent(BaseAgent):
    agent_type = AgentType.CONTENT_CREATOR

    async def execute_task(self, task_data: dict) -> str:
        task_title = task_data.get("title", "")
        task_desc = task_data.get("description", "")
        context = task_data.get("result", "")

        prompt = f"""你是一个内容创作专家。请根据以下任务进行内容创作。

任务: {task_title}
详细描述: {task_desc}
参考素材/上下文: {context}

要求：
1. 内容专业、准确、易读
2. 使用 Markdown 格式输出
3. 如果是报告，包含：标题、摘要、正文、结论
4. 如果是文案，注意目标受众和风格

请直接输出创作内容。如果任务需要写入文件，使用 write_file 工具保存。"""

        return await self.think(prompt)

    async def handle_query(self, query: str) -> str:
        prompt = f"作为内容创作专家，请回答以下内容创作相关问题：\n{query}"
        return await self.think(prompt)
