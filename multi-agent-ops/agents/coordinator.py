"""Coordinator Agent — decomposes tasks using LLM and routes to specialized agents."""

from __future__ import annotations

import json

from core.agent_base import BaseAgent
from models.agent import AgentStatus, AgentType
from models.task import SubTask


class CoordinatorAgent(BaseAgent):
    agent_type = AgentType.COORDINATOR

    def __init__(self, *args, available_agents: list[dict] | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.available_agents = available_agents or []

    async def execute_task(self, task_data: dict) -> str:
        task_title = task_data.get("title", "")
        task_desc = task_data.get("description", "")

        agent_descriptions = "\n".join(
            f"- {a['id']}: {a['name']} ({a['agent_type']}) — {a.get('description', '')}"
            for a in self.available_agents
        )

        prompt = f"""你是一个任务协调专家。请分析以下运营任务，将其分解为子任务，并分配给最合适的 Agent。

可用 Agent:
{agent_descriptions}

任务标题: {task_title}
任务描述: {task_desc}

请以 JSON 格式输出子任务列表:
```json
[
  {{
    "title": "子任务标题",
    "description": "子任务详细描述",
    "agent_type": "data_analyst|monitor|executor|content_creator",
    "priority": "high|normal|low"
  }}
]
```

规则:
1. 每个子任务必须指派给一个合适的 Agent
2. 子任务数量 1-5 个
3. 输出必须是合法 JSON 数组
4. agent_type 只能是可用 Agent 列表中的类型"""

        response = await self.think(prompt)

        sub_tasks = self._parse_subtasks(response, task_data["id"])
        task_data["sub_tasks"] = [
            {
                "id": st.id,
                "parent_id": st.parent_id,
                "title": st.title,
                "description": st.description,
                "agent_type": st.agent_type,
                "status": st.status.value,
                "result": None,
                "error": None,
            }
            for st in sub_tasks
        ]

        await self.bus.publish("task.decomposed", task_data)

        for st in sub_tasks:
            target_agent = self._find_agent(st.agent_type)
            if target_agent:
                await self.bus.publish(
                    f"task.assign.{target_agent['id']}",
                    {**st.model_dump(), "parent_task_title": task_title},
                )
                self.logger.info(f"Assigned subtask '{st.title}' -> {target_agent['name']}")

        return json.dumps(
            {
                "decomposed": True,
                "sub_task_count": len(sub_tasks),
                "sub_tasks": [st.model_dump() for st in sub_tasks],
            },
            ensure_ascii=False,
        )

    async def handle_query(self, query: str) -> str:
        prompt = f"作为任务协调专家，请回答以下关于系统运营和任务管理的问题：\n{query}"
        return await self.think(prompt)

    def _parse_subtasks(self, llm_response: str, parent_id: str) -> list[SubTask]:
        try:
            json_str = llm_response
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0]
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0]

            items = json.loads(json_str.strip())
            valid_types = {a["agent_type"] for a in self.available_agents}

            sub_tasks = []
            for item in items:
                agent_type = item.get("agent_type", "executor")
                if agent_type not in valid_types:
                    agent_type = "executor"
                st = SubTask(
                    parent_id=parent_id,
                    title=item["title"],
                    description=item.get("description", ""),
                    agent_type=agent_type,
                )
                sub_tasks.append(st)
            return sub_tasks
        except (json.JSONDecodeError, KeyError) as e:
            self.logger.warning(f"Failed to parse subtasks from LLM response: {e}")
            return [
                SubTask(
                    parent_id=parent_id,
                    title="执行任务",
                    description=llm_response[:200],
                    agent_type="executor",
                )
            ]

    def _find_agent(self, agent_type: str) -> dict | None:
        for a in self.available_agents:
            if a.get("agent_type") == agent_type:
                return a
        return self.available_agents[0] if self.available_agents else None
