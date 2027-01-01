import importlib.util
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

import publish

NY_DIR = Path(__file__).resolve().parents[2] / "data_career_is_back/ny2026"
# The script name has a hyphen, so it is loaded by path.
spec = importlib.util.spec_from_file_location("ny_test_posts", NY_DIR / "test-posts.py")
ny = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ny)

CHANNEL = "-1001234567890"
TOKEN = "SENSITIVE-TEST-TOKEN"
DAY_30 = ["<b>30-1</b>", "30-2", "30-3", "30-4"]


def chat(**overrides):
    """A getChat response for the private test channel, with optional changed fields."""
    info = {"id": int(CHANNEL), "type": "channel", "title": "NY trial"}
    info.update(overrides)
    return io.StringIO(json.dumps({"ok": True, "result": info}))


class NyTestPostsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        shutil.copy(NY_DIR / "settings.json", self.dir)  # the tracked settings, with fixture bundles
        self.write_day("30", DAY_30)
        self.write_day("31", ["<b>31-1</b>"])
        self.env_file = self.dir / ".env"
        self.env = {"TG_BOT_TOKEN": TOKEN, "TG_TEST_CHANNEL_ID": CHANNEL}

    def write_day(self, day, messages):
        (self.dir / f"2026-12-{day}.json").write_text(json.dumps({"messages": messages}), encoding="utf-8")

    def run_main(self, *args, env=None, typed=CHANNEL, network=None, sent=None):
        """Run the CLI with Telegram getChat, sendMessage and keyboard input mocked."""
        answer = {"side_effect": typed} if isinstance(typed, type) else {"return_value": typed}
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, self.env if env is None else env, clear=True), \
                patch.object(ny, "urlopen", **(network or {"return_value": chat()})) as self.network, \
                patch("publish.urlopen") as self.publish_network, \
                patch("publish.send_message", **(sent or {"side_effect": range(101, 200)})) as self.sender, \
                patch("builtins.input", **answer) as self.typed, \
                patch("time.sleep"), redirect_stdout(out), redirect_stderr(err):
            code = ny.main([*args, "--settings", str(self.dir / "settings.json"),
                            "--env-file", str(self.env_file)])
        return code, out.getvalue(), err.getvalue()

    def assert_nothing_sent(self, asked=False):
        self.sender.assert_not_called()
        self.publish_network.assert_not_called()
        if not asked:
            self.typed.assert_not_called()

    def test_preview_needs_no_network_or_credentials(self):
        code, out, err = self.run_main(env={})
        self.assertEqual((code, err), (0, ""))
        self.assertIn("30-1", out)
        self.assertIn("5/5", out)
        self.assertIn("31-1", out)
        self.network.assert_not_called()
        self.assert_nothing_sent()

    def test_preview_runs_in_a_fresh_interpreter_without_pyyaml(self):
        # A fresh process also catches a module-level import that this process already cached.
        blocked = ("import runpy, sys; sys.modules['yaml'] = None; sys.argv = sys.argv[1:]; "
                   "runpy.run_path(sys.argv[0], run_name='__main__')")
        result = subprocess.run([sys.executable, "-c", blocked, str(NY_DIR / "test-posts.py"), "31"],
                                env={"PYTHONIOENCODING": "utf-8"}, capture_output=True, encoding="utf-8")
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertIn("1/1", result.stdout)

    def test_send_without_pyyaml_fails_cleanly_before_any_network_call(self):
        with patch.dict(sys.modules, {"yaml": None, "review": None, "run": None}):
            code, _, err = self.run_main("31", "--send")
        self.assertEqual(code, 1)
        self.assertIn("run", err)
        self.network.assert_not_called()
        self.assert_nothing_sent()

    def test_tracked_drafts_are_four_messages_then_one_with_ps_marked_for_confirmation(self):
        out = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), patch.object(ny, "urlopen") as network, redirect_stdout(out):
            code = ny.main([])
        self.assertEqual(code, 0)
        network.assert_not_called()
        self.assertEqual(len(publish.load_messages(NY_DIR / "2026-12-30.json")), 4)
        last = publish.load_messages(NY_DIR / "2026-12-31.json")
        self.assertEqual(len(last), 1)
        self.assertIn("P.S.", last[0])
        self.assertIn("5/5", out.getvalue())
        notes = json.loads((NY_DIR / "2026-12-31.json").read_text(encoding="utf-8"))["pending_confirmation"]
        self.assertIn(notes[0], out.getvalue())

    def test_changed_message_count_is_rejected(self):
        self.write_day("30", DAY_30[:3])
        code, _, err = self.run_main("30", "--send")
        self.assertEqual(code, 1)
        self.assertIn("2026-12-30.json", err)
        self.network.assert_not_called()
        self.assert_nothing_sent()

    def test_invalid_last_message_stops_before_any_network_call(self):
        self.write_day("30", DAY_30[:3] + ["<script>bad</script>"])
        code, _, err = self.run_main("30", "--send")
        self.assertEqual(code, 1)
        self.assertIn("Message 4", err)
        self.network.assert_not_called()
        self.assert_nothing_sent()

    def test_send_requires_one_explicit_known_day(self):
        for args in (["--send"], ["all", "--send"], ["29", "--send"], ["29"]):
            with self.subTest(args=args), self.assertRaises(SystemExit) as caught:
                self.run_main(*args)
            self.assertEqual(caught.exception.code, 2)
            self.network.assert_not_called()
            self.assert_nothing_sent()

    def test_missing_test_channel_never_falls_back_to_another_channel(self):
        code, _, err = self.run_main("31", "--send", env={"TG_BOT_TOKEN": TOKEN, "TG_CHANNEL_ID": "-100999"})
        self.assertEqual(code, 1)
        self.assertIn("Нужны TG_BOT_TOKEN и числовой TG_TEST_CHANNEL_ID", err)
        self.network.assert_not_called()
        self.assert_nothing_sent()

    def test_test_channel_equal_to_main_channel_is_refused(self):
        code, _, _ = self.run_main("31", "--send", env={**self.env, "TG_CHANNEL_ID": CHANNEL})
        self.assertEqual(code, 1)
        self.network.assert_not_called()
        self.env_file.write_text(f"TG_CHANNEL_ID={CHANNEL}\n")
        code, _, err = self.run_main("31", "--send")
        self.assertEqual(code, 1)
        self.assertIn("TG_CHANNEL_ID", err)
        self.network.assert_not_called()
        self.assert_nothing_sent()

    def test_env_file_is_read_as_literals_without_running_shell(self):
        marker = self.dir / "pwned"
        original = f"TG_BOT_TOKEN={TOKEN}\nTG_TEST_CHANNEL_ID=$(touch {marker})\n"
        self.env_file.write_text(original)
        code, _, _ = self.run_main("31", "--send", env={})
        self.assertEqual(code, 1)
        self.assertFalse(marker.exists())
        self.assertEqual(self.env_file.read_text(), original)
        self.network.assert_not_called()
        self.assert_nothing_sent()
        self.env_file.write_text(f"export TG_BOT_TOKEN=\"{TOKEN}\"\nTG_TEST_CHANNEL_ID='{CHANNEL}'\n")
        code, _, _ = self.run_main("31", "--send", env={})
        self.assertEqual(code, 0)
        self.sender.assert_called_once_with(TOKEN, CHANNEL, "<b>31-1</b>")

    def test_public_channel_is_refused(self):
        for extra in ({"username": "public_channel"}, {"active_usernames": ["public_channel"]}):
            with self.subTest(extra=extra):
                code, _, err = self.run_main("31", "--send", network={"return_value": chat(**extra)})
                self.assertEqual(code, 1)
                self.assertIn("getChat", err)
                self.assert_nothing_sent()

    def test_get_chat_must_confirm_the_same_id_and_channel_type(self):
        for extra in ({"id": -100999}, {"type": "supergroup"}, {"type": "private"}):
            with self.subTest(extra=extra):
                code, _, err = self.run_main("31", "--send", network={"return_value": chat(**extra)})
                self.assertEqual(code, 1)
                self.assertIn("getChat", err)
                self.assert_nothing_sent()

    def test_mistyped_or_missing_confirmation_cancels_without_sending(self):
        for typed in ("-100999", "", "y", EOFError):
            with self.subTest(typed=typed):
                code, out, err = self.run_main("30", "--send", typed=typed)
                self.assertEqual(code, 1)
                self.assertIn("NY trial", out)  # the title is shown before the question
                self.assertIn("Отменено", err)
                self.assert_nothing_sent(asked=True)

    def test_channel_title_is_shown_without_control_characters(self):
        code, out, _ = self.run_main("31", "--send", network={"return_value": chat(title="NY\x1b[2Jtrial")})
        self.assertEqual(code, 0)
        self.assertNotIn("\x1b", out)
        self.assertIn("NY", out)

    def test_confirmed_send_goes_only_to_the_test_channel(self):
        code, out, err = self.run_main("30", "--send", env={**self.env, "TG_CHANNEL_ID": "@production"})
        self.assertEqual((code, err), (0, ""))
        self.assertEqual([call.args for call in self.sender.call_args_list],
                         [(TOKEN, CHANNEL, message) for message in DAY_30])
        self.assertIn("message_id=104", out)
        self.assertEqual(self.network.call_count, 1)
        self.assertEqual(json.loads(self.network.call_args.args[0].data), {"chat_id": CHANNEL})

    def test_failure_in_the_middle_stops_without_retry(self):
        failure = [101, publish.PublishError("unconfirmed"), 103, 104]
        code, out, err = self.run_main("30", "--send", sent={"side_effect": failure})
        self.assertEqual(code, 1)
        self.assertEqual(self.sender.call_count, 2)
        self.assertIn("message_id=101", out)
        self.assertIn("№2", err)
        self.assertIn("--start-at", err)

    def test_start_at_sends_only_the_remaining_messages(self):
        code, _, _ = self.run_main("30", "--send", "--start-at", "3")
        self.assertEqual(code, 0)
        self.assertEqual([call.args[2] for call in self.sender.call_args_list], DAY_30[2:])
        code, _, _ = self.run_main("30", "--send", "--start-at", "5")
        self.assertEqual(code, 1)
        self.network.assert_not_called()
        self.assert_nothing_sent()

    def test_token_never_appears_in_output(self):
        error = URLError(f"https://api.telegram.org/bot{TOKEN}/getChat failed")
        code, out, err = self.run_main("31", "--send", network={"side_effect": error})
        self.assertEqual(code, 1)
        self.assertIn("getChat", err)
        self.assertNotIn(TOKEN, out + err)
        self.assert_nothing_sent()
        code, out, err = self.run_main("31", "--send")
        self.assertEqual(code, 0)
        self.assertNotIn(TOKEN, out + err)

    def test_token_is_hidden_even_if_the_request_cannot_be_built(self):
        with patch.object(ny, "Request", side_effect=ValueError(f"bad url: https://api.telegram.org/bot{TOKEN}/getChat")):
            code, out, err = self.run_main("31", "--send")
        self.assertEqual(code, 1)
        self.assertIn("getChat", err)
        self.assertNotIn(TOKEN, out + err)
        self.assert_nothing_sent()

    def make_arguments(self, *args):
        """What a make target would pass to the script; a stub replaces Python, so nothing real runs."""
        stub = shlex.join([sys.executable, "-c", "import json, sys; print(json.dumps(sys.argv[2:]))"])
        # Empty values first: `make test DAY=30` would otherwise hand its own DAY down to this make.
        result = subprocess.run(["make", "-s", "DAY=", "START_AT=", *args, f"PYTHON={stub}"], cwd=NY_DIR.parents[1],
                                capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_make_passes_day_and_start_at_as_single_arguments(self):
        self.assertEqual(self.make_arguments("ny-preview"), [])
        for day in ("30", "30 --send", '30" --send "', "30' --send '", "30; echo --send", "`echo --send`",
                    "$(shell echo --send)"):
            with self.subTest(day=day):
                self.assertEqual(self.make_arguments("ny-preview", f"DAY={day}"), [day])
                self.assertEqual(self.make_arguments("ny-test-send", f"DAY={day}"), [day, "--send"])
                self.assertEqual(self.make_arguments("ny-test-send", "DAY=30", f"START_AT={day}"),
                                 ["30", "--send", "--start-at", day])


if __name__ == "__main__":
    unittest.main()
