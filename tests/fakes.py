class FakeApi:
    """Вместо телеграма: запоминает, что бот отправил."""

    def __init__(self, blocked=()):
        self.sent = []
        self.edited = []
        self.answers = []
        self.blocked = set(blocked)
        self._id = 100

    def send(self, chat_id, text, keyboard=None):
        if chat_id in self.blocked:
            raise RuntimeError("Forbidden: bot was blocked by the user")
        self._id += 1
        self.sent.append((chat_id, text, keyboard))
        return {"message_id": self._id}

    def edit(self, chat_id, message_id, text, keyboard=None):
        self.edited.append((chat_id, message_id, text))

    def answer(self, callback_id, text=None):
        self.answers.append(text)

    def texts(self, chat_id):
        return [t for c, t, _ in self.sent if c == chat_id]

    def last(self, chat_id):
        return self.texts(chat_id)[-1]


class FakePublisher:
    def __init__(self):
        self.payloads = []
        self.error = None

    def publish(self, payload):
        if self.error:
            raise self.error
        self.payloads.append(payload)


def message(user_id, text=None, **extra):
    msg = {"chat": {"id": user_id, "type": "private"}, "from": {"id": user_id}}
    if text is not None:
        msg["text"] = text
    msg.update(extra)
    return {"message": msg}


def callback(user_id, data, message_id=9):
    return {"callback_query": {"id": "cb", "from": {"id": user_id}, "data": data,
                               "message": {"message_id": message_id, "chat": {"id": user_id}}}}
