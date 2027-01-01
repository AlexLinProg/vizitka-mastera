import tempfile
import unittest
from pathlib import Path

import config


class ConfigTest(unittest.TestCase):
    def test_read_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings"
            path.write_text('# комментарий\n\nBOT_TOKEN="123:abc"\nADMIN_ID = 11, 22\n', encoding="utf-8")
            env = config.read_env(path)
        self.assertEqual(env, {"BOT_TOKEN": "123:abc", "ADMIN_ID": "11, 22"})

    def test_missing_file(self):
        self.assertEqual(config.read_env("/nonexistent/file"), {})

    def test_defaults(self):
        cfg = config.Config({"BOT_TOKEN": "x", "ADMIN_ID": "11, 22"})
        self.assertEqual(cfg.admin_ids, [11, 22])
        self.assertEqual(cfg.reviews_json, config.ROOT / "site" / "reviews.json")
        self.assertFalse(cfg.use_github)

    def test_github(self):
        cfg = config.Config({"BOT_TOKEN": "x", "GITHUB_TOKEN": "t", "GITHUB_REPO": "ivan/site"})
        self.assertTrue(cfg.use_github)
        self.assertEqual((cfg.github_path, cfg.github_branch), ("site/reviews.json", "main"))

    def test_errors(self):
        for env in ({}, {"BOT_TOKEN": "x", "ADMIN_ID": "@ivan"},
                    {"BOT_TOKEN": "x", "GITHUB_TOKEN": "t", "GITHUB_REPO": "site"}):
            with self.assertRaises(config.ConfigError):
                config.Config(env)


if __name__ == "__main__":
    unittest.main()
