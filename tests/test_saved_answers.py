"""The README's numbers, computed again from the saved answers. If one changes, the README must change too."""

import json
from math import comb
from pathlib import Path

import pytest

from evaluate import score
from triage import parse

ALERTS = json.loads(Path("test_set.json").read_text())
SAVED = {path.stem: json.loads(path.read_text()) for path in Path("answers").glob("*.json")}


def right(name, field):
    """The names of the alerts whose field is right."""
    return {a["name"] for a in ALERTS if (parse(SAVED[name][a["name"]]["answer"]) or {}).get(field) == a[field]}


def chance(ours, theirs):
    """Two-sided sign test on the alerts that only one of the two got right."""
    wins, losses = len(ours - theirs), len(theirs - ours)
    n = wins + losses
    return min(1, 2 * sum(comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n)


@pytest.mark.parametrize("name, severity, area, both, missed, false_alarms, invalid", [
    ("warning", 98, 19, 11, 54, 0, 0),
    ("rules", 111, 42, 27, 23, 18, 0),
    ("triage-untuned", 92, 106, 65, 18, 42, 0),
    ("triage", 108, 113, 85, 11, 30, 4),
])
def test_scores(name, severity, area, both, missed, false_alarms, invalid):
    result = score(ALERTS, SAVED[name])
    assert [result[k] for k in ("severity", "area", "both", "missed", "false_alarms", "invalid")] == [
        severity, area, both, missed, false_alarms, invalid]


def test_which_differences_could_be_chance():
    tuned = right("triage", "severity") & right("triage", "area")
    untuned = right("triage-untuned", "severity") & right("triage-untuned", "area")
    rules_and_untuned = right("rules", "severity") & right("triage-untuned", "area")
    assert len(rules_and_untuned) == 80
    assert chance(tuned, untuned) < 0.01
    assert chance(right("triage", "severity"), right("triage-untuned", "severity")) < 0.05
    assert chance(right("triage", "area"), right("triage-untuned", "area")) > 0.05
    assert chance(right("triage", "severity"), right("rules", "severity")) > 0.05
    assert chance(tuned, rules_and_untuned) > 0.05
