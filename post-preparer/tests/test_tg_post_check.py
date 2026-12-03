import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import tg_post_check as t  # noqa: E402

CFG = {"max_chars": 10, "comment_max_chars": 5, "section_separator": "---", "comment_heading": "## C"}


def test_split_and_limits():
    text = "title\n---\nhello 👋\n---\n## C\nabcdef\n---\n## checklist\n- x\n"
    assert t.split_draft(text, CFG) == ("hello 👋", "abcdef")
    assert t.check(text, CFG) == [("post", 8, 10, True), ("comment", 6, 5, False)]


def test_no_comment():
    assert t.check("---\nabc\n---\n", CFG) == [("post", 3, 10, True)]


def test_real_config_loads():
    assert t.load_cfg()["max_chars"] == 4096
