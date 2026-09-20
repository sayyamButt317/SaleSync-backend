from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass


@dataclass
class LinkedinHumanDelay:
    """Random delay bounds used between LinkedIn UI actions."""

    min_s: float = 0.8
    max_s: float = 2.2


async def linkedin_human_delay(safety: LinkedinHumanDelay | None = None) -> None:
    cfg = safety or LinkedinHumanDelay()
    low = min(cfg.min_s, cfg.max_s)
    high = max(cfg.min_s, cfg.max_s)
    await asyncio.sleep(random.uniform(low, high))
