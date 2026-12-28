import sys
import time

import config
from logic import ReviewBot
from publish import LocalPublisher
from storage import Storage
from tg import Api


def main():
    try:
        cfg = config.load()
    except config.ConfigError as e:
        sys.exit(str(e))
    api = Api(cfg.token)
    store = Storage(cfg.db_path)
    admins = cfg.admin_ids
    bot = ReviewBot(api, store, admins, [LocalPublisher(cfg.reviews_json)])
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
