import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import yaml

import review
import run


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cache_path = Path(self.tmp.name) / "draft.yaml"
        self.settings_path = Path(self.tmp.name) / "settings.json"
        self.state = {
            "schema_version": 1,
            "source": {"source_url": "https://t.me/example_channel/297", "channel": "example_channel",
                       "message_id": 297, "body": "Original"},
            "current": {"revision": 1, "messages": ["<b>Тестовый пост</b>"], "instructions": ""},
            "pending_instructions": "", "history": [], "approved_digest": None,
        }
        self.cache_path.write_text(yaml.safe_dump(self.state, allow_unicode=True), encoding="utf-8")
        self.settings_path.write_text(json.dumps({"chat_id_env": "TG_TEST_CHANNEL_ID"}), encoding="utf-8")
        self.args = ["--cache", str(self.cache_path), "--settings", str(self.settings_path)]

    def test_preview_of_unapproved_draft_never_sends_or_requires_credentials(self):
        with patch.dict(os.environ, {}, clear=True), patch("publish.send_message") as sender, \
                patch("sys.stdout", new=io.StringIO()) as out:
            self.assertEqual(run.main(self.args), 0)
        self.assertIn("Тестовый пост", out.getvalue())
        sender.assert_not_called()

    def test_send_requires_current_approval_and_numeric_test_id(self):
        with patch.dict(os.environ, {"TG_BOT_TOKEN": "fake", "TG_TEST_CHANNEL_ID": "-100123"}, clear=True), \
                patch("publish.send_message") as sender, patch("sys.stderr", new=io.StringIO()):
            self.assertEqual(run.main(self.args + ["--send"]), 1)
            review.Cache(self.cache_path).approve(review.digest(self.state))
            os.environ["TG_TEST_CHANNEL_ID"] = "https://t.me/+invite"
            self.assertEqual(run.main(self.args + ["--send"]), 1)
            sender.assert_not_called()

    def test_explicit_send_uses_approved_text_and_only_test_destination(self):
        review.Cache(self.cache_path).approve(review.digest(self.state))
        with patch.dict(os.environ, {"TG_BOT_TOKEN": "fake", "TG_TEST_CHANNEL_ID": "-100123",
                                    "TG_CHANNEL_ID": "@production"}, clear=True), \
                patch("publish.send_message", return_value=42) as sender, \
                patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(run.main(self.args + ["--send"]), 0)
        sender.assert_called_once_with("fake", "-100123", "<b>Тестовый пост</b>")


if __name__ == "__main__":
    unittest.main()
