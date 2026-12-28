from datetime import datetime, timedelta, timezone

from publish import build_payload
from tg import button

NAME_MAX = 40
TEXT_MIN = 10
TEXT_MAX = 1000
PER_DAY = 3  # сколько отзывов один человек может отправить за сутки

ADMIN_HELP = """Вы мастер в этом боте. Что можно:

/pending - отзывы, которые ждут проверки
/list - что сейчас на сайте
/hide 12 - убрать отзыв №12 с сайта
/show 12 - вернуть его обратно
/myid - ваш id

Новые отзывы приходят сюда сами, с кнопками. Чтобы проверить, как бот выглядит для клиента, нажмите /start review"""


def rating_keyboard(review_id):
    return [[button(str(n) + " ★", f"rate:{review_id}:{n}") for n in range(1, 6)]]


def moderation_keyboard(review_id):
    return [[button("✅ Опубликовать", f"ok:{review_id}"), button("❌ Отклонить", f"no:{review_id}")]]


def review_card(review):
    who = review["name"]
    if review.get("username"):
        who += f" (@{review['username']})"
    return (f"Новый отзыв #{review['id']}\n"
            f"От: {who}\n"
            f"Оценка: {'★' * (review['rating'] or 0)}\n\n"
            f"{review['text']}")


def short(text, limit=60):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rstrip() + "..."


