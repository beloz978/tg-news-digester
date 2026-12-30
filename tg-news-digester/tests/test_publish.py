import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import publish


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.post = Path(self.tmp.name) / "post.json"
        self.messages = ["<b>Часть 1</b>", "Часть 2", "Часть 3"]
        self.write_post(self.messages)

    def write_post(self, messages):
        self.post.write_text(json.dumps({"messages": messages}), encoding="utf-8")

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = publish.main([str(self.post), *args])
        return code, out.getvalue(), err.getvalue()

    def test_preview_needs_no_credentials_and_never_opens_network(self):
        with patch.dict(os.environ, {}, clear=True), patch("publish.urlopen") as network:
            code, out, err = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("Часть 3", out)
        self.assertEqual(err, "")
        network.assert_not_called()

    def test_validates_entire_series_before_first_send(self):
        self.write_post(["valid", "<script>bad</script>"])
        with patch("publish.send_message") as sender:
            code, _, err = self.run_main("--send")
        self.assertEqual(code, 1)
        self.assertIn("Message 2", err)
        sender.assert_not_called()

    def test_limits_are_rendered_text_and_count_supplementary_characters(self):
        self.assertEqual(publish.validate_message("<b>" + "я" * 4096 + "</b>"), 4096)
        self.assertEqual(publish.validate_message("<i>&lt;&amp;&gt;</i>"), 3)
        self.assertEqual(publish.validate_message("&#x1F986;"), 2)
        with self.assertRaises(publish.PublishError):
            publish.validate_message("🦆" * 2049)

    def test_invalid_markup_fails_locally(self):
        for text in ("<b>oops", "<b><i>x</b></i>", "<a href='http://example.com'>x</a>",
                     "a & b", "<code><b>x</b></code>", "<b><code>x</code></b>"):
            with self.subTest(text=text), self.assertRaises(publish.PublishError):
                publish.validate_message(text)

    def test_posts_unicode_as_json_and_disables_link_previews(self):
        response = io.StringIO(json.dumps({"ok": True, "result": {"message_id": 42}}))
        with patch("publish.urlopen", return_value=response) as network:
            message_id = publish.send_message("fake-token", "@test", "<b>Привет 🦆</b>")
        request = network.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(message_id, 42)
        self.assertEqual(payload["text"], "<b>Привет 🦆</b>")
        self.assertEqual(payload["parse_mode"], "HTML")
        self.assertEqual(payload["chat_id"], "@test")
        self.assertEqual(payload["link_preview_options"], {"is_disabled": True})

    def test_delivery_error_never_exposes_token_or_retries(self):
        token = "SENSITIVE-TEST-TOKEN"
        error = URLError(f"https://api.telegram.org/bot{token}/sendMessage failed")
        with patch("publish.urlopen", side_effect=error) as network:
            with self.assertRaises(publish.PublishError) as caught:
                publish.send_message(token, "@test", "hello")
        self.assertNotIn(token, str(caught.exception))
        self.assertIn("may already have been sent", str(caught.exception))
        self.assertEqual(network.call_count, 1)

    def test_rate_limit_reports_wait_but_does_not_retry(self):
        body = io.BytesIO(b'{"parameters":{"retry_after":17}}')
        error = HTTPError("https://api.telegram.org/botSECRET/sendMessage", 429, "rate", {}, body)
        with patch("publish.urlopen", side_effect=error) as network:
            with self.assertRaises(publish.PublishError) as caught:
                publish.send_message("SECRET", "@test", "hello")
        self.assertIn("17 seconds", str(caught.exception))
        self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(network.call_count, 1)

    def test_stops_after_partial_failure_and_prints_successful_id(self):
        with patch.dict(os.environ, {"TG_BOT_TOKEN": "fake-token", "TG_CHANNEL_ID": "@test"}), \
                patch("publish.time.sleep"), \
                patch("publish.send_message", side_effect=[101, publish.PublishError("unconfirmed")]) as sender:
            code, out, err = self.run_main("--send")
        self.assertEqual(code, 1)
        self.assertEqual(sender.call_count, 2)
        self.assertIn("message_id=101", out)
        self.assertIn("Stopped at message 2", err)
        self.assertIn("--start-at", err)

    def test_explicit_resume_sends_only_remaining_parts(self):
        with patch.dict(os.environ, {"TG_BOT_TOKEN": "fake-token", "TG_CHANNEL_ID": "@env"}), \
                patch("publish.send_message", return_value=103) as sender:
            code, _, _ = self.run_main("--send", "--channel", "@override", "--start-at", "3")
        self.assertEqual(code, 0)
        sender.assert_called_once_with("fake-token", "@override", "Часть 3")

    def test_bundled_issue_is_valid_and_has_evidence(self):
        path = Path(__file__).resolve().parents[1] / "posts/dbt-v2-2026-10-27.json"
        messages = publish.load_messages(path)
        bundle = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(messages), 4)
        self.assertEqual(bundle["as_of"], "2026-10-27")
        self.assertTrue(all(source["url"].startswith("https://") for source in bundle["sources"]))
        self.assertIn("эксперимент", messages[1])
        self.assertIn("OpenDBT", messages[2])


if __name__ == "__main__":
    unittest.main()
