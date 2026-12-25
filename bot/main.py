import os
import time

from logic import ReviewBot
from storage import Storage
from tg import Api


def main():
    api = Api(os.environ["BOT_TOKEN"])
    store = Storage("reviews.db")
    admins = [int(x) for x in os.environ.get("ADMIN_ID", "").split(",") if x.strip()]
    bot = ReviewBot(api, store, admins)
    me = api.call("getMe")
    print("бот запущен:", "@" + me["username"])

    offset = None
    while True:
        for upd in api.get_updates(offset):
            offset = upd["update_id"] + 1
            bot.handle(upd)
        time.sleep(0.2)


if __name__ == "__main__":
    main()
