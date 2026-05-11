from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime
from typing import Any, Callable, Coroutine


type Handler = Callable[[str, Any], Coroutine[Any, Any, None]]


class MessageBus:
    def __init__(self):
        self._subscribers: dict[str, list[Handler]] = defaultdict(list)
        self._lock = asyncio.Lock()
        self._message_count = 0

    async def publish(self, topic: str, data: Any = None):
        self._message_count += 1
        data_with_meta = {
            "data": data,
            "topic": topic,
            "timestamp": datetime.now().isoformat(),
            "msg_id": self._message_count,
        }
        handlers = self._subscribers.get(topic, [])
        tasks = [handler(topic, data_with_meta) for handler in handlers]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def subscribe(self, topic: str, handler: Handler):
        async with self._lock:
            self._subscribers[topic].append(handler)

    async def unsubscribe(self, topic: str, handler: Handler):
        async with self._lock:
            if handler in self._subscribers[topic]:
                self._subscribers[topic].remove(handler)

    @property
    def topics(self) -> list[str]:
        return list(self._subscribers.keys())

    def get_stats(self) -> dict:
        return {
            "subscriber_count": sum(len(h) for h in self._subscribers.values()),
            "topic_count": len(self._subscribers),
            "message_count": self._message_count,
            "topics": self.topics,
        }
