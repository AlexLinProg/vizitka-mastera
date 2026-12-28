import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from storage import now


def build_payload(store):
    """Одобренные отзывы в том виде, в каком их читает сайт (site/js/app.js)."""
    reviews = []
    for r in store.by_status("approved"):
        reviews.append({
            "id": r["id"],
            "name": r["name"],
            "rating": r["rating"],
            "text": r["text"],
            "date": (r["submitted_at"] or r["created_at"])[:10],
        })
    return {"updated": now(), "reviews": reviews}


def to_json(payload):
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


class LocalPublisher:
    """Пишет reviews.json в папку сайта, если сайт лежит на том же сервере."""

    def __init__(self, path):
        self.path = Path(path)

    def publish(self, payload):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # сначала во временный файл, чтобы сайт не прочитал половину
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(to_json(payload), encoding="utf-8")
        os.replace(tmp, self.path)


class PublishError(Exception):
    pass


class GithubPublisher:
    """Обновляет reviews.json в репозитории на GitHub, если сайт живёт на GitHub Pages.

    Нужен fine-grained токен с доступом только к этому репозиторию (Contents: Read and write).
    """

    API = "https://api.github.com"

    def __init__(self, token, repo, path="site/reviews.json", branch="main", timeout=30):
        self.token = token
        self.repo = repo
        self.path = path.lstrip("/")
        self.branch = branch
        self.timeout = timeout

    def _request(self, method, url, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": "Bearer " + self.token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "master-reviews-bot",
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as e:
            try:
                info = json.loads(e.read().decode("utf-8") or "{}")
            except ValueError:
                info = {}
            return e.code, info

    def _url(self):
        return f"{self.API}/repos/{self.repo}/contents/{urllib.parse.quote(self.path)}"

    def current(self):
        """sha и содержимое файла в репозитории, или (None, None), если файла ещё нет."""
        status, info = self._request("GET", self._url() + "?ref=" + urllib.parse.quote(self.branch))
        if status == 404:
            return None, None
        if status != 200:
            raise PublishError(self._explain(status, info))
        try:
            content = json.loads(base64.b64decode(info.get("content", "")).decode("utf-8"))
        except ValueError:
            content = None
        return info.get("sha"), content

    def publish(self, payload):
        for _ in range(2):
            sha, old = self.current()
            if old and old.get("reviews") == payload["reviews"]:
                return False  # на сайте уже то же самое, лишний коммит не нужен
            body = {
                "message": "обновил отзывы",
                "content": base64.b64encode(to_json(payload).encode("utf-8")).decode("ascii"),
                "branch": self.branch,
            }
            if sha:
                body["sha"] = sha
            status, info = self._request("PUT", self._url(), body)
            if status in (200, 201):
                return True
            # 409 - файл успели поменять, пока мы его читали, пробуем ещё раз
            if status != 409:
                break
        raise PublishError(self._explain(status, info))

    def _explain(self, status, info):
        msg = info.get("message", "")
        if status == 401:
            return "GitHub не принял токен: проверьте GITHUB_TOKEN или выпустите новый"
        if status in (403, 404):
            return (f"GitHub ответил {status} ({msg}): проверьте GITHUB_REPO и что у токена есть доступ "
                    "к этому репозиторию с правом Contents: Read and write")
        return f"GitHub ответил {status}: {msg}"
