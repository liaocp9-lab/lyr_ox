from __future__ import annotations

import csv
import io

from .repository import SQLiteRepository

RATING_NAMES = {0: "忘记", 1: "困难", 2: "良好", 3: "简单"}


def review_logs_csv(repo: SQLiteRepository, user_id: str) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["时间", "单词", "词库", "评分", "用时(ms)"])
    for r in repo.export_rows(user_id):
        writer.writerow(
            [
                r["reviewed_at"],
                r["word"],
                r["deck_name"],
                RATING_NAMES.get(int(r["rating"]), str(r["rating"])),
                r["time_spent_ms"],
            ]
        )
    return "\ufeff" + buf.getvalue()
