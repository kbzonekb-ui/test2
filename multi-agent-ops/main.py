"""Multi-Agent Collaborative Operations Automation System — Entry Point."""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import yaml
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse

from core.message_bus import MessageBus
from core.memory import SharedMemory
from core.tool_registry import ToolRegistry
from core.orchestrator import Orchestrator
from models.agent import AgentInfo, AgentType
from models.database import init_db, set_db_path, save_event, load_recent_events, load_all_tasks
from models.task import TaskCreateRequest
from utils.llm_client import LLMClient
from utils.logger import setup_logger

# ── Configuration ──────────────────────────────────────────
BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.yaml"


def load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


config = load_config()
logger = setup_logger(
    level=config.get("logging", {}).get("level", "INFO"),
    log_file=config.get("logging", {}).get("file", "logs/system.log"),
)

# ── Global components ──────────────────────────────────────
message_bus = MessageBus()
shared_memory = SharedMemory(
    max_entries=config.get("memory", {}).get("max_entries", 1000),
    ttl_seconds=config.get("memory", {}).get("ttl_seconds", 3600),
)
tool_registry = ToolRegistry()
llm_client = LLMClient(config.get("llm", {}))
orchestrator = Orchestrator(message_bus)

# WebSocket connections for real-time dashboard
_ws_clients: list[WebSocket] = []


# ── Tool Registration ──────────────────────────────────────
def register_all_tools():
    from tools.file_ops import TOOL_DEFINITIONS as FILE_TOOLS
    from tools.web_search import TOOL_DEFINITIONS as WEB_TOOLS
    from tools.data_processing import TOOL_DEFINITIONS as DATA_TOOLS
    from tools.notification import TOOL_DEFINITIONS as NOTIFY_TOOLS
    from tools.system_monitor import TOOL_DEFINITIONS as MONITOR_TOOLS

    for tools in [FILE_TOOLS, WEB_TOOLS, DATA_TOOLS, NOTIFY_TOOLS, MONITOR_TOOLS]:
        for tool in tools:
            tool_registry.register(
                name=tool["name"],
                func=tool["func"],
                description=tool["description"],
                parameters=tool["parameters"],
            )
    logger.info(f"Registered {len(tool_registry.list_all())} tools")


# ── Agent Factory ──────────────────────────────────────────
def create_agent(agent_type: AgentType, agent_cfg: dict) -> Any:
    from agents.coordinator import CoordinatorAgent
    from agents.data_analyst import DataAnalystAgent
    from agents.monitor import MonitorAgent
    from agents.executor import ExecutorAgent
    from agents.content_creator import ContentCreatorAgent

    agent_classes = {
        AgentType.COORDINATOR: CoordinatorAgent,
        AgentType.DATA_ANALYST: DataAnalystAgent,
        AgentType.MONITOR: MonitorAgent,
        AgentType.EXECUTOR: ExecutorAgent,
        AgentType.CONTENT_CREATOR: ContentCreatorAgent,
    }

    info = AgentInfo(
        name=agent_cfg.get("name", agent_type.value),
        agent_type=agent_type,
        description=agent_cfg.get("description", ""),
    )

    system_prompts = {
        AgentType.COORDINATOR: "你是一个专业的任务协调专家。你要分析任务需求，将复杂任务分解为可执行的子任务，并分配给最合适的专业 Agent。",
        AgentType.DATA_ANALYST: "你是一个资深的数据分析师。你擅长处理结构化和非结构化数据，提取洞察，生成数据报告。请使用可用的数据分析工具。",
        AgentType.MONITOR: "你是一个系统监控工程师。你需要定期巡检系统状态，发现异常及时告警。请使用系统监控工具获取实时数据。",
        AgentType.EXECUTOR: "你是一个高效的任务执行者。你负责文件操作、网络请求、命令执行等具体工作。请使用可用工具完成任务。",
        AgentType.CONTENT_CREATOR: "你是一个专业的内容创作者。你擅长撰写报告、文案、营销内容和各类文档。创作内容要专业、准确、有吸引力。",
    }

    agent_class = agent_classes[agent_type]
    kwargs = {
        "agent_info": info,
        "llm_client": llm_client,
        "message_bus": message_bus,
        "tool_registry": tool_registry,
        "shared_memory": shared_memory,
        "system_prompt": system_prompts.get(agent_type, ""),
        "model": agent_cfg.get("model", config["llm"]["model"]),
        "temperature": agent_cfg.get("temperature", 0.7),
    }

    return agent_class(**kwargs)


