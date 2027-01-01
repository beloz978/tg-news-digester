import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import content_plan as p  # noqa: E402

CFG = {
    "types": {"digest": "d", "poll": "p"},
    "statuses": ["idea", "ready", "published"],
    "published_status": "published",
    "horizon_weeks": 2,
    "min_per_week": 1,
    "streams": {},
}
TODAY = dt.date(2027, 1, 6)  # Wednesday: the plan starts on Monday 2027-01-04


class ContentPlanTest(unittest.TestCase):
    def registry(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, text in files.items():
            (Path(tmp.name) / name).write_text(text, encoding="utf-8")
        return Path(tmp.name)

    def test_repo_registries_are_valid(self):
        self.assertTrue(p.load_ideas(p.load_cfg()))

    def test_ideas_get_their_registry_type(self):
        registry = self.registry({
            "digest.yaml": "- {id: a, title: A, status: idea, planned_for: 2027-01-05}\n",
            "poll.yaml": "",
        })
        self.assertEqual(
            p.load_ideas(CFG, registry),
            [{"id": "a", "title": "A", "status": "idea", "planned_for": dt.date(2027, 1, 5), "type": "digest"}],
        )

    def test_stream_has_its_own_registry_and_label(self):
        cfg = {**CFG, "types": {"digest": "d"}, "streams": {"news": {"type": "digest"}}}
        registry = self.registry({
            "digest.yaml": "",
            "news.yaml": "- {id: a, title: A, status: idea}\n",
        })
        ideas = p.load_ideas(cfg, registry)
        self.assertEqual((ideas[0]["type"], ideas[0]["stream"]), ("digest", "news"))
        self.assertIn("- digest/news · idea · a — A", p.build_plan(ideas, cfg, TODAY)[0])
        with self.assertRaisesRegex(ValueError, "stream 'news': type 'nope'"):
            p.load_ideas({**cfg, "streams": {"news": {"type": "nope"}}}, registry)

    def test_every_problem_is_reported(self):
        registry = self.registry({
            "digest.yaml": "- {id: a, title: A, status: idea}\n"
                           "- {id: a, title: B, status: nope, extra: 1, planned_for: soon, sources: url}\n"
                           "- {title: C}\n"
                           "- just text\n",
            "stray.yaml": "[]\n",
        })  # poll.yaml is missing
        with self.assertRaises(ValueError) as caught:
            p.load_ideas(CFG, registry)
        message = str(caught.exception)
        for expected in (
            "stray.yaml: 'stray' is not in config types or streams",
            "poll.yaml: registry for 'poll' is missing",
            "digest.yaml#2: duplicate id 'a'",
            "digest.yaml#2: status 'nope' is not one of",
            "digest.yaml#2: unknown ['extra']",
            "digest.yaml#2: planned_for must be a date",
            "digest.yaml#2: sources must be a list",
            "digest.yaml#3: missing ['id', 'status']",
            "digest.yaml#4: expected a mapping",
        ):
            self.assertIn(expected, message)

    def test_plan_weeks_backlog_and_warnings(self):
        ideas = [
            {"id": "late", "title": "L", "status": "ready", "type": "digest", "planned_for": dt.date(2027, 1, 5)},
            {"id": "sent", "title": "S", "status": "published", "type": "digest", "planned_for": dt.date(2027, 1, 4)},
            {"id": "far", "title": "F", "status": "idea", "type": "poll", "planned_for": dt.date(2027, 2, 1)},
            {"id": "loose", "title": "U", "status": "idea", "type": "poll"},
            {"id": "archive", "title": "P", "status": "published", "type": "poll"},
        ]
        lines, warnings = p.build_plan(ideas, CFG, TODAY)
        text = "\n".join(lines)
        self.assertIn(
            "## 2027-01-04 … 2027-01-10\n"
            "- 2027-01-04 Mon · digest · published · sent — S\n"
            "- 2027-01-05 Tue · digest · ready · late — L\n",
            text,
        )
        self.assertIn("## 2027-01-11 … 2027-01-17\n- (пусто)\n", text)
        self.assertIn("## Позже\n- 2027-02-01 Mon · poll · idea · far — F\n", text)
        self.assertTrue(text.endswith("## Без даты\n- poll · idea · loose — U"))
        self.assertNotIn("archive", text)
        self.assertEqual(
            warnings,
            ["просрочено: 2027-01-05 late (ready)", "2027-01-11 … 2027-01-17: запланировано 0, минимум 1"],
        )

    def test_config_reports_missing_keys(self):
        path = self.registry({"config.yaml": "planner: {types: {}}\n"}) / "config.yaml"
        with self.assertRaisesRegex(ValueError, "statuses.*config.yaml#planner"):
            p.load_cfg(path)


if __name__ == "__main__":
    unittest.main()
