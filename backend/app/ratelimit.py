"""Giới hạn tần suất theo cửa sổ trượt, chạy trong bộ nhớ của một tiến trình.

Đủ cho một máy chủ. Nếu chạy nhiều bản sao thì mỗi bản đếm riêng (hạn mức thực tế nhân lên),
khi đó cần chuyển sang kho dùng chung (Postgres/Redis) mà không đổi giao diện `hit`.
"""
import threading
import time
from collections import deque
from typing import Callable


class SlidingWindowLimiter:
    def __init__(self, limit: int, window: float, clock: Callable[[], float] = time.monotonic, max_keys: int = 10_000) -> None:
        self._limit = limit
        self._window = window
        self._clock = clock
        self._max_keys = max_keys
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        q = self._hits.setdefault(key, deque())
        cutoff = now - self._window
        while q and q[0] <= cutoff:
            q.popleft()
        return q

    def _evict_idle(self, now: float) -> None:
        """Bộ nhớ không được phình ra theo số IP lạ: khi quá nhiều khóa thì bỏ các khóa đã hết hạn."""
        if len(self._hits) <= self._max_keys:
            return
        for k in [k for k in self._hits if not self._prune(k, now)]:
            del self._hits[k]

    def allow(self, key: str) -> bool:
        """Còn hạn mức không? Nếu còn thì ghi nhận một lượt dùng."""
        with self._lock:
            now = self._clock()
            q = self._prune(key, now)
            if len(q) >= self._limit:
                return False
            q.append(now)
            self._evict_idle(now)
            return True

    def peek(self, key: str) -> bool:
        """Còn hạn mức không? Không ghi nhận lượt dùng."""
        with self._lock:
            return len(self._prune(key, self._clock())) < self._limit

    def spend(self, key: str) -> None:
        with self._lock:
            now = self._clock()
            self._prune(key, now).append(now)
            self._evict_idle(now)
