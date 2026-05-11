"""File operations tool — read, write, list, delete files."""

import os
from datetime import datetime


async def read_file(path: str, encoding: str = "utf-8") -> dict:
    if not os.path.exists(path):
        return {"error": f"File not found: {path}"}
    if not os.path.isfile(path):
        return {"error": f"Not a file: {path}"}
    try:
        with open(path, "r", encoding=encoding) as f:
            content = f.read()
        size = os.path.getsize(path)
        return {
            "path": path,
            "size": size,
            "lines": content.count("\n") + 1,
            "content": content[:50000],
            "truncated": len(content) > 50000,
        }
    except Exception as e:
        return {"error": str(e)}


async def write_file(path: str, content: str, encoding: str = "utf-8") -> dict:
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding=encoding) as f:
            f.write(content)
        return {"path": path, "size": os.path.getsize(path), "written": True}
    except Exception as e:
        return {"error": str(e)}


async def list_directory(path: str = ".", pattern: str = "*") -> dict:
    try:
        if not os.path.isdir(path):
            return {"error": f"Not a directory: {path}"}
        items = []
        for entry in os.scandir(path):
            stat = entry.stat()
            items.append({
                "name": entry.name,
                "is_dir": entry.is_dir(),
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            })
        items.sort(key=lambda x: (not x["is_dir"], x["name"]))
        return {"path": path, "count": len(items), "items": items}
    except Exception as e:
        return {"error": str(e)}


async def delete_file(path: str) -> dict:
    try:
        if not os.path.exists(path):
            return {"error": f"Path not found: {path}"}
        if os.path.isdir(path):
            return {"error": f"Cannot delete directory with this tool: {path}"}
        os.remove(path)
        return {"path": path, "deleted": True}
    except Exception as e:
        return {"error": str(e)}


TOOL_DEFINITIONS = [
    {
        "name": "read_file",
        "func": read_file,
        "description": "Read the contents of a file",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path to read"},
                "encoding": {"type": "string", "description": "File encoding, default utf-8"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "func": write_file,
        "description": "Write content to a file, creating parent directories if needed",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path to write"},
                "content": {"type": "string", "description": "Content to write"},
                "encoding": {"type": "string", "description": "File encoding, default utf-8"},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "list_directory",
        "func": list_directory,
        "description": "List contents of a directory",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path, default current directory"},
            },
            "required": [],
        },
    },
    {
        "name": "delete_file",
        "func": delete_file,
        "description": "Delete a file (not directories)",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path to delete"},
            },
            "required": ["path"],
        },
    },
]
