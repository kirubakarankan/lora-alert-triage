import json

import pytest

from evaluate import score

ALERTS = [
    {"name": "A", "severity": "critical", "area": "database"},
    {"name": "B", "severity": "critical", "area": "network"},
    {"name": "C", "severity": "warning", "area": "network"},
    {"name": "D", "severity": "warning", "area": "storage"},
]


def answers(*rows):
    return {name: {"answer": json.dumps({"severity": s, "area": a}), "seconds": t}
            for name, (s, a, t) in zip("ABCD", rows, strict=True)}


PERFECT = answers(("critical", "database", 1), ("critical", "network", 2),
                  ("warning", "network", 3), ("warning", "storage", 10))


def test_perfect_answers():
    result = score(ALERTS, PERFECT)
    assert (result["severity"], result["area"], result["both"]) == (4, 4, 4)
    assert (result["missed"], result["false_alarms"], result["invalid"]) == (0, 0, 0)
    assert result["seconds"] == 2.5


def test_a_missed_critical_and_a_false_alarm_are_counted_apart():
    result = score(ALERTS, answers(("warning", "database", 1), ("critical", "network", 1),
                                   ("critical", "network", 1), ("critical", "database", 1)))
    assert (result["missed"], result["false_alarms"]) == (1, 2)
    assert (result["severity"], result["area"], result["both"]) == (1, 3, 1)


def test_an_invalid_answer_is_wrong_and_an_invalid_critical_is_missed():
    result = score(ALERTS, PERFECT | {"A": {"answer": "It is critical", "seconds": 1},
                                      "C": {"answer": "", "seconds": 1}})
    assert (result["invalid"], result["severity"], result["area"]) == (2, 2, 2)
    assert (result["missed"], result["false_alarms"]) == (1, 0)


def test_a_missing_answer_is_an_error_not_a_smaller_test():
    with pytest.raises(KeyError):
        score(ALERTS, {k: v for k, v in PERFECT.items() if k != "D"})


def test_results_are_split_by_area():
    result = score(ALERTS, answers(("warning", "database", 1), ("critical", "network", 1),
                                   ("critical", "network", 1), ("warning", "storage", 1)))
    assert result["by_area"]["network"] == {"alerts": 2, "severity": 1, "area": 2}
