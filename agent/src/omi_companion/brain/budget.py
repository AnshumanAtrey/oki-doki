"""Per-hour token bucket so the LLM can't be spammed."""
import time


class Budget:
    def __init__(self, max_per_hour: int):
        self.max = max_per_hour
        self._timestamps: list[float] = []

    def allow(self) -> bool:
        now = time.monotonic()
        self._timestamps = [t for t in self._timestamps if now - t < 3600]
        return len(self._timestamps) < self.max

    def consume(self) -> None:
        self._timestamps.append(time.monotonic())

    def remaining(self) -> int:
        now = time.monotonic()
        self._timestamps = [t for t in self._timestamps if now - t < 3600]
        return max(0, self.max - len(self._timestamps))
