import unittest

from logic import ReviewBot
from storage import Storage
from tests.fakes import FakeApi, FakePublisher, callback, message

CLIENT = 5
MASTER = 77


class BotTestCase(unittest.TestCase):
    def setUp(self):
        self.api = FakeApi()
        self.store = Storage(":memory:")
        self.pub = FakePublisher()
        self.bot = ReviewBot(self.api, self.store, [MASTER], [self.pub])

    def say(self, text, user=CLIENT):
        self.bot.handle(message(user, text))

    def press(self, data, user=CLIENT):
        self.bot.handle(callback(user, data))

    def leave_review(self, user=CLIENT, name="Оля", rating=5, text="Положили плитку быстро и ровно"):
        self.say("/start", user)
        self.say(name, user)
        review = self.store.draft_for(user)
        self.press(f"rate:{review['id']}:{rating}", user)
        self.say(text, user)
        return self.store.get(review["id"])


class ClientTest(BotTestCase):
    def test_full_review(self):
        review = self.leave_review()
        self.assertEqual(review["status"], "pending")
        self.assertEqual((review["name"], review["rating"]), ("Оля", 5))
        self.assertIn("после проверки", self.api.last(CLIENT))
        # мастеру пришла карточка с кнопками
        chat, text, keyboard = self.api.sent[-1]
        self.assertEqual(chat, MASTER)
        self.assertIn("Положили плитку", text)
        self.assertEqual(keyboard[0][0]["callback_data"], f"ok:{review['id']}")

    def test_without_start(self):
        self.say("привет")
        self.assertIn("/start", self.api.last(CLIENT))

    def test_too_long_name(self):
        self.say("/start")
        self.say("я" * 41)
        self.assertEqual(self.store.draft_for(CLIENT)["step"], "name")

    def test_too_short_text(self):
        self.say("/start")
        self.say("Оля")
        draft = self.store.draft_for(CLIENT)
        self.press(f"rate:{draft['id']}:4")
        self.say("ок")
        self.assertEqual(self.store.draft_for(CLIENT)["step"], "text")

    def test_photo_instead_of_text(self):
        self.say("/start")
        self.bot.handle(message(CLIENT, photo=[{}]))
        self.assertIn("только текст", self.api.last(CLIENT))

    def test_old_rating_button(self):
        self.say("/start")
        self.say("Оля")
        old = self.store.draft_for(CLIENT)["id"]
        self.say("/start")
        self.press(f"rate:{old}:5")
        self.assertIn("неактуальна", self.api.answers[-1])

    def test_bad_callback_data(self):
        # главное, что бот не падает и отвечает на каждое нажатие
        for data in ("rate:x", "ok:", "ok:1:2", "что-то"):
            self.press(data, MASTER)
        self.assertEqual(len(self.api.answers), 4)

    def test_one_pending_at_a_time(self):
        self.leave_review()
        self.say("/start")
        self.assertIn("на проверке", self.api.last(CLIENT))

    def test_per_day_limit(self):
        for _ in range(3):
            review = self.leave_review()
            self.press(f"no:{review['id']}", MASTER)
        self.say("/start")
        self.assertIn("завтра", self.api.last(CLIENT))

    def test_cancel(self):
        self.say("/start")
        self.say("/cancel")
        self.assertIsNone(self.store.draft_for(CLIENT))

    def test_myid(self):
        self.say("/myid")
        self.assertEqual(self.api.last(CLIENT), f"Ваш id: {CLIENT}")


class MasterTest(BotTestCase):
    def test_approve(self):
        review = self.leave_review()
        self.press(f"ok:{review['id']}", MASTER)
        self.assertEqual(self.store.get(review["id"])["status"], "approved")
        self.assertEqual([r["id"] for r in self.pub.payloads[-1]["reviews"]], [review["id"]])
        self.assertIn("опубликован", self.api.last(CLIENT))
        self.assertIn("✅", self.api.edited[-1][2])

    def test_reject(self):
        review = self.leave_review()
        self.press(f"no:{review['id']}", MASTER)
        self.assertEqual(self.store.get(review["id"])["status"], "rejected")
        self.assertEqual(self.pub.payloads, [])

    def test_twice(self):
        review = self.leave_review()
        self.press(f"ok:{review['id']}", MASTER)
        self.press(f"no:{review['id']}", MASTER)
        self.assertEqual(self.store.get(review["id"])["status"], "approved")
        self.assertIn("уже решено", self.api.answers[-1])

    def test_only_master_decides(self):
        review = self.leave_review()
        self.press(f"ok:{review['id']}", CLIENT)
        self.assertEqual(self.store.get(review["id"])["status"], "pending")

    def test_several_masters(self):
        self.bot.admin_ids = [MASTER, 78]
        review = self.leave_review()
        self.press(f"ok:{review['id']}", 78)
        # карточка поправлена у обоих
        cards = [chat for chat, _, text in self.api.edited if "✅" in text]
        self.assertEqual(sorted(cards), [MASTER, 78])

    def test_blocked_master_does_not_break_others(self):
        self.api.blocked.add(66)
        self.bot.admin_ids = [66, MASTER]
        review = self.leave_review()
        self.assertEqual(self.store.cards(review["id"])[0]["chat_id"], MASTER)

    def test_hide_and_show(self):
        review = self.leave_review()
        self.press(f"ok:{review['id']}", MASTER)
        self.say(f"/hide {review['id']}", MASTER)
        self.assertEqual(self.pub.payloads[-1]["reviews"], [])
        self.say(f"/show {review['id']}", MASTER)
        self.assertEqual(len(self.pub.payloads[-1]["reviews"]), 1)

    def test_list_and_pending(self):
        review = self.leave_review()
        self.say("/pending", MASTER)
        self.assertIn("Положили плитку", self.api.last(MASTER))
        self.press(f"ok:{review['id']}", MASTER)
        self.say("/list", MASTER)
        self.assertIn(f"№{review['id']}", self.api.last(MASTER))

    def test_master_can_try_client_flow(self):
        self.say("/start", MASTER)
        self.assertIn("/pending", self.api.last(MASTER))
        self.say("/start review", MASTER)
        self.assertIsNotNone(self.store.draft_for(MASTER))


class PublishFailTest(BotTestCase):
    def test_master_hears_about_failure_once(self):
        self.pub.error = RuntimeError("GitHub ответил 500")
        review = self.leave_review()
        self.press(f"ok:{review['id']}", MASTER)
        self.bot.publish()
        failures = [t for t in self.api.texts(MASTER) if "Не получилось" in t]
        self.assertEqual(len(failures), 1)
        self.assertTrue(self.bot.publish_failed())
        self.assertIn("скоро", self.api.last(CLIENT))

        self.pub.error = None
        self.assertTrue(self.bot.publish())
        self.assertFalse(self.bot.publish_failed())
        self.assertIn("в порядке", self.api.last(MASTER))


if __name__ == "__main__":
    unittest.main()
