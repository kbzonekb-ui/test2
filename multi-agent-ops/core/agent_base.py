from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime
from typing import Any

from core.message_bus import MessageBus
from core.memory import SharedMemory
from core.tool_registry import ToolRegistry
from models.agent import AgentInfo, AgentStatus, AgentType
from models.database import save_agent_state, save_event
from utils.llm_client import LLMClient
from utils.logger import setup_logger


class BaseAgent:
    agent_type: AgentType

    def __init__(
        self,
        agent_info: AgentInfo,
        llm_client: LLMClient,
        message_bus: MessageBus,
        tool_registry: ToolRegistry,
        shared_memory: SharedMemory,
        system_prompt: str = "",
        model: str = "gpt-4o",
        temperature: float = 0.7,
    ):
        self.info = agent_info
        self.llm = llm_client
        self.bus = message_bus
        self.tools = tool_registry
        self.memory = shared_memory
        self.system_prompt = system_prompt
        self.model = model
        self.temperature = temperature
        self.logger = setup_logger(f"agent.{agent_info.name}")
        self._running = False
        self._task_queue: asyncio.Queue = asyncio.Queue()

    async def start(self):
        self._running = True
        self.info.status = AgentStatus.IDLE
        await self.bus.subscribe(f"task.assign.{self.info.id}", self._on_task_assigned)
        await self.bus.subscribe(f"agent.query.{self.info.id}", self._on_query)
        await self._update_state()
        self.logger.info(f"Agent [{self.info.name}] started, type={self.info.agent_type.value}")

    async def stop(self):
        self._running = False
        self.info.status = AgentStatus.OFFLINE
        await self._update_state()
        self.logger.info(f"Agent [{self.info.name}] stopped")

    async def _on_task_assigned(self, topic: str, message: dict):
        task_data = message["data"]
        await self._task_queue.put(task_data)

    async def _on_query(self, topic: str, message: dict):
        query_data = message["data"]
        response = await self.handle_query(query_data.get("query", ""))
        await self.bus.publish(
            f"agent.response.{self.info.id}",
            {"query": query_data, "response": response, "agent": self.info.model_dump()},
        )

    async def run_loop(self):
        while self._running:
            try:
                task_data = await asyncio.wait_for(self._task_queue.get(), timeout=1.0)
                await self._process_task(task_data)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.logger.error(f"Agent [{self.info.name}] error: {e}")

    async def _process_task(self, task_data: dict):
        self.info.status = AgentStatus.BUSY
        self.info.current_task_id = task_data.get("id", "")
        self.info.last_active = datetime.now()
        await self._update_state()
        await self.bus.publish("agent.status", self.info.model_dump())
        await save_event("INFO", self.info.name, f"Processing task: {task_data.get('title', '')}")

        try:
            result = await self.execute_task(task_data)
            await self.bus.publish(
                "task.complete",
                {"task_id": task_data["id"], "agent_id": self.info.id, "result": result},
            )
            self.info.tasks_completed += 1
            self.info.status = AgentStatus.IDLE
            self.info.current_task_id = None
            await save_event(
                "INFO", self.info.name, f"Task completed: {task_data.get('title', '')}",
            )
        except Exception as e:
            await self.bus.publish(
                "task.failed",
                {"task_id": task_data["id"], "agent_id": self.info.id, "error": str(e)},
            )
            self.info.tasks_failed += 1
            self.info.status = AgentStatus.ERROR
            self.logger.error(f"Agent [{self.info.name}] task failed: {e}")

        self.info.last_active = datetime.now()
        await self._update_state()

    async def execute_task(self, task_data: dict) -> str:
        raise NotImplementedError

    async def handle_query(self, query: str) -> str:
        return f"Agent {self.info.name}: received query '{query}'"

    async def think(self, prompt: str, context: str = "") -> str:
        messages = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        if context:
            messages.append({"role": "user", "content": f"上下文信息:\n{context}\n\n任务:\n{prompt}"})
        else:
            messages.append({"role": "user", "content": prompt})

        tool_map = self.tools.get_tool_map()
        callable_map = self.tools.get_callable_map()

        start = time.time()
        content = await self.llm.chat_with_tool_loop(
            messages=messages, tool_map=callable_map, model=self.model,
        )
        elapsed = time.time() - start
        self.logger.info(f"Agent [{self.info.name}] thought for {elapsed:.2f}s")
        return content

    async def _update_state(self):
        await save_agent_state({
            "id": self.info.id,
            "name": self.info.name,
            "agent_type": self.info.agent_type.value,
            "description": self.info.description,
            "status": self.info.status.value,
            "current_task_id": self.info.current_task_id,
            "tasks_completed": self.info.tasks_completed,
            "tasks_failed": self.info.tasks_failed,
            "last_active": self.info.last_active.isoformat(),
        })

    def to_dict(self) -> dict:
        return self.info.model_dump()
