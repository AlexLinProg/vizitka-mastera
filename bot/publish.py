import json
import os
from pathlib import Path

from storage import now


def build_payload(store):
    """Одобренные отзывы в том виде, в каком их читает сайт (site/js/app.js)."""
    reviews = []
    for r in store.by_status("approved"):
        reviews.append({
            "id": r["id"],
            "name": r["name"],
            "rating": r["rating"],
            "text": r["text"],
            "date": (r["submitted_at"] or r["created_at"])[:10],
        })
    return {"updated": now(), "reviews": reviews}


def to_json(payload):
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


class LocalPublisher:
    """Пишет reviews.json в папку сайта, если сайт лежит на том же сервере."""

    def __init__(self, path):
        self.path = Path(path)

    def publish(self, payload):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # сначала во временный файл, чтобы сайт не прочитал половину
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(to_json(payload), encoding="utf-8")
        os.replace(tmp, self.path)
