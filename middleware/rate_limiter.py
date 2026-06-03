from __future__ import annotations
import time
from collections import defaultdict, deque
from typing import Deque

class RateLimiter:
    def __init__(self, max_messages: int = 10, window_seconds: int = 60) -> None:
        self.max_messages = max_messages
        self.window_seconds = window_seconds
        self._windows: dict[int, Deque[float]] = defaultdict(deque)

    def is_allowed(self, user_id: int) -> bool:
        now = time.monotonic()
        window = self._windows[user_id]
        cutoff = now - self.window_seconds
        while window and window[0] < cutoff:
            window.popleft()
        if len(window) >= self.max_messages:
            return False
        window.append(now)
        return True

    def seconds_until_reset(self, user_id: int) -> int:
        window = self._windows.get(user_id)
        if not window:
            return 0
        oldest = window[0]
        remaining = self.window_seconds - (time.monotonic() - oldest)
        return max(0, int(remaining) + 1)