"""User access control and request throttling."""
from __future__ import annotations

import time
from collections import defaultdict, deque

from config import Config


class Access:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._hits: dict[int, deque[float]] = defaultdict(deque)

    def is_admin(self, user_id: int) -> bool:
        return user_id in self.cfg.admin_ids

    def allowed(self, user_id: int) -> bool:
        if self.is_admin(user_id):
            return True
        if self.cfg.admin_only:
            return False
        return not self.cfg.allowed_ids or user_id in self.cfg.allowed_ids

    def throttle(self, user_id: int) -> int:
        """Return 0 if allowed, otherwise the seconds the user must wait."""
        if self.is_admin(user_id):
            return 0
        now = time.monotonic()
        hits = self._hits[user_id]
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= self.cfg.rate_per_minute:
            return int(60 - (now - hits[0])) + 1
        hits.append(now)
        return 0
