from __future__ import annotations

from typing import Any


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, dict] = {}

    def register(
        self,
        name: str,
        func: callable,
        description: str,
        parameters: dict,
    ):
        self._tools[name] = {
            "func": func,
            "description": description,
            "parameters": parameters,
        }

    def unregister(self, name: str):
        self._tools.pop(name, None)

    def get(self, name: str) -> dict | None:
        return self._tools.get(name)

    async def execute(self, name: str, **kwargs) -> Any:
        tool = self._tools.get(name)
        if tool is None:
            return {"error": f"Tool '{name}' not found"}
        try:
            result = await tool["func"](**kwargs)
            return result
        except Exception as e:
            return {"error": str(e)}

    def list_all(self) -> list[dict]:
        return [
            {"name": n, "description": t["description"], "parameters": t["parameters"]}
            for n, t in self._tools.items()
        ]

    def get_tool_map(self) -> dict[str, dict]:
        return {
            name: {
                "description": meta["description"],
                "parameters": meta["parameters"],
            }
            for name, meta in self._tools.items()
        }

    def get_callable_map(self) -> dict[str, callable]:
        return {name: meta["func"] for name, meta in self._tools.items()}
