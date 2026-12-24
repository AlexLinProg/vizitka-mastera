class ReviewBot:
    """Вся логика бота: получает апдейт от телеграма и решает, что ответить."""

    def __init__(self, api, store):
        self.api = api
        self.store = store

    def handle(self, update):
        msg = update.get("message")
        if msg and msg.get("chat", {}).get("type") == "private":
            self.on_message(msg)

    def on_message(self, msg):
        chat_id = msg["chat"]["id"]
        user = msg.get("from", {})
        user_id = user.get("id", chat_id)
        text = (msg.get("text") or "").strip()

        if text.startswith("/start"):
            self.store.start_draft(user_id, user.get("username"))
            self.api.send(chat_id, "Здравствуйте! Тут можно оставить отзыв о работе мастера.\n\n"
                                   "Как вас зовут? Это имя будет видно на сайте.")
            return

        draft = self.store.draft_for(user_id)
        if not draft:
            self.api.send(chat_id, "Чтобы оставить отзыв, нажмите /start")
            return

        if draft["step"] == "name":
            self.store.update(draft["id"], name=text, step="rating")
            self.api.send(chat_id, "Спасибо! Оцените работу от 1 до 5.")
        elif draft["step"] == "rating":
            if text not in ("1", "2", "3", "4", "5"):
                self.api.send(chat_id, "Напишите цифру от 1 до 5.")
                return
            self.store.update(draft["id"], rating=int(text), step="text")
            self.api.send(chat_id, "Теперь пара слов о работе: что делали, как всё прошло.")
        elif draft["step"] == "text":
            self.store.update(draft["id"], text=text)
            self.store.submit(draft["id"])
            self.api.send(chat_id, "Спасибо за отзыв! Он появится на сайте после проверки.")
