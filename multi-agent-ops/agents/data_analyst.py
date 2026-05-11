"""Data Analyst Agent — processes data, runs analysis, generates reports."""

from __future__ import annotations

import json

from core.agent_base import BaseAgent
from models.agent import AgentType


class DataAnalystAgent(BaseAgent):
    agent_type = AgentType.DATA_ANALYST

    async def execute_task(self, task_data: dict) -> str:
        task_title = task_data.get("title", "")
        task_desc = task_data.get("description", "")
        context = task_data.get("result", "")

        prompt = f"""你是一个数据分析专家。请根据以下任务进行数据分析工作。

任务: {task_title}
详细描述: {task_desc}
已有上下文/数据: {context}

请使用可用工具完成以下工作（按需）：
1. 如果任务涉及文件数据，使用 analyze_csv 或 analyze_json 读取数据
2. 使用 aggregate_data 和 filter_data 进行数据处理
3. 汇总分析结果，给出结论和建议

请用中文输出结构化的分析报告，包含：
- 数据概览
- 关键发现
- 数值统计（如有）
- 建议"""

        return await self.think(prompt)

    async def handle_query(self, query: str) -> str:
        prompt = f"作为数据分析专家，请回答以下数据分析相关问题：\n{query}"
        return await self.think(prompt)
