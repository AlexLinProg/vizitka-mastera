import os
import time

from tg import Api


def main():
    api = Api(os.environ["BOT_TOKEN"])
    me = api.call("getMe")
    print("бот запущен:", "@" + me["username"])

    offset = None
    while True:
        for upd in api.get_updates(offset):
            offset = upd["update_id"] + 1
            msg = upd.get("message")
            if msg and msg.get("text", "").startswith("/start"):
                api.send(msg["chat"]["id"], "Привет! Тут можно оставить отзыв о работе мастера.")
        time.sleep(0.2)


if __name__ == "__main__":
    main()
