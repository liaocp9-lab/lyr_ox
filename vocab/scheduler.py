from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import replace
from datetime import datetime, timedelta

from .models import CardState, Rating

MIN_EASE = 1.3
MAX_INTERVAL_DAYS = 365.0
RELEARN_INTERVAL_DAYS = 10 / 1440


class BaseScheduler(ABC):
    @abstractmethod
    def review(self, state: CardState, rating: Rating, now: datetime) -> CardState: ...

    def next_due(self, now: datetime, interval_days: float) -> datetime:
        return now + timedelta(days=interval_days)

    def is_due(self, state: CardState, now: datetime) -> bool:
        return not state.due_at or datetime.fromisoformat(state.due_at) <= now


class SM2Scheduler(BaseScheduler):
    def review(self, state: CardState, rating: Rating, now: datetime) -> CardState:
        s = replace(state)
        ease = state.ease_factor
        new_card = state.repetitions == 0 and state.interval_days == 0

        if rating == Rating.AGAIN:
            interval = RELEARN_INTERVAL_DAYS
            ease -= 0.20
            if not new_card:
                s.lapses += 1
            s.repetitions = 0
        elif rating == Rating.HARD:
            interval = max(state.interval_days * 1.2, 1.0)
            ease -= 0.15
            s.repetitions += 1
        elif rating == Rating.GOOD:
            interval = 1.0 if new_card else state.interval_days * ease
            s.repetitions += 1
        else:
            interval = 3.0 if new_card else state.interval_days * ease * 1.3
            ease += 0.15
            s.repetitions += 1

        s.ease_factor = round(max(ease, MIN_EASE), 3)
        s.interval_days = min(interval, MAX_INTERVAL_DAYS)
        s.last_reviewed_at = now.isoformat(timespec="seconds")
        s.due_at = self.next_due(now, s.interval_days).isoformat(timespec="seconds")
        return s
