import json
from pathlib import Path

from .models import Card, Deck, new_id


def parse_deck_data(data: dict) -> tuple[Deck, list[Card]]:
    if not isinstance(data, dict) or "name" not in data or not isinstance(data.get("cards"), list):
        raise ValueError("JSON 需包含 name 和 cards 字段")
    deck = Deck(id=new_id(), name=str(data["name"]).strip(), description=str(data.get("description", "")))
    cards = []
    seen = set()
    for item in data["cards"]:
        word = str(item.get("word", "")).strip()
        if not word or word in seen:
            continue
        seen.add(word)
        cards.append(
            Card(
                id=new_id(),
                deck_id=deck.id,
                word=word,
                phonetic=str(item.get("phonetic", "")),
                definition=str(item.get("definition", "")),
                example=str(item.get("example", "")),
                tags=[str(t) for t in item.get("tags", [])],
            )
        )
    if not cards:
        raise ValueError("cards 为空")
    return deck, cards


def load_deck_file(path: str) -> tuple[Deck, list[Card]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return parse_deck_data(data)
