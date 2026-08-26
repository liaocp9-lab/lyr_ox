from __future__ import annotations

from datetime import date, datetime, timedelta

from .importer import load_deck_file, parse_deck_data
from .models import CardState, Deck, DeckInfo, Rating, ReviewLog, SessionItem, User, new_id, now_iso
from .repository import SQLiteRepository
from .scheduler import BaseScheduler, SM2Scheduler


class StudyService:
    def __init__(self, repo: SQLiteRepository, scheduler: BaseScheduler | None = None):
        self.repo = repo
        self.scheduler = scheduler or SM2Scheduler()

    def list_users(self) -> list[User]:
        return self.repo.list_users()

    def create_user(self, name: str) -> User:
        return self.repo.create_user(name)

    def delete_user(self, user_id: str) -> None:
        self.repo.delete_user(user_id)

    def get_user(self, user_id: str) -> User | None:
        return self.repo.get_user(user_id)

    def update_user_settings(self, user_id: str, daily_new_limit: int) -> None:
        self.repo.update_user_settings(user_id, max(0, min(int(daily_new_limit), 200)))

    def import_deck_file(self, path: str) -> tuple[Deck, int]:
        deck, cards = load_deck_file(path)
        return self._save_imported(deck, cards)

    def import_deck_data(self, data: dict) -> tuple[Deck, int]:
        deck, cards = parse_deck_data(data)
        return self._save_imported(deck, cards)

    def _save_imported(self, deck: Deck, cards: list) -> tuple[Deck, int]:
        if self.repo.find_deck_by_name(deck.name):
            raise ValueError(f"词库「{deck.name}」已存在")
        self.repo.insert_deck(deck)
        self.repo.insert_cards(cards)
        return deck, len(cards)

    def list_decks(self, user_id: str) -> list[DeckInfo]:
        return self.repo.deck_infos(user_id, now_iso())

    def get_deck(self, deck_id: str) -> Deck | None:
        return self.repo.get_deck(deck_id)

    def list_cards(self, deck_id: str) -> list:
        return self.repo.list_cards(deck_id)

    def delete_deck(self, deck_id: str) -> None:
        self.repo.delete_deck(deck_id)

    def start_session(
        self, user_id: str, deck_id: str, size: int = 20, new_limit: int = 5
    ) -> list[SessionItem]:
        due = self.repo.due_cards(user_id, deck_id, now_iso(), size)
        fresh: list = []
        remaining = size - len(due)
        if remaining > 0:
            fresh = self.repo.new_cards(user_id, deck_id, min(new_limit, remaining))
        return [SessionItem(card=c, state=self.repo.get_state(user_id, c.id)) for c in [*due, *fresh]]

    def submit_answer(self, user_id: str, card_id: str, rating: int, time_spent_ms: int = 0) -> CardState:
        state = self.repo.get_state(user_id, card_id) or CardState(card_id=card_id, user_id=user_id)
        now = datetime.now()
        updated = self.scheduler.review(state, Rating(int(rating)), now)
        self.repo.save_state(updated)
        self.repo.append_log(
            ReviewLog(
                id=new_id(),
                user_id=user_id,
                card_id=card_id,
                rating=int(rating),
                reviewed_at=now.isoformat(timespec="seconds"),
                time_spent_ms=time_spent_ms,
            )
        )
        return updated

    def get_stats(self, user_id: str, days: int = 14) -> dict:
        today = date.today()
        since = (today - timedelta(days=days - 1)).isoformat()
        total = self.repo.count_logs(user_id)
        today_count = self.repo.count_logs(user_id, since=today.isoformat())
        breakdown = self.repo.rating_breakdown(user_id)
        remembered = breakdown.get(Rating.GOOD, 0) + breakdown.get(Rating.EASY, 0)
        daily_raw = self.repo.reviews_per_day(user_id, since)
        daily = {(today - timedelta(days=days - 1 - i)).isoformat(): 0 for i in range(days)}
        daily.update(daily_raw)
        infos = self.list_decks(user_id)
        return {
            "total_reviews": total,
            "today_reviews": today_count,
            "retention": remembered / total if total else None,
            "due_total": sum(i.due for i in infos),
            "daily": daily,
            "decks": infos,
        }
