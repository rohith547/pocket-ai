"""
Rate-limit helper — checks per-user message quota.
"""

from __future__ import annotations

import os

from bot.memory.database import count_recent_messages

RATE_LIMIT = int(os.getenv("RATE_LIMIT_PER_HOUR", "20"))


async def is_rate_limited(user_id: int) -> tuple[bool, int]:
    """
    Returns (limited: bool, remaining: int).
    If RATE_LIMIT == 0, rate limiting is disabled.
    """
    if RATE_LIMIT == 0:
        return False, 999
    count = await count_recent_messages(user_id, window_seconds=3600)
    remaining = max(0, RATE_LIMIT - count)
    return remaining == 0, remaining
