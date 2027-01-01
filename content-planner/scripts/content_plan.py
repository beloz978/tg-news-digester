#!/usr/bin/env python3
"""Validate the idea registries registry/<type or stream>.yaml and print the content plan.

Usage:
  content_plan.py   # exit 1 if a registry is invalid; plan warnings do not fail
"""
import datetime as dt
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "config.yaml"
REGISTRY = ROOT / "registry"
CONFIG_KEYS = {"types", "statuses", "published_status", "horizon_weeks", "min_per_week", "streams"}
REQUIRED = {"id", "title", "status"}
OPTIONAL = {"planned_for", "sources", "draft", "notes"}


def load_cfg(path=CONFIG):
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    if "planner" not in cfg:
        raise ValueError(f"section 'planner' missing in {path}")
    missing = sorted(CONFIG_KEYS - set(cfg["planner"]))
    if missing:
        raise ValueError(f"keys {missing} missing in {path}#planner")
    return cfg["planner"]


def load_ideas(cfg, registry=REGISTRY):
    """Return every idea with its 'type' (and 'stream') added; raise ValueError listing all problems."""
    ideas, errors, seen = [], [], set()
    labels = {kind: {"type": kind} for kind in cfg["types"]}
    for stream, rules in cfg["streams"].items():
        if rules["type"] not in cfg["types"]:
            errors.append(f"stream '{stream}': type '{rules['type']}' is not in config types")
        labels[stream] = {"type": rules["type"], "stream": stream}
    for stray in sorted({p.stem for p in registry.glob("*.yaml")} - set(labels)):
        errors.append(f"{stray}.yaml: '{stray}' is not in config types or streams")
    for name, label in labels.items():
        path = registry / f"{name}.yaml"
        if not path.is_file():
            errors.append(f"{path.name}: registry for '{name}' is missing")
            continue
        entries = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        if not isinstance(entries, list):
            errors.append(f"{path.name}: expected a list of ideas")
            continue
        for number, idea in enumerate(entries, 1):
            where = f"{path.name}#{number}"
            if not isinstance(idea, dict):
                errors.append(f"{where}: expected a mapping")
                continue
            problems = []
            if REQUIRED - set(idea):
                problems.append(f"missing {sorted(REQUIRED - set(idea))}")
            if set(idea) - REQUIRED - OPTIONAL:
                problems.append(f"unknown {sorted(set(idea) - REQUIRED - OPTIONAL)}")
            if "status" in idea and idea["status"] not in cfg["statuses"]:
                problems.append(f"status '{idea['status']}' is not one of {cfg['statuses']}")
            if "id" in idea and idea["id"] in seen:
                problems.append(f"duplicate id '{idea['id']}'")
            # exact type: a datetime would not compare with the calendar's dates
            if "planned_for" in idea and type(idea["planned_for"]) is not dt.date:
                problems.append("planned_for must be a date YYYY-MM-DD")
            if not isinstance(idea.get("sources", []), list):
                problems.append("sources must be a list")
            seen.add(idea.get("id"))
            errors += [f"{where}: {problem}" for problem in problems]
            if not problems:
                ideas.append({**idea, **label})
    if errors:
        raise ValueError("\n".join(errors))
    return ideas


def build_plan(ideas, cfg, today):
    """Return (lines, warnings): weeks from the Monday of today's week, later items, undated ideas."""
    start = today - dt.timedelta(days=today.weekday())
    end = start + dt.timedelta(weeks=cfg["horizon_weeks"])
    done = cfg["published_status"]
    dated = sorted((i for i in ideas if "planned_for" in i), key=lambda i: (i["planned_for"], i["id"]))

    def row(idea, with_date=True):
        day = f"{idea['planned_for']:%Y-%m-%d %a} · " if with_date else ""
        kind = f"{idea['type']}/{idea['stream']}" if "stream" in idea else idea["type"]
        return f"- {day}{kind} · {idea['status']} · {idea['id']} — {idea['title']}"

    warnings = [
        f"просрочено: {i['planned_for']} {i['id']} ({i['status']})"
        for i in dated
        if i["planned_for"] < today and i["status"] != done
    ]
    lines = [f"# Контент-план {start} … {end - dt.timedelta(days=1)} (сегодня {today})"]
    for week in range(cfg["horizon_weeks"]):
        first = start + dt.timedelta(weeks=week)
        last = first + dt.timedelta(days=6)
        items = [i for i in dated if first <= i["planned_for"] <= last]
        lines += ["", f"## {first} … {last}"] + ([row(i) for i in items] or ["- (пусто)"])
        if len(items) < cfg["min_per_week"]:
            warnings.append(f"{first} … {last}: запланировано {len(items)}, минимум {cfg['min_per_week']}")
    for title, items, with_date in (
        ("Позже", [i for i in dated if i["planned_for"] >= end], True),
        ("Без даты", [i for i in ideas if "planned_for" not in i and i["status"] != done], False),
    ):
        if items:
            lines += ["", f"## {title}"] + [row(i, with_date) for i in items]
    return lines, warnings


def main():
    try:
        cfg = load_cfg()
        ideas = load_ideas(cfg)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    lines, warnings = build_plan(ideas, cfg, dt.date.today())
    if warnings:
        lines += ["", "## Предупреждения"] + [f"- {warning}" for warning in warnings]
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
