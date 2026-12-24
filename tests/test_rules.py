import pytest

from rules import predict


def triage(name, description=""):
    answer = predict({"name": name, "description": description})
    return answer["severity"], answer["area"]


@pytest.mark.parametrize("name, expected", [
    ("MySQL down", ("critical", "database")),
    ("Redis flapping", ("critical", "database")),
    ("Cassandra heap usage above 80%", ("warning", "database")),
    ("Host disk is filling up", ("warning", "infrastructure")),
    ("Kubernetes API is down", ("critical", "platform")),
])
def test_clear_alerts(name, expected):
    assert triage(name) == expected


def test_a_percentage_beats_a_bad_word():
    assert triage("Redis memory", "Usage is above 90%, writes fail when it is full")[0] == "warning"


def test_words_match_whole_so_slowdown_is_not_down():
    assert triage("Redis slowdown")[0] == "warning"


def test_an_unknown_alert_still_gets_a_valid_answer():
    assert triage("Something odd") == ("warning", "infrastructure")
