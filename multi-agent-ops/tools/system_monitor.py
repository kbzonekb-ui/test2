"""System monitoring tool — CPU, memory, disk, and process info."""

import os
import platform
from datetime import datetime

import psutil


async def get_cpu_info() -> dict:
    try:
        return {
            "percent": psutil.cpu_percent(interval=0.5),
            "count_logical": psutil.cpu_count(),
            "count_physical": psutil.cpu_count(logical=False),
            "freq_mhz": psutil.cpu_freq().current if psutil.cpu_freq() else None,
        }
    except Exception as e:
        return {"error": str(e)}


async def get_memory_info() -> dict:
    try:
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "virtual_total_gb": round(mem.total / (1024**3), 2),
            "virtual_used_gb": round(mem.used / (1024**3), 2),
            "virtual_percent": mem.percent,
            "swap_total_gb": round(swap.total / (1024**3), 2),
            "swap_used_gb": round(swap.used / (1024**3), 2),
            "swap_percent": swap.percent,
        }
    except Exception as e:
        return {"error": str(e)}


async def get_disk_info(path: str = "/") -> dict:
    try:
        usage = psutil.disk_usage(path)
        return {
            "path": path,
            "total_gb": round(usage.total / (1024**3), 2),
            "used_gb": round(usage.used / (1024**3), 2),
            "free_gb": round(usage.free / (1024**3), 2),
            "percent": usage.percent,
        }
    except Exception as e:
        return {"error": str(e)}


async def get_system_overview() -> dict:
    try:
        cpu = await get_cpu_info()
        mem = await get_memory_info()
        disk = await get_disk_info()
        return {
            "timestamp": datetime.now().isoformat(),
            "hostname": platform.node(),
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "cpu": cpu,
            "memory": mem,
            "disk": disk,
        }
    except Exception as e:
        return {"error": str(e)}


async def get_top_processes(limit: int = 5) -> dict:
    try:
        procs = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
            try:
                info = p.info
                procs.append(info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        procs.sort(key=lambda x: x.get("cpu_percent", 0) or 0, reverse=True)
        return {"processes": procs[:limit]}
    except Exception as e:
        return {"error": str(e)}


TOOL_DEFINITIONS = [
    {
        "name": "get_cpu_info",
        "func": get_cpu_info,
        "description": "Get CPU usage and core information",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_memory_info",
        "func": get_memory_info,
        "description": "Get memory and swap usage",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_disk_info",
        "func": get_disk_info,
        "description": "Get disk usage for a path",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to check, default root"},
            },
            "required": [],
        },
    },
    {
        "name": "get_system_overview",
        "func": get_system_overview,
        "description": "Get a complete system health overview",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_top_processes",
        "func": get_top_processes,
        "description": "Get the top N processes by CPU usage",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Number of processes to return"},
            },
            "required": [],
        },
    },
]
