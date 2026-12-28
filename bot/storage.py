import sqlite3
from datetime import datetime, timezone

# статусы отзыва:
# draft - клиент ещё заполняет, pending - ждёт мастера,
# approved - на сайте, rejected - мастер отклонил, hidden - был на сайте, но мастер убрал
SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    username TEXT,
    name TEXT,
    rating INTEGER,
    text TEXT,
    status TEXT NOT NULL,
    step TEXT,
    created_at TEXT NOT NULL,
    submitted_at TEXT,
    decided_at TEXT
);
CREATE INDEX IF NOT EXISTS reviews_user ON reviews (user_id, status);

-- карточки отзыва у мастеров, чтобы потом поправить их у всех сразу
CREATE TABLE IF NOT EXISTS cards (
    review_id INTEGER NOT NULL,
    chat_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""

FIELDS = ("username", "name", "rating", "text", "step")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Storage:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path))
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def close(self):
        self.db.close()

    def _one(self, sql, *args):
        row = self.db.execute(sql, args).fetchone()
        return dict(row) if row else None

    def _all(self, sql, *args):
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def get(self, review_id):
        return self._one("SELECT * FROM reviews WHERE id = ?", review_id)

    def draft_for(self, user_id):
        return self._one("SELECT * FROM reviews WHERE user_id = ? AND status = 'draft' "
                         "ORDER BY id DESC LIMIT 1", user_id)

    def pending_for(self, user_id):
        return self._one("SELECT * FROM reviews WHERE user_id = ? AND status = 'pending' "
                         "ORDER BY id DESC LIMIT 1", user_id)

    def start_draft(self, user_id, username=None):
        self.db.execute("DELETE FROM reviews WHERE user_id = ? AND status = 'draft'", (user_id,))
        cur = self.db.execute(
            "INSERT INTO reviews (user_id, username, status, step, created_at) VALUES (?, ?, 'draft', 'name', ?)",
            (user_id, username, now()))
        self.db.commit()
        return self.get(cur.lastrowid)

    def update(self, review_id, **fields):
        bad = set(fields) - set(FIELDS)
        if bad:
            raise ValueError(f"unknown fields: {bad}")
        sets = ", ".join(f"{k} = ?" for k in fields)
        self.db.execute(f"UPDATE reviews SET {sets} WHERE id = ?", (*fields.values(), review_id))
        self.db.commit()
        return self.get(review_id)

    def drop_draft(self, user_id):
        cur = self.db.execute("DELETE FROM reviews WHERE user_id = ? AND status = 'draft'", (user_id,))
        self.db.commit()
        return cur.rowcount > 0

    def submit(self, review_id):
        self.db.execute("UPDATE reviews SET status = 'pending', step = NULL, submitted_at = ? WHERE id = ?",
                        (now(), review_id))
        self.db.commit()
        return self.get(review_id)

    def set_status(self, review_id, status):
        self.db.execute("UPDATE reviews SET status = ?, decided_at = ? WHERE id = ?", (status, now(), review_id))
        self.db.commit()
        return self.get(review_id)

    def submitted_since(self, user_id, since):
        row = self._one("SELECT COUNT(*) AS n FROM reviews WHERE user_id = ? AND submitted_at >= ?",
                        user_id, since)
        return row["n"]

    def by_status(self, status):
        return self._all("SELECT * FROM reviews WHERE status = ? ORDER BY id DESC", status)

    def add_card(self, review_id, chat_id, message_id):
        self.db.execute("INSERT INTO cards (review_id, chat_id, message_id) VALUES (?, ?, ?)",
                        (review_id, chat_id, message_id))
        self.db.commit()

    def cards(self, review_id):
        return self._all("SELECT chat_id, message_id FROM cards WHERE review_id = ?", review_id)

    def get_meta(self, key, default=None):
        row = self._one("SELECT value FROM meta WHERE key = ?", key)
        return row["value"] if row else default

    def set_meta(self, key, value):
        self.db.execute("INSERT INTO meta (key, value) VALUES (?, ?) "
                        "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, str(value)))
        self.db.commit()
