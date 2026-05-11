from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    IDLE = "idle"
    BUSY = "busy"
    OFFLINE = "offline"
    ERROR = "error"


class AgentType(str, Enum):
    COORDINATOR = "coordinator"
    DATA_ANALYST = "data_analyst"
    MONITOR = "monitor"
    EXECUTOR = "executor"
    CONTENT_CREATOR = "content_creator"


class AgentInfo(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:8])
    name: str
    agent_type: AgentType
    description: str = ""
    status: AgentStatus = AgentStatus.IDLE
    current_task_id: Optional[str] = None
    tasks_completed: int = 0
    tasks_failed: int = 0
    last_active: datetime = Field(default_factory=datetime.now)
