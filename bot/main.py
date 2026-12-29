import logging
import sys
import time

import config
from logic import ReviewBot
from publish import GithubPublisher, LocalPublisher
from storage import Storage
from tg import Api

log = logging.getLogger("bot")

RETRY_PUBLISH = 300  # раз в сколько секунд повторять выгрузку, если она не удалась


def make_publisher(cfg):
    if cfg.use_github:
        log.info("отзывы публикуются в github: %s, %s", cfg.github_repo, cfg.github_path)
        return GithubPublisher(cfg.github_token, cfg.github_repo, cfg.github_path, cfg.github_branch)
    log.info("отзывы пишутся в файл: %s", cfg.reviews_json)
    return LocalPublisher(cfg.reviews_json)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        cfg = config.load()
    except config.ConfigError as e:
        sys.exit(str(e))
    api = Api(cfg.token)
    store = Storage(cfg.db_path)
    bot = ReviewBot(api, store, cfg.admin_ids, [make_publisher(cfg)])

    me = None
    while me is None:
        try:
            me = api.call("getMe")
        except Exception as e:
            # неверный токен лучше показать сразу, а не крутиться вечно
            if "Unauthorized" in str(e) or "Not Found" in str(e):
                sys.exit("Телеграм не принял BOT_TOKEN, проверьте его в .env")
            log.warning("телеграм недоступен (%s), жду 10 секунд", e)
            time.sleep(10)
    log.info("бот запущен: @%s", me["username"])
    if not cfg.admin_ids:
        log.warning("ADMIN_ID не задан, отзывы некому проверять. "
                    "Напишите боту /myid, впишите число в ADMIN_ID и перезапустите бота.")

    # на случай, если отзывы менялись, пока бот был выключен
    bot.publish()
    last_publish = time.monotonic()

    # offset храним в базе, чтобы после перезапуска не получить старые сообщения второй раз
    offset = store.get_meta("offset")
    offset = int(offset) if offset else None
    pause = 1
    while True:
        try:
            updates = api.get_updates(offset)
            pause = 1
        except Exception as e:
            log.warning("ошибка связи с телеграмом: %s, повтор через %s с", e, pause)
            time.sleep(pause)
            pause = min(pause * 2, 60)
            continue

        for upd in updates:
            offset = upd["update_id"] + 1
            try:
                bot.handle(upd)
            except Exception:
                # одно кривое сообщение не должно останавливать бота
                log.exception("ошибка при обработке сообщения")
            store.set_meta("offset", offset)

        if bot.publish_failed() and time.monotonic() - last_publish > RETRY_PUBLISH:
            bot.publish()
            last_publish = time.monotonic()
        time.sleep(0.2)


if __name__ == "__main__":
    main()
