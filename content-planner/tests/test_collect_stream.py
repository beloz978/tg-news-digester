import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import collect_stream as c  # noqa: E402

CFG = {
    "skip_hosts": ["t.me", "radio.test"],
    "channel": {
        "page_url": "https://t.me/s/{channel}", "older_url": "https://t.me/s/{channel}?before={before}",
        "post_url": "https://t.me/{post}", "max_pages": 2, "retelling_host": "telegra.ph",
    },
    "radio_t": {
        "episodes_url": "https://radio.test/shows/{count}", "topics_url": "https://radio.test/prep/{count}",
        "chat_log_url": "https://radio.test/log/{number}", "votes_url": "https://radio.test/votes?url={page}",
        "count": 1, "min_score": 4,
    },
}


def post(number, body):
    return (f'<div class="tgme_widget_message_wrap"><div data-post="ch/{number}">'
            f'<div class="tgme_widget_message_text js">{body}</div>'
            f'<time datetime="2027-01-0{number}T10:00:00+00:00" class="time"></time></div></div>')


class CollectStreamTest(unittest.TestCase):
    def collect(self, source, pages, state_dir):
        return c.update("s", source, CFG, Path(state_dir), pages.__getitem__)

    def test_channel_resolves_original_and_reruns_show_only_new_posts(self):
        source = {"kind": "channel", "channel": "ch"}
        retelling = "https://telegra.ph/a"
        pages = {
            "https://t.me/s/ch": post(2, f'<b>Title</b><br/>x <a href="{retelling}">r</a>') + post(3, "no links"),
            "https://t.me/s/ch?before=2": post(1, '<a href="https://old.test/">Old</a>'),
            retelling: f'<a href="https://t.me/ch">ch</a><a href="https://o.test/?a=1&amp;b=2">o</a><a href="{retelling}">',
        }
        with tempfile.TemporaryDirectory() as tmp:
            items = self.collect(source, pages, tmp)
            self.assertEqual([i["key"] for i in items], ["ch/2", "ch/1"])
            self.assertEqual(items[0]["links"], ["https://o.test/?a=1&b=2", retelling])
            self.assertEqual((items[0]["title"], items[0]["date"]), ("Title", "2027-01-02"))
            self.assertEqual(self.collect(source, pages, tmp), [])

    def test_failed_fetch_saves_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(KeyError):
                self.collect({"kind": "channel", "channel": "ch"}, {}, tmp)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            with self.assertRaisesRegex(ValueError, "no posts found"):
                self.collect({"kind": "channel", "channel": "ch"}, {"https://t.me/s/ch": ""}, tmp)

    def test_radio_t_merges_show_chat_and_voted_topics(self):
        topic = {"pid": "", "text": '<a href="https://top.test/">T</a>'}
        pages = {
            "https://radio.test/shows/1": json.dumps([{
                "date": "2027-01-02T00:00:00Z", "show_num": 7, "url": "https://radio.test/p/7",
                "body": '<ul><li><a href="https://a.test/">A</a> - 00:01</li></ul>'}]),
            "https://radio.test/log/7":
                '<tr class="bot"><td class="warning">b <a href="https://bot.test/">b</a></td></tr>'
                '<tr class=""><td class="warning">see <a href="https://chat.test/">c</a></td></tr>',
            "https://radio.test/prep/1": json.dumps([{"date": "2027-01-01T00:00:00Z", "url": "https://radio.test/prep-7"}]),
            "https://radio.test/votes?url=https%3A%2F%2Fradio.test%2Fprep-7": json.dumps({"comments": [
                {"id": "hi", "score": 5, **topic}, {"id": "low", "score": 1, **topic}]}),
        }
        with tempfile.TemporaryDirectory() as tmp:
            items = self.collect({"kind": "radio_t"}, pages, tmp)
        self.assertEqual([i["key"] for i in items], ["show:https://a.test/", "chat:https://chat.test/", "topic:hi"])


if __name__ == "__main__":
    unittest.main()
