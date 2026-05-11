"""Central Orchestrator — coordinates agents, manages workflow lifecycle."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from core.agent_base import BaseAgent
from core.message_bus import MessageBus
from models.agent import AgentInfo, AgentStatus
from models.database import save_event, save_task
from models.task import Task, TaskStatus, SubTask


class Orchestrator:
    def __init__(self, message_bus: MessageBus):
        self.bus = message_bus
        self.agents: dict[str, BaseAgent] = {}
        self.agent_infos: list[dict] = []
        self.tasks: dict[str, Task] = {}
        self._running = False
        self._agent_tasks: dict[str, asyncio.Task] = {}
        self._event_handlers: list[callable] = []

    def register_agent(self, agent: BaseAgent):
        self.agents[agent.info.id] = agent
        self.agent_infos.append({
            "id": agent.info.id,
            "name": agent.info.name,
            "agent_type": agent.info.agent_type.value,
            "description": agent.info.description,
        })

    def on_event(self, handler: callable):
        self._event_handlers.append(handler)

    async def start(self):
        self._running = True
        for agent in self.agents.values():
            await agent.start()
            self._agent_tasks[agent.info.id] = asyncio.create_task(agent.run_loop())

        await self.bus.subscribe("task.submitted", self._on_task_submitted)
        await self.bus.subscribe("task.complete", self._on_subtask_complete)
        await self.bus.subscribe("task.failed", self._on_subtask_failed)
        await self.bus.subscribe("alert", self._on_alert)
        await self.bus.subscribe("agent.status", self._on_agent_status_change)

        await save_event("INFO", "Orchestrator", f"Started with {len(self.agents)} agents")

    async def stop(self):
        self._running = False
        for task in self._agent_tasks.values():
            task.cancel()
        for agent in self.agents.values():
            await agent.stop()

    async def submit_task(self, title: str, description: str, priority: str = "normal") -> Task:
        task = Task(
            title=title,
            description=description,
            priority=priority,
        )
        self.tasks[task.id] = task
        await save_event("INFO", "Orchestrator", f"Task submitted: {title} [{task.id}]")
        await self.bus.publish("task.submitted", task.model_dump())
        return task

    async def _on_task_submitted(self, topic: str, message: dict):
        task_data = message["data"]
        task_id = task_data["id"]
        if task_id in self.tasks:
            self.tasks[task_id].status = TaskStatus.DECOMPOSING
            await self._update_task(task_id)
            await self._emit_event("task_updated", self.tasks[task_id].model_dump())

            coordinator = self._find_coordinator()
            if coordinator:
                self.tasks[task_id].status = TaskStatus.IN_PROGRESS
                await self.bus.publish(
                    f"task.assign.{coordinator.info.id}",
                    task_data,
                )
                await self._update_task(task_id)

    async def _on_subtask_complete(self, topic: str, message: dict):
        data = message["data"]
        task_id = data.get("task_id", "")
        agent_id = data.get("agent_id", "")
        result = data.get("result", "")

        agent = self.agents.get(agent_id)
        agent_name = agent.info.name if agent else agent_id

        await save_event("INFO", "Orchestrator", f"Subtask completed by {agent_name}: {task_id}")

        for task in self.tasks.values():
            for st in task.sub_tasks:
                if st.id == task_id:
                    st.status = TaskStatus.COMPLETED
                    st.result = result
                    st.completed_at = datetime.now()
                    await self._update_task(task.id)
                    await self._emit_event("task_updated", task.model_dump())
                    self._check_task_completion(task)
                    return

    async def _on_subtask_failed(self, topic: str, message: dict):
        data = message["data"]
        task_id = data.get("task_id", "")
        error = data.get("error", "Unknown error")

        await save_event("ERROR", "Orchestrator", f"Subtask failed: {task_id} — {error}")

        for task in self.tasks.values():
            for st in task.sub_tasks:
                if st.id == task_id:
                    st.status = TaskStatus.FAILED
                    st.error = error
                    await self._update_task(task.id)
                    await self._emit_event("task_updated", task.model_dump())
                    return

    async def _on_alert(self, topic: str, message: dict):
        alert_data = message["data"]
        await self._emit_event("alert", alert_data)

    async def _on_agent_status_change(self, topic: str, message: dict):
        agent_data = message["data"]
        await self._emit_event("agent_updated", agent_data)

    def _check_task_completion(self, task: Task):
        all_done = all(
            st.status in (TaskStatus.COMPLETED, TaskStatus.FAILED)
            for st in task.sub_tasks
        )
        if all_done and task.sub_tasks:
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()
            results = []
            for st in task.sub_tasks:
                if st.result:
                    results.append(f"[{st.title}] {st.result[:300]}")
            task.result_summary = "\n---\n".join(results)
            asyncio.create_task(self._handle_task_completion(task))

    async def _handle_task_completion(self, task: Task):
        await save_event("INFO", "Orchestrator", f"Task completed: {task.title} [{task.id}]")
        await self._update_task(task.id)
        await self._emit_event("task_updated", task.model_dump())

    async def _update_task(self, task_id: str):
        task = self.tasks.get(task_id)
        if task:
            task.updated_at = datetime.now()
            await save_task({
                "id": task.id,
                "title": task.title,
                "description": task.description,
                "priority": task.priority.value,
                "status": task.status.value,
                "sub_tasks": [st.model_dump() for st in task.sub_tasks],
                "result_summary": task.result_summary,
                "created_at": task.created_at.isoformat(),
                "updated_at": task.updated_at.isoformat(),
                "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            })

    async def _emit_event(self, event_type: str, data: Any):
        for handler in self._event_handlers:
            try:
                await handler(event_type, data)
            except Exception:
                pass

    def _find_coordinator(self) -> BaseAgent | None:
        for agent in self.agents.values():
            if agent.info.agent_type.value == "coordinator":
                return agent
        return next(iter(self.agents.values()), None)

    def get_all_agents(self) -> list[dict]:
        return [a.to_dict() for a in self.agents.values()]

    def get_all_tasks(self) -> list[dict]:
        return sorted(
            [t.model_dump() for t in self.tasks.values()],
            key=lambda x: x["created_at"],
            reverse=True,
        )

    def get_system_stats(self) -> dict:
        agents = self.get_all_agents()
        return {
            "agent_count": len(agents),
            "agents": agents,
            "active_tasks": sum(1 for t in self.tasks.values() if t.status == TaskStatus.IN_PROGRESS),
            "completed_tasks": sum(1 for t in self.tasks.values() if t.status == TaskStatus.COMPLETED),
            "failed_tasks": sum(1 for t in self.tasks.values() if t.status == TaskStatus.FAILED),
            "bus_stats": self.bus.get_stats(),
        }
