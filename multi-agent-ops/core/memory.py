from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any


class SharedMemory:
    def __init__(self, max_entries: int = 1000, ttl_seconds: int = 3600):
        self.max_entries = max_entries
        self.ttl_seconds = ttl_seconds
        self._store: OrderedDict[str, tuple[Any, float]] = OrderedDict()

    def set(self, key: str, value: Any):
        self._cleanup()
        if key in self._store:
            del self._store[key]
        elif len(self._store) >= self.max_entries:
            self._store.popitem(last=False)
        self._store[key] = (value, time.time())

    def get(self, key: str) -> Any | None:
        self._cleanup()
        entry = self._store.get(key)
        if entry is None:
            return None
        value, _ = entry
        self._store.move_to_end(key)
        return value

    def delete(self, key: str):
        self._store.pop(key, None)

    def get_all(self) -> dict[str, Any]:
        self._cleanup()
        return {k: v for k, (v, _) in self._store.items()}

    def search(self, query: str) -> list[tuple[str, Any]]:
        self._cleanup()
        results = []
        for key, (value, _) in self._store.items():
            if query.lower() in key.lower() or (
                isinstance(value, str) and query.lower() in value.lower()
            ):
                results.append((key, value))
        return results

    def _cleanup(self):
        now = time.time()
        expired = [
            k
            for k, (_, ts) in self._store.items()
            if now - ts > self.ttl_seconds
        ]
        for k in expired:
            del self._store[k]

    def clear(self):
        self._store.clear()

    @property
    def size(self) -> int:
        return len(self._store)
