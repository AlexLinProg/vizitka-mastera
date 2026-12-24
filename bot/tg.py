import json
import urllib.error
import urllib.request


class TelegramError(Exception):
    pass


class Api:
    """Минимальный клиент Bot API, чтобы не тащить зависимости."""

    def __init__(self, token, timeout=40):
        self.base = "https://api.telegram.org/bot" + token + "/"
        self.timeout = timeout

    def call(self, method, **params):
        params = {k: v for k, v in params.items() if v is not None}
        data = json.dumps(params).encode("utf-8")
        req = urllib.request.Request(self.base + method, data=data,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            # телеграм на ошибки отвечает 4xx, но с описанием в теле
            try:
                body = json.loads(e.read().decode("utf-8"))
            except ValueError:
                raise TelegramError(f"{method}: HTTP {e.code}") from None
        if not body.get("ok"):
            raise TelegramError(f"{method}: {body.get('description', 'unknown error')}")
        return body["result"]

    def get_updates(self, offset=None, timeout=30):
        return self.call("getUpdates", offset=offset, timeout=timeout,
                         allowed_updates=["message", "callback_query"])

    def send(self, chat_id, text, keyboard=None):
        markup = {"inline_keyboard": keyboard} if keyboard else None
        return self.call("sendMessage", chat_id=chat_id, text=text, reply_markup=markup)

    def edit(self, chat_id, message_id, text, keyboard=None):
        markup = {"inline_keyboard": keyboard} if keyboard else None
        return self.call("editMessageText", chat_id=chat_id, message_id=message_id,
                         text=text, reply_markup=markup)

    def answer(self, callback_id, text=None):
        return self.call("answerCallbackQuery", callback_query_id=callback_id, text=text)


def button(text, data):
    return {"text": text, "callback_data": data}
