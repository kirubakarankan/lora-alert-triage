import sqlite3

import pytest

import on_call
from on_call import decide, handle, tier_of

CRITICAL = {"severity": "critical", "area": "platform"}
WARNING = {"severity": "warning", "area": "platform"}
ALERT = {"name": "KubePodCrashLooping", "description": "A pod restarts again and again."}


@pytest.mark.parametrize("answer, tier, expected", [
    (CRITICAL, 1, "page"),
    (CRITICAL, 2, "page"),
    (CRITICAL, 3, "ticket"),
    (WARNING, 1, "ticket"),
    (None, 1, "page"),       # the model's answer was not valid: a human looks
    (None, 3, "page"),
    (CRITICAL, None, "page"),  # a service we do not know: treat it as important
    (WARNING, None, "ticket"),
])
def test_code_decides_who_is_woken_up(answer, tier, expected):
    assert decide(answer, tier) == expected


def test_a_page_starts_the_agent_with_the_alert_and_the_service():
    asked = []
    action, answer, reply = handle(
        ALERT, 1, lambda alert: '{"severity": "critical", "area": "platform"}', lambda q: asked.append(q) or "steps")
    assert (action, answer, reply) == ("page", CRITICAL, "steps")
    assert len(asked) == 1 and "KubePodCrashLooping" in asked[0]


def test_a_ticket_does_not_start_the_agent():
    def agent(question):
        raise AssertionError("the agent must not run for a ticket")

    assert handle(ALERT, 1, lambda alert: '{"severity": "warning", "area": "platform"}', agent)[0] == "ticket"


def test_an_invalid_answer_still_pages():
    action, answer, _ = handle(ALERT, 3, lambda alert: '{"severity": "warning", "area": "message-queues"}', str)
    assert (action, answer) == ("page", None)


def test_tier_comes_from_the_ops_database(tmp_path, monkeypatch):
    path = tmp_path / "ops.db"
    with sqlite3.connect(path) as conn:
        conn.executescript("CREATE TABLE services (name TEXT, tier INTEGER); INSERT INTO services VALUES ('auth', 1)")
    monkeypatch.setattr(on_call, "OPS_DB", path)
    assert tier_of("auth") == 1
    assert tier_of("no-such-service") is None


def test_a_missing_database_is_an_error_not_an_unknown_service(tmp_path, monkeypatch):
    monkeypatch.setattr(on_call, "OPS_DB", tmp_path / "missing.db")
    with pytest.raises(sqlite3.OperationalError):
        tier_of("auth")
    assert not (tmp_path / "missing.db").exists()
