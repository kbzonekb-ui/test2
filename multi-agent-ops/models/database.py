import json
import os
from datetime import datetime

import aiosqlite


DB_PATH = None


def set_db_path(path: str):
    global DB_PATH
    DB_PATH = path


async def get_db() -> aiosqlite.Connection:
    if DB_PATH is None:
        raise RuntimeError("Database path not set. Call set_db_path() first.")
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    return db


async def init_db():
    db = await get_db()
    try:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                priority TEXT DEFAULT 'normal',
                status TEXT DEFAULT 'pending',
                sub_tasks TEXT DEFAULT '[]',
                result_summary TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS agent_states (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                agent_type TEXT NOT NULL,
                description TEXT DEFAULT '',
                status TEXT DEFAULT 'idle',
                current_task_id TEXT,
                tasks_completed INTEGER DEFAULT 0,
                tasks_failed INTEGER DEFAULT 0,
                last_active TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS event_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                level TEXT NOT NULL,
                source TEXT NOT NULL,
                message TEXT NOT NULL,
                data TEXT DEFAULT '{}'
            );

            CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
            CREATE INDEX IF NOT EXISTS idx_tasks_created ON tasks(created_at);
            CREATE INDEX IF NOT EXISTS idx_event_timestamp ON event_log(timestamp);
        """)
        await db.commit()
    finally:
        await db.close()


async def save_task(task_data: dict):
    db = await get_db()
    try:
        task_data["sub_tasks"] = json.dumps(
            task_data.get("sub_tasks", []), default=str, ensure_ascii=False
        )
        await db.execute(
            """INSERT OR REPLACE INTO tasks
               (id, title, description, priority, status, sub_tasks,
                result_summary, created_at, updated_at, completed_at)
               VALUES (:id, :title, :description, :priority, :status, :sub_tasks,
                       :result_summary, :created_at, :updated_at, :completed_at)""",
            task_data,
        )
        await db.commit()
    finally:
        await db.close()


async def load_task(task_id: str) -> dict | None:
    db = await get_db()
    try:
        async with db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)) as cursor:
            row = await cursor.fetchone()
            if row is None:
                return None
            data = dict(row)
            data["sub_tasks"] = json.loads(data["sub_tasks"])
            return data
    finally:
        await db.close()


async def load_all_tasks(limit: int = 50) -> list[dict]:
    db = await get_db()
    try:
        async with db.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
        ) as cursor:
            rows = await cursor.fetchall()
            results = []
            for row in rows:
                data = dict(row)
                data["sub_tasks"] = json.loads(data["sub_tasks"])
                results.append(data)
            return results
    finally:
        await db.close()


async def save_agent_state(agent_data: dict):
    db = await get_db()
    try:
        await db.execute(
            """INSERT OR REPLACE INTO agent_states
               (id, name, agent_type, description, status, current_task_id,
                tasks_completed, tasks_failed, last_active)
               VALUES (:id, :name, :agent_type, :description, :status, :current_task_id,
                       :tasks_completed, :tasks_failed, :last_active)""",
            agent_data,
        )
        await db.commit()
    finally:
        await db.close()


async def load_all_agent_states() -> list[dict]:
    db = await get_db()
    try:
        async with db.execute("SELECT * FROM agent_states") as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
    finally:
        await db.close()


async def save_event(level: str, source: str, message: str, data: dict | None = None):
    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO event_log (timestamp, level, source, message, data) VALUES (?, ?, ?, ?, ?)",
            (
                datetime.now().isoformat(),
                level,
                source,
                message,
                json.dumps(data or {}, ensure_ascii=False),
            ),
        )
        await db.commit()
    finally:
        await db.close()


async def load_recent_events(limit: int = 100) -> list[dict]:
    db = await get_db()
    try:
        async with db.execute(
            "SELECT * FROM event_log ORDER BY timestamp DESC LIMIT ?", (limit,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
    finally:
        await db.close()
