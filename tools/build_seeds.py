import argparse
import json
from pathlib import Path

BOOKS = [
    ("CET4", "cet4_full.json", "CET-4 全量词库", "大学英语四级词表（数据来源：kajweb/dict）", "CET4"),
    ("CET6", "cet6_full.json", "CET-6 全量词库", "大学英语六级词表（数据来源：kajweb/dict）", "CET6"),
    ("KaoYan", "kaoyan_full.json", "考研全量词库", "考研英语词表（数据来源：kajweb/dict）", "考研"),
]


def load_entries(path):
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
        return data if isinstance(data, list) else [data]
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]


def pick(*sources, key):
    for s in sources:
        if isinstance(s, dict) and s.get(key):
            return s[key]
    return None


def parse_entry(entry, tag):
    content = entry.get("content") or {}
    word_content = (content.get("word") or {}).get("content") or {}
    word = str(entry.get("headWord") or word_content.get("wordHead") or "").strip()
    phone = pick(content, word_content, key="usphone") or pick(content, word_content, key="ukphone") or ""
    trans = pick(content, word_content, key="trans") or []
    parts = []
    for t in trans:
        cn = str(t.get("tranCn") or "").strip()
        if not cn:
            continue
        pos = str(t.get("pos") or "").strip()
        parts.append(f"{pos}. {cn}" if pos else cn)
    definition = "；".join(parts[:3])
    sentences = (pick(content, word_content, key="sentence") or {}).get("sentences") or []
    example = ""
    if sentences:
        sc = str(sentences[0].get("sContent") or "").strip()
        if len(sc) <= 220:
            example = sc
    return {
        "word": word,
        "phonetic": f"/{phone}/" if phone else "",
        "definition": definition,
        "example": example,
        "tags": [tag],
    }


def main():
    ap = argparse.ArgumentParser(description="把 kajweb/dict 的 JSON 词表转换为本应用的种子词库")
    ap.add_argument("--src", default=".tmp_dict")
    ap.add_argument("--out", default="data/seeds")
    args = ap.parse_args()
    src, out = Path(args.src), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    for folder, out_name, name, desc, tag in BOOKS:
        book_dir = src / folder
        json_files = sorted(book_dir.glob("*.json")) if book_dir.exists() else []
        if not json_files:
            print(f"[skip] 未找到 {folder}/*.json")
            continue
        cards, seen = [], set()
        for f in json_files:
            for e in load_entries(f):
                card = parse_entry(e if isinstance(e, dict) else {}, tag)
                w = card["word"]
                if not w or not card["definition"] or w.lower() in seen:
                    continue
                seen.add(w.lower())
                cards.append(card)
        payload = {"name": name, "description": desc, "cards": cards}
        dst = out / out_name
        dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[ok] {name}: {len(cards)} 词 -> {dst}")


if __name__ == "__main__":
    main()