class ReviewBot:
    """Вся логика бота: получает апдейт от телеграма и решает, что ответить."""

    def __init__(self, api, store, admin_ids, publishers=()):
        self.api = api
        self.store = store
        self.admin_ids = list(admin_ids)
        self.publishers = list(publishers)

    def publish(self):
        payload = build_payload(self.store)
        for pub in self.publishers:
            pub.publish(payload)

    def handle(self, update):
        msg = update.get("message")
        if msg and msg.get("chat", {}).get("type") == "private":
            self.on_message(msg)
        elif update.get("callback_query"):
            self.on_callback(update["callback_query"])

    def on_message(self, msg):
        chat_id = msg["chat"]["id"]
        user = msg.get("from", {})
        user_id = user.get("id", chat_id)
        text = (msg.get("text") or "").strip()

        if text == "/myid":
            # нужно мастеру при настройке: этот номер пишется в ADMIN_ID
            self.api.send(chat_id, f"Ваш id: {user_id}")
            return

        if text == "/cancel":
            if self.store.drop_draft(user_id):
                self.api.send(chat_id, "Хорошо, отзыв отменён. Если передумаете, нажмите /start")
            else:
                self.api.send(chat_id, "Отменять нечего)")
            return

        if user_id in self.admin_ids and self.on_admin_command(chat_id, text):
            return

        if text.startswith("/start"):
            if self.store.pending_for(user_id):
                self.api.send(chat_id, "Ваш прошлый отзыв ещё у мастера на проверке. "
                                       "Как только он его посмотрит, можно будет оставить новый.")
                return
            day_ago = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
            if self.store.submitted_since(user_id, day_ago) >= PER_DAY:
                self.api.send(chat_id, "Вы уже оставили несколько отзывов сегодня. Попробуйте завтра)")
                return
            self.store.start_draft(user_id, user.get("username"))
            self.api.send(chat_id, "Здравствуйте! Тут можно оставить отзыв о работе мастера.\n\n"
                                   "Как вас зовут? Это имя будет видно на сайте.\n"
                                   "Передумали - нажмите /cancel")
            return

        draft = self.store.draft_for(user_id)
        if not draft:
            self.api.send(chat_id, "Чтобы оставить отзыв, нажмите /start")
            return

        if not text:
            self.api.send(chat_id, "Пока что принимаю только текст, напишите словами)")
            return

        if draft["step"] == "name":
            if len(text) > NAME_MAX:
                self.api.send(chat_id, f"Слишком длинно, напишите имя покороче (до {NAME_MAX} символов).")
                return
            self.store.update(draft["id"], name=text, step="rating")
            self.api.send(chat_id, "Спасибо! Оцените работу от 1 до 5.", rating_keyboard(draft["id"]))
        elif draft["step"] == "rating":
            self.api.send(chat_id, "Выберите оценку кнопкой под сообщением.", rating_keyboard(draft["id"]))
        elif draft["step"] == "text":
            if len(text) < TEXT_MIN:
                self.api.send(chat_id, "Напишите чуть подробнее, хотя бы пару предложений.")
                return
            if len(text) > TEXT_MAX:
                self.api.send(chat_id, f"Получилось очень длинно, сократите до {TEXT_MAX} символов, пожалуйста.")
                return
            self.store.update(draft["id"], text=text)
            review = self.store.submit(draft["id"])
            self.api.send(chat_id, "Спасибо за отзыв! Он появится на сайте после проверки.")
            self.notify_admins(review)

    def on_admin_command(self, chat_id, text):
        """Команды мастера. Возвращает False, если это не команда мастера."""
        cmd, _, arg = text.partition(" ")
        if cmd in ("/start", "/help") and arg != "review":
            self.api.send(chat_id, ADMIN_HELP)
        elif cmd == "/pending":
            pending = self.store.by_status("pending")
            if not pending:
                self.api.send(chat_id, "Новых отзывов нет")
            for review in reversed(pending):
                sent = self.api.send(chat_id, review_card(review), moderation_keyboard(review["id"]))
                self.store.add_card(review["id"], chat_id, sent["message_id"])
        elif cmd == "/list":
            approved = self.store.by_status("approved")
            if not approved:
                self.api.send(chat_id, "На сайте пока нет отзывов")
            else:
                lines = [f"№{r['id']} {r['name']}, {'★' * r['rating']}: {short(r['text'])}" for r in approved]
                self.api.send(chat_id, "Сейчас на сайте:\n\n" + "\n".join(lines) + "\n\nУбрать: /hide и номер")
        elif cmd in ("/hide", "/show"):
            self.toggle(chat_id, cmd, arg)
        else:
            return False
        return True

    def toggle(self, chat_id, cmd, arg):
        if not arg.strip().lstrip("№").isdigit():
            self.api.send(chat_id, f"Напишите номер отзыва, например {cmd} 12")
            return
        review = self.store.get(int(arg.strip().lstrip("№")))
        want_from, want_to = ("approved", "hidden") if cmd == "/hide" else ("hidden", "approved")
        if not review or review["status"] != want_from:
            what = "на сайте" if cmd == "/hide" else "среди скрытых"
            self.api.send(chat_id, f"Отзыва с таким номером {what} нет")
            return
        self.store.set_status(review["id"], want_to)
        self.publish()
        done = "убран с сайта" if cmd == "/hide" else "снова на сайте"
        self.api.send(chat_id, f"Отзыв №{review['id']} {done}")

    def notify_admins(self, review):
        for admin_id in self.admin_ids:
            sent = self.api.send(admin_id, review_card(review), moderation_keyboard(review["id"]))
            self.store.add_card(review["id"], admin_id, sent["message_id"])

    def on_callback(self, cb):
        data = cb.get("data") or ""
        user_id = cb["from"]["id"]
        chat_id = cb.get("message", {}).get("chat", {}).get("id", user_id)

        if data.startswith("rate:"):
            _, review_id, rating = data.split(":")
            draft = self.store.draft_for(user_id)
            if not draft or draft["id"] != int(review_id) or draft["step"] != "rating":
                self.api.answer(cb["id"], "Эта анкета уже неактуальна, нажмите /start")
                return
            self.store.update(draft["id"], rating=int(rating), step="text")
            self.api.answer(cb["id"])
            self.api.edit(chat_id, cb["message"]["message_id"], "Ваша оценка: " + "★" * int(rating))
            self.api.send(chat_id, "Теперь пара слов о работе: что делали, как всё прошло.")
            return

        if data.startswith(("ok:", "no:")):
            self.on_decision(cb, data)
            return

        self.api.answer(cb["id"])

    def on_decision(self, cb, data):
        if cb["from"]["id"] not in self.admin_ids:
            self.api.answer(cb["id"], "Это может сделать только мастер")
            return
        action, review_id = data.split(":")
        review = self.store.get(int(review_id))
        if not review or review["status"] != "pending":
            self.api.answer(cb["id"], "По этому отзыву уже решено")
            return

        if action == "ok":
            review = self.store.set_status(review["id"], "approved")
            mark = "✅ Опубликован"
        else:
            review = self.store.set_status(review["id"], "rejected")
            mark = "❌ Отклонён"
        self.api.answer(cb["id"], mark)

        # карточка могла уйти нескольким мастерам, правим у всех
        for card in self.store.cards(review["id"]):
            self.api.edit(card["chat_id"], card["message_id"], review_card(review) + "\n\n" + mark)

        if action == "ok":
            self.publish()
            self.api.send(review["user_id"], "Ваш отзыв опубликован на сайте. Спасибо!")
