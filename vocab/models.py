from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum


class Rating(IntEnum):
    AGAIN = 0
    HARD = 1
    GOOD = 2
    EASY = 3


@dataclass
class User:
    id: str
    name: str
    created_at: str
    daily_new_limit: int = 5


@dataclass
class Deck:
    id: str
    name: str
    description: str = ""
    created_at: str = ""


@dataclass
class DeckInfo:
    deck: Deck
    total: int
    learned: int
    due: int


@dataclass
class Card:
    id: str
    deck_id: str
    word: str
    phonetic: str = ""
    definition: str = ""
    example: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass
class CardState:
    card_id: str
    user_id: str
    ease_factor: float = 2.5
    interval_days: float = 0.0
    repetitions: int = 0
    lapses: int = 0
    due_at: str = ""
    last_reviewed_at: str | None = None


@dataclass
class ReviewLog:
    id: str
    user_id: str
    card_id: str
    rating: int
    reviewed_at: str
    time_spent_ms: int = 0


@dataclass
class SessionItem:
    card: Card
    state: CardState | None = None


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")
