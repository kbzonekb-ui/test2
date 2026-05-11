"""Monitor Agent — system health checks, resource monitoring, alerting."""

from __future__ import annotations

import json

from core.agent_base import BaseAgent
from models.agent import AgentType


class MonitorAgent(BaseAgent):
    agent_type = AgentType.MONITOR

    async def execute_task(self, task_data: dict) -> str:
        task_title = task_data.get("title", "")
        task_desc = task_data.get("description", "")

        prompt = f"""你是一个系统监控专家。请根据以下任务进行系统监控和巡检。

任务: {task_title}
详细描述: {task_desc}

请使用可用工具：
1. get_system_overview — 获取系统整体健康状态
2. get_cpu_info — 检查 CPU 使用率
3. get_memory_info — 检查内存状态
4. get_disk_info — 检查磁盘使用
5. get_top_processes — 查看资源占用最高的进程

然后根据收集到的数据，以 JSON 格式输出监控报告：
```json
{{
  "status": "healthy|warning|critical",
  "summary": "一句话总结",
  "issues": ["发现的问题列表"],
  "metrics": {{"cpu_percent": 0, "memory_percent": 0, "disk_percent": 0}},
  "recommendations": ["建议列表"]
}}
```"""

        result = await self.think(prompt)

        try:
            if "```json" in result:
                json_str = result.split("```json")[1].split("```")[0]
                report = json.loads(json_str)
            else:
                report = json.loads(result)

            status = report.get("status", "unknown")
            if status == "critical":
                await self.bus.publish(
                    "alert",
                    {
                        "level": "critical",
                        "source": self.info.name,
                        "message": report.get("summary", "Critical system issue detected"),
                        "report": report,
                    },
                )
        except json.JSONDecodeError:
            pass

        return result

    async def handle_query(self, query: str) -> str:
        prompt = f"作为系统监控专家，请回答以下系统监控相关问题：\n{query}"
        return await self.think(prompt)
