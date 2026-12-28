import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

KEYS = ("BOT_TOKEN", "ADMIN_ID", "DB_PATH", "REVIEWS_JSON",
        "GITHUB_TOKEN", "GITHUB_REPO", "GITHUB_PATH", "GITHUB_BRANCH")


class ConfigError(Exception):
    pass


def read_env(path):
    """Простой разбор файла настроек: KEY=value, пустые строки и # пропускаем."""
    values = {}
    if not Path(path).exists():
        return values
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


class Config:
    def __init__(self, env):
        self.token = env.get("BOT_TOKEN", "").strip()
        if not self.token:
            raise ConfigError("Не задан BOT_TOKEN. Скопируйте .env.example в .env и впишите токен от @BotFather.")

        self.admin_ids = []
        for part in env.get("ADMIN_ID", "").replace(" ", "").split(","):
            if not part:
                continue
            if not part.lstrip("-").isdigit():
                raise ConfigError(f"ADMIN_ID должен быть числом, а не {part!r}. Узнать свой id: /myid в боте.")
            self.admin_ids.append(int(part))

        self.db_path = self._path(env.get("DB_PATH") or "reviews.db")
        self.reviews_json = self._path(env.get("REVIEWS_JSON") or "site/reviews.json")

        self.github_token = env.get("GITHUB_TOKEN", "").strip()
        self.github_repo = env.get("GITHUB_REPO", "").strip()
        self.github_path = env.get("GITHUB_PATH", "").strip() or "site/reviews.json"
        self.github_branch = env.get("GITHUB_BRANCH", "").strip() or "main"
        if self.github_token and self.github_repo.count("/") != 1:
            raise ConfigError("GITHUB_REPO нужно писать как логин/репозиторий, например ivan/master-site")

    @property
    def use_github(self):
        return bool(self.github_token)

    @staticmethod
    def _path(value):
        path = Path(value).expanduser()
        return path if path.is_absolute() else ROOT / path


def load(env_file=ROOT / ".env"):
    env = read_env(env_file)
    # переменные окружения важнее файла, так удобнее на сервере
    env.update({k: v for k, v in os.environ.items() if k in KEYS})
    return Config(env)
