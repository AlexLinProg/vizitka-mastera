import base64
import json
import tempfile
import unittest
from pathlib import Path

from publish import GithubPublisher, LocalPublisher, PublishError, build_payload
from storage import Storage

PAYLOAD = {"updated": "2026-01-01T00:00:00+00:00",
           "reviews": [{"id": 1, "name": "Оля", "rating": 5, "text": "Хорошо", "date": "2026-01-01"}]}


class PayloadTest(unittest.TestCase):
    def test_only_approved(self):
        store = Storage(":memory:")
        for status in ("approved", "rejected", "hidden"):
            r = store.start_draft(1)
            store.update(r["id"], name=status, rating=4, text="текст")
            store.submit(r["id"])
            store.set_status(r["id"], status)
        reviews = build_payload(store)["reviews"]
        self.assertEqual([r["name"] for r in reviews], ["approved"])
        self.assertEqual(set(reviews[0]), {"id", "name", "rating", "text", "date"})


class LocalTest(unittest.TestCase):
    def test_writes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "site" / "reviews.json"
            LocalPublisher(path).publish(PAYLOAD)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), PAYLOAD)
            self.assertEqual(list(path.parent.iterdir()), [path])  # временный файл не остался


class FakeGithub(GithubPublisher):
    """Вместо настоящих запросов отдаёт заранее заданные ответы."""

    def __init__(self, *responses):
        super().__init__("secret", "ivan/site")
        self.responses = list(responses)
        self.requests = []

    def _request(self, method, url, body=None):
        self.requests.append((method, url, body))
        return self.responses.pop(0)


def file_on_github(reviews, sha="abc"):
    content = base64.b64encode(json.dumps({"reviews": reviews}).encode("utf-8")).decode("ascii")
    return 200, {"sha": sha, "content": content}


class GithubTest(unittest.TestCase):
    def test_creates_file(self):
        github = FakeGithub((404, {}), (201, {}))
        self.assertTrue(github.publish(PAYLOAD))
        method, url, body = github.requests[1]
        self.assertEqual(method, "PUT")
        self.assertTrue(url.endswith("/repos/ivan/site/contents/site/reviews.json"))
        self.assertNotIn("sha", body)
        self.assertEqual(json.loads(base64.b64decode(body["content"])), PAYLOAD)

    def test_updates_file(self):
        github = FakeGithub(file_on_github([]), (200, {}))
        self.assertTrue(github.publish(PAYLOAD))
        self.assertEqual(github.requests[1][2]["sha"], "abc")

    def test_skips_same_content(self):
        github = FakeGithub(file_on_github(PAYLOAD["reviews"]))
        self.assertFalse(github.publish(PAYLOAD))
        self.assertEqual(len(github.requests), 1)

    def test_retries_on_conflict(self):
        github = FakeGithub(file_on_github([]), (409, {}), file_on_github([], sha="new"), (200, {}))
        self.assertTrue(github.publish(PAYLOAD))
        self.assertEqual(github.requests[3][2]["sha"], "new")

    def test_bad_token(self):
        github = FakeGithub((401, {"message": "Bad credentials"}))
        with self.assertRaises(PublishError) as err:
            github.publish(PAYLOAD)
        self.assertIn("GITHUB_TOKEN", str(err.exception))
        self.assertNotIn("secret", str(err.exception))  # сам токен в сообщение не попадает


if __name__ == "__main__":
    unittest.main()
