import json

import pytest

import triage

ALERT = {"name": "MySQL down", "description": "It is down", "service": "HIDDEN-SERVICE",
         "area": "HIDDEN-AREA", "severity": "HIDDEN-SEVERITY"}


def test_the_model_sees_the_text_and_never_the_labels():
    sent = json.dumps(triage.messages(ALERT))
    assert "MySQL down" in sent and "It is down" in sent and "HIDDEN" not in sent


def test_the_prompt_names_every_area_and_severity():
    system = triage.messages(ALERT)[0]["content"]
    assert all(word in system for word in [*triage.AREAS, "critical", "warning"])


def test_a_valid_answer_is_parsed():
    assert triage.parse(' {"severity": "critical", "area": "database"}\n') == {
        "severity": "critical", "area": "database"}


@pytest.mark.parametrize("text", [
    "",
    "critical",
    'Sure! {"severity": "critical", "area": "database"}',
    '```json\n{"severity": "critical", "area": "database"}\n```',
    '{"severity": "critical"}',
    '{"severity": "high", "area": "database"}',
    '{"severity": "critical", "area": "databases"}',
    '{"severity": "critical", "area": "database", "note": "x"}',
    '{"severity": ["critical"], "area": "database"}',
    '["critical", "database"]',
    "null",
])
def test_anything_else_is_invalid(text):
    assert triage.parse(text) is None
