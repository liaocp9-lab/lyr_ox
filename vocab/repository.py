from __future__ import annotations

import sqlite3
from contextlib import contextmanager

from .models import Card, CardState, Deck, DeckInfo, ReviewLog, User, new_id, now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    created_at TEXT NOT NULL,
    daily_new_limit INTEGER NOT NULL DEFAULT 5
);
CREATE TABLE IF NOT EXISTS decks (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cards (
    id TEXT PRIMARY KEY,
    deck_id TEXT NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
    word TEXT NOT NULL,
    phonetic TEXT NOT NULL DEFAULT '',
    definition TEXT NOT NULL DEFAULT '',
    example TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS card_states (
    card_id TEXT NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    ease_factor REAL NOT NULL DEFAULT 2.5,
    interval_days REAL NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    lapses INTEGER NOT NULL DEFAULT 0,
    due_at TEXT NOT NULL DEFAULT '',
    last_reviewed_at TEXT,
    PRIMARY KEY (card_id, user_id)
);
CREATE TABLE IF NOT EXISTS review_logs (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    card_id TEXT NOT NULL,
    rating INTEGER NOT NULL,
    reviewed_at TEXT NOT NULL,
    time_spent_ms INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_cards_deck ON cards(deck_id);
CREATE INDEX IF NOT EXISTS idx_states_user ON card_states(user_id, due_at);
CREATE INDEX IF NOT EXISTS idx_logs_user_time ON review_logs(user_id, reviewed_at);
"""


class SQLiteRepository:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.init_db()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_db(self) -> None:
        with self._connect() as c:
            c.executescript(SCHEMA)
            cols = {r["name"] for r in c.execute("PRAGMA table_info(users)").fetchall()}
            if "daily_new_limit" not in cols:
                c.execute("ALTER TABLE users ADD COLUMN daily_new_limit INTEGER NOT NULL DEFAULT 5")

    def create_user(self, name: str) -> User:
        user = User(id=new_id(), name=name, created_at=now_iso())
        with self._connect() as c:
            c.execute(
                "INSERT INTO users VALUES (?, ?, ?, ?)",
                (user.id, user.name, user.created_at, user.daily_new_limit),
            )
        return user

    def list_users(self) -> list[User]:
        with self._connect() as c:
            rows = c.execute("SELECT * FROM users ORDER BY created_at").fetchall()
        return [User(**dict(r)) for r in rows]

    def get_user(self, user_id: str) -> User | None:
        with self._connect() as c:
            r = c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return User(**dict(r)) if r else None

    def update_user_settings(self, user_id: str, daily_new_limit: int) -> None:
        with self._connect() as c:
            c.execute(
                "UPDATE users SET daily_new_limit = ? WHERE id = ?",
                (int(daily_new_limit), user_id),
            )

    def delete_user(self, user_id: str) -> None:
        with self._connect() as c:
            c.execute("DELETE FROM review_logs WHERE user_id = ?", (user_id,))
            c.execute("DELETE FROM card_states WHERE user_id = ?", (user_id,))
            c.execute("DELETE FROM users WHERE id = ?", (user_id,))

    def find_deck_by_name(self, name: str) -> Deck | None:
        with self._connect() as c:
            r = c.execute("SELECT * FROM decks WHERE name = ?", (name,)).fetchone()
        return Deck(**dict(r)) if r else None

    def insert_deck(self, deck: Deck) -> None:
        with self._connect() as c:
            c.execute(
                "INSERT INTO decks VALUES (?, ?, ?, ?)", (deck.id, deck.name, deck.description, now_iso())
            )

    def get_deck(self, deck_id: str) -> Deck | None:
        with self._connect() as c:
            r = c.execute("SELECT * FROM decks WHERE id = ?", (deck_id,)).fetchone()
        return Deck(**dict(r)) if r else None

    def delete_deck(self, deck_id: str) -> None:
        with self._connect() as c:
            c.execute("DELETE FROM decks WHERE id = ?", (deck_id,))

    def insert_cards(self, cards: list[Card]) -> None:
        with self._connect() as c:
            c.executemany(
                "INSERT INTO cards VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (x.id, x.deck_id, x.word, x.phonetic, x.definition, x.example, ",".join(x.tags))
                    for x in cards
                ],
            )

    @staticmethod
    def _row_to_card(r) -> Card:
        d = dict(r)
        d["tags"] = [t for t in d.get("tags", "").split(",") if t]
        return Card(**d)

    def count_cards(self, deck_id: str) -> int:
        with self._connect() as c:
            return c.execute("SELECT COUNT(*) FROM cards WHERE deck_id = ?", (deck_id,)).fetchone()[0]

    def list_cards(self, deck_id: str, limit: int = 200) -> list[Card]:
        with self._connect() as c:
            rows = c.execute(
                "SELECT * FROM cards WHERE deck_id = ? ORDER BY rowid LIMIT ?", (deck_id, limit)
            ).fetchall()
        return [self._row_to_card(r) for r in rows]

    def due_cards(self, user_id: str, deck_id: str, now: str, limit: int) -> list[Card]:
        sql = """
            SELECT c.* FROM cards c
            JOIN card_states cs ON cs.card_id = c.id AND cs.user_id = ?
            WHERE c.deck_id = ? AND cs.due_at != '' AND cs.due_at <= ?
            ORDER BY cs.due_at LIMIT ?
        """
        with self._connect() as c:
            rows = c.execute(sql, (user_id, deck_id, now, limit)).fetchall()
        return [self._row_to_card(r) for r in rows]

    def new_cards(self, user_id: str, deck_id: str, limit: int) -> list[Card]:
        sql = """
            SELECT c.* FROM cards c
            LEFT JOIN card_states cs ON cs.card_id = c.id AND cs.user_id = ?
            WHERE c.deck_id = ? AND cs.card_id IS NULL
            ORDER BY c.rowid LIMIT ?
        """
        with self._connect() as c:
            rows = c.execute(sql, (user_id, deck_id, limit)).fetchall()
        return [self._row_to_card(r) for r in rows]

    def get_state(self, user_id: str, card_id: str) -> CardState | None:
        with self._connect() as c:
            r = c.execute(
                "SELECT * FROM card_states WHERE user_id = ? AND card_id = ?", (user_id, card_id)
            ).fetchone()
        return CardState(**dict(r)) if r else None

    def save_state(self, state: CardState) -> None:
        sql = """
            INSERT INTO card_states VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(card_id, user_id) DO UPDATE SET
                ease_factor = excluded.ease_factor,
                interval_days = excluded.interval_days,
                repetitions = excluded.repetitions,
                lapses = excluded.lapses,
                due_at = excluded.due_at,
                last_reviewed_at = excluded.last_reviewed_at
        """
        with self._connect() as c:
            c.execute(
                sql,
                (
                    state.card_id,
                    state.user_id,
                    state.ease_factor,
                    state.interval_days,
                    state.repetitions,
                    state.lapses,
                    state.due_at,
                    state.last_reviewed_at,
                ),
            )

    def append_log(self, log: ReviewLog) -> None:
        with self._connect() as c:
            c.execute(
                "INSERT INTO review_logs VALUES (?, ?, ?, ?, ?, ?)",
                (log.id, log.user_id, log.card_id, log.rating, log.reviewed_at, log.time_spent_ms),
            )

    def count_logs(self, user_id: str, since: str | None = None) -> int:
        sql = "SELECT COUNT(*) FROM review_logs WHERE user_id = ?"
        params: list = [user_id]
        if since:
            sql += " AND reviewed_at >= ?"
            params.append(since)
        with self._connect() as c:
            return c.execute(sql, params).fetchone()[0]

    def rating_breakdown(self, user_id: str) -> dict[int, int]:
        with self._connect() as c:
            rows = c.execute(
                "SELECT rating, COUNT(*) AS n FROM review_logs WHERE user_id = ? GROUP BY rating", (user_id,)
            ).fetchall()
        return {int(r["rating"]): int(r["n"]) for r in rows}

    def reviews_per_day(self, user_id: str, since: str) -> dict[str, int]:
        with self._connect() as c:
            rows = c.execute(
                "SELECT substr(reviewed_at, 1, 10) AS day, COUNT(*) AS n FROM review_logs "
                "WHERE user_id = ? AND reviewed_at >= ? GROUP BY day",
                (user_id, since),
            ).fetchall()
        return {r["day"]: int(r["n"]) for r in rows}

    def deck_infos(self, user_id: str, now: str) -> list[DeckInfo]:
        sql = """
            SELECT d.*,
              (SELECT COUNT(*) FROM cards c WHERE c.deck_id = d.id) AS total,
              (SELECT COUNT(*) FROM card_states cs JOIN cards c2 ON c2.id = cs.card_id
               WHERE cs.user_id = :u AND c2.deck_id = d.id) AS learned,
              (SELECT COUNT(*) FROM card_states cs JOIN cards c3 ON c3.id = cs.card_id
               WHERE cs.user_id = :u AND c3.deck_id = d.id AND cs.due_at != '' AND cs.due_at <= :now) AS due
            FROM decks d ORDER BY d.created_at
        """
        with self._connect() as c:
            rows = c.execute(sql, {"u": user_id, "now": now}).fetchall()
        return [
            DeckInfo(
                deck=Deck(
                    id=r["id"], name=r["name"], description=r["description"], created_at=r["created_at"]
                ),
                total=r["total"],
                learned=r["learned"],
                due=r["due"],
            )
            for r in rows
        ]

    def export_rows(self, user_id: str) -> list[sqlite3.Row]:
        sql = """
            SELECT rl.reviewed_at, rl.rating, rl.time_spent_ms, c.word, d.name AS deck_name
            FROM review_logs rl
            JOIN cards c ON c.id = rl.card_id
            JOIN decks d ON d.id = c.deck_id
            WHERE rl.user_id = ? ORDER BY rl.reviewed_at
        """
        with self._connect() as c:
            return c.execute(sql, (user_id,)).fetchall()
