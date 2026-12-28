import os
import time
from pathlib import Path

from logic import ReviewBot
from publish import LocalPublisher
from storage import Storage
from tg import Api


def main():
    api = Api(os.environ["BOT_TOKEN"])
    store = Storage("reviews.db")
    admins = [int(x) for x in os.environ.get("ADMIN_ID", "").split(",") if x.strip()]
    root = Path(__file__).resolve().parent.parent
    site_json = LocalPublisher(root / "site" / "reviews.json")
    bot = ReviewBot(api, store, admins, [site_json])
    me = api.call("getMe")
    print("бот запущен:", "@" + me["username"])
    if not admins:
        print("ADMIN_ID не задан, отзывы некому проверять.")
        print("Напишите боту /myid, впишите число в ADMIN_ID и перезапустите бота.")

    # offset храним в базе, чтобы после перезапуска не получить старые сообщения второй раз
    offset = store.get_meta("offset")
    offset = int(offset) if offset else None
    while True:
        for upd in api.get_updates(offset):
            offset = upd["update_id"] + 1
            bot.handle(upd)
            store.set_meta("offset", offset)
        time.sleep(0.2)


if __name__ == "__main__":
    main()