def create_all_agents() -> list:
    agents_cfg = config.get("agents", {})
    agents = []

    for key, cfg in agents_cfg.items():
        agent_type_map = {
            "coordinator": AgentType.COORDINATOR,
            "data_analyst": AgentType.DATA_ANALYST,
            "monitor": AgentType.MONITOR,
            "executor": AgentType.EXECUTOR,
            "content_creator": AgentType.CONTENT_CREATOR,
        }
        agent_type = agent_type_map.get(key)
        if agent_type:
            agent = create_agent(agent_type, cfg)
            agents.append(agent)

    return agents


# ── Application Lifecycle ──────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    db_path = str(BASE_DIR / config.get("database", {}).get("path", "data/operations.db"))
    set_db_path(db_path)
    await init_db()
    logger.info("Database initialized")

    register_all_tools()

    agents = create_all_agents()
    for agent in agents:
        orchestrator.register_agent(agent)

    orchestrator.on_event(_broadcast_event)
    await orchestrator.start()

    logger.info(f"System ready — {len(agents)} agents running")

    yield

    await orchestrator.stop()
    logger.info("System shut down")


app = FastAPI(title="Multi-Agent Ops System", version="1.0.0", lifespan=lifespan)
static_dir = BASE_DIR / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


# ── WebSocket handler ──────────────────────────────────────
async def _broadcast_event(event_type: str, data: Any):
    if not _ws_clients:
        return
    message = json.dumps({"type": event_type, "data": data}, ensure_ascii=False)
    disconnected = []
    for ws in _ws_clients:
        try:
            await ws.send_text(message)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        _ws_clients.remove(ws)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    _ws_clients.append(ws)
    try:
        stats = orchestrator.get_system_stats()
        await ws.send_text(json.dumps({"type": "init", "data": stats}, ensure_ascii=False))
        while True:
            data = await ws.receive_text()
            if data == "ping":
                await ws.send_text(json.dumps({"type": "pong"}))
            else:
                try:
                    msg = json.loads(data)
                    if msg.get("action") == "submit_task":
                        task = await orchestrator.submit_task(
                            title=msg.get("title", ""),
                            description=msg.get("description", ""),
                            priority=msg.get("priority", "normal"),
                        )
                        await ws.send_text(
                            json.dumps(
                                {"type": "task_created", "data": task.model_dump()},
                                ensure_ascii=False,
                            )
                        )
                except json.JSONDecodeError:
                    pass
    except WebSocketDisconnect:
        pass
    finally:
        if ws in _ws_clients:
            _ws_clients.remove(ws)


# ── REST API Routes ────────────────────────────────────────
@app.get("/")
async def root():
    html_path = static_dir / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.get("/api/health")
async def health():
    stats = orchestrator.get_system_stats()
    return {"status": "ok", "version": "1.0.0", "stats": stats}


@app.get("/api/agents")
async def list_agents():
    return {"agents": orchestrator.get_all_agents()}


@app.get("/api/tasks")
async def list_tasks(limit: int = 50):
    tasks = orchestrator.get_all_tasks()
    return {"tasks": tasks[:limit]}


@app.get("/api/tasks/{task_id}")
async def get_task(task_id: str):
    task = orchestrator.tasks.get(task_id)
    if task is None:
        db_task = await load_all_tasks()
        for t in db_task:
            if t["id"] == task_id:
                return {"task": t}
        return {"error": "Task not found"}, 404
    return {"task": task.model_dump()}


@app.post("/api/tasks")
async def create_task(req: TaskCreateRequest):
    task = await orchestrator.submit_task(
        title=req.title,
        description=req.description,
        priority=req.priority.value,
    )
    return {"task": task.model_dump()}


@app.delete("/api/tasks/{task_id}")
async def cancel_task(task_id: str):
    task = orchestrator.tasks.get(task_id)
    if task is None:
        return {"error": "Task not found"}, 404
    from models.task import TaskStatus
    task.status = TaskStatus.CANCELLED
    await save_event("INFO", "API", f"Task cancelled: {task_id}")
    return {"status": "cancelled", "task_id": task_id}


@app.get("/api/events")
async def list_events(limit: int = 100):
    events = await load_recent_events(limit)
    return {"events": events}


@app.get("/api/tools")
async def list_tools():
    return {"tools": tool_registry.list_all()}


@app.get("/api/memory")
async def list_memory():
    return {"memory": shared_memory.get_all()}


@app.get("/api/memory/search")
async def search_memory(q: str):
    return {"results": shared_memory.search(q)}


@app.get("/api/stats")
async def system_stats():
    return orchestrator.get_system_stats()


# ── Main ───────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn

    server_cfg = config.get("server", {})
    uvicorn.run(
        "main:app",
        host=server_cfg.get("host", "0.0.0.0"),
        port=server_cfg.get("port", 8000),
        reload=server_cfg.get("reload", False),
    )
