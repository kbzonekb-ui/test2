from __future__ import annotations

import json
from typing import Any

from openai import AsyncOpenAI


class LLMClient:
    def __init__(self, config: dict):
        self.config = config
        self.client = AsyncOpenAI(
            api_key=config.get("api_key", ""),
            base_url=config.get("base_url", "https://api.openai.com/v1"),
            timeout=config.get("timeout", 60),
        )

    async def chat(
        self,
        messages: list[dict],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict] | None = None,
    ) -> dict:
        kwargs: dict[str, Any] = {
            "model": model or self.config.get("model", "gpt-4o"),
            "messages": messages,
            "temperature": temperature or self.config.get("temperature", 0.7),
            "max_tokens": max_tokens or self.config.get("max_tokens", 4096),
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        response = await self.client.chat.completions.create(**kwargs)
        choice = response.choices[0]
        result: dict[str, Any] = {
            "content": choice.message.content,
            "role": choice.message.role,
        }

        if choice.message.tool_calls:
            result["tool_calls"] = [
                {
                    "id": tc.id,
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in choice.message.tool_calls
            ]

        return result

    async def chat_with_tool_loop(
        self,
        messages: list[dict],
        tool_map: dict[str, callable],
        model: str | None = None,
        max_rounds: int = 5,
    ) -> str:
        for _ in range(max_rounds):
            tools = [
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": meta["description"],
                        "parameters": meta["parameters"],
                    },
                }
                for name, meta in tool_map.items()
            ]

            response = await self.chat(
                messages=messages, model=model, tools=tools if tools else None
            )

            if response.get("tool_calls"):
                messages.append(
                    {
                        "role": "assistant",
                        "content": response.get("content"),
                        "tool_calls": [
                            {
                                "id": tc["id"],
                                "type": "function",
                                "function": tc["function"],
                            }
                            for tc in response["tool_calls"]
                        ],
                    }
                )
                for tc in response["tool_calls"]:
                    func_name = tc["function"]["name"]
                    if func_name in tool_map:
                        args = json.loads(tc["function"]["arguments"])
                        try:
                            result = await tool_map[func_name](**args)
                            result_str = (
                                json.dumps(result, ensure_ascii=False)
                                if not isinstance(result, str)
                                else result
                            )
                        except Exception as e:
                            result_str = f"Error: {str(e)}"
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": tc["id"],
                                "content": result_str,
                            }
                        )
            else:
                return response.get("content") or ""

        return "Maximum tool-call rounds reached."
