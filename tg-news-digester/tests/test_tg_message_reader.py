import unittest
from pathlib import Path

import tg_message_reader as reader


FIXTURES = Path(__file__).parent / "fixtures"


class ReaderTests(unittest.TestCase):
    def read_fixture(self, name="public_posts.html"):
        canonical, channel, message_id = reader.parse_url("https://t.me/data_career_backstage/297?single")
        return reader.extract((FIXTURES / name).read_text(encoding="utf-8"), canonical, channel, message_id)

    def test_exact_post_inline_links_unicode_formatting_and_preview_exclusion(self):
        post = self.read_fixture()
        text = reader.render(post, "markdown")
        self.assertIn("Первый абзац 🦆 **важно**, *заметка* и `x < 2`.", text)
        self.assertIn("[отчёт](https://example.com/report?a=1&b=2)", text)
        self.assertIn("[документ](https://example.org/док)", text)
        self.assertIn("\n", text)
        self.assertNotIn("wrong neighbor", text)
        self.assertNotIn("also wrong", text)
        self.assertNotIn("preview", text)
        self.assertEqual(post.source_url, "https://t.me/data_career_backstage/297")

    def test_url_rejects_private_invite_and_bad_forms(self):
        for url in ("https://t.me/c/123/297", "https://t.me/+invite", "http://t.me/foo/3", "https://t.me/foo"):
            with self.subTest(url=url), self.assertRaises(reader.ReaderError):
                reader.parse_url(url)

    def test_missing_or_duplicate_post_fails(self):
        canonical, channel, message_id = reader.parse_url("https://t.me/data_career_backstage/299")
        with self.assertRaisesRegex(reader.ReaderError, "unavailable"):
            reader.extract("<html></html>", canonical, channel, message_id)
        duplicate = (FIXTURES / "public_posts.html").read_text(encoding="utf-8") + '<div data-post="data_career_backstage/297"></div>'
        with self.assertRaisesRegex(reader.ReaderError, "ambiguous"):
            reader.extract(duplicate, *reader.parse_url("https://t.me/data_career_backstage/297"))

    def test_unsafe_link_is_not_preserved_as_clickable(self):
        html = '<div data-post="channel_name/1"><div class="tgme_widget_message_text"><a href="javascript:alert(1)">label</a></div></div>'
        post = reader.extract(html, "https://t.me/channel_name/1", "channel_name", 1)
        self.assertEqual(reader.render(post, "html"), "label")

    def test_unclosed_markup_is_reported(self):
        canonical, channel, message_id = reader.parse_url("https://t.me/data_career_backstage/297")
        with self.assertRaisesRegex(reader.ReaderError, "malformed"):
            reader.extract((FIXTURES / "malformed.html").read_text(encoding="utf-8"), canonical, channel, message_id)


if __name__ == "__main__":
    unittest.main()
