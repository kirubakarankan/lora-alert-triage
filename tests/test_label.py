import json

import label

ALERTS = [
    {"name": "MySQL down", "description": "It is down", "severity": "critical"},
    {"name": "Nginx slow", "description": "It is slow", "severity": "warning"},
]


def run(monkeypatch, tmp_path, answers, step=label.blind, labels=None):
    """Answer the prompts with a list; the list running out is Ctrl-D."""
    path = tmp_path / "labels.json"
    if labels is not None:
        path.write_text(json.dumps(labels))
    answers = iter(answers)

    def fake_input(prompt):
        try:
            return next(answers)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", fake_input)
    step(ALERTS, path)
    return json.loads(path.read_text()) if path.exists() else {}


def test_answers_are_saved(monkeypatch, tmp_path):
    assert run(monkeypatch, tmp_path, ["c", "w"]) == {
        "MySQL down": {"blind": "critical"}, "Nginx slow": {"blind": "warning"}}


def test_the_source_severity_is_never_shown(monkeypatch, tmp_path, capsys):
    alerts = [{"name": "A", "description": "B", "severity": "SECRET", "area": "HIDDEN"}]
    monkeypatch.setattr(label, "ask", lambda prompt, choices: "w")
    label.blind(alerts, tmp_path / "labels.json")
    out = capsys.readouterr().out
    assert "B" in out and "SECRET" not in out and "HIDDEN" not in out


def test_stopping_keeps_the_answers_and_the_next_run_continues(monkeypatch, tmp_path):
    first = run(monkeypatch, tmp_path, ["c"])
    assert first == {"MySQL down": {"blind": "critical"}}
    assert run(monkeypatch, tmp_path, ["w"], labels=first)["Nginx slow"] == {"blind": "warning"}


def test_an_unclear_answer_is_asked_again(monkeypatch, tmp_path):
    assert run(monkeypatch, tmp_path, ["", "x", "c"]) == {"MySQL down": {"blind": "critical"}}


def test_undo_asks_the_previous_alert_again(monkeypatch, tmp_path):
    assert run(monkeypatch, tmp_path, ["u", "c", "u", "w", "w"]) == {
        "MySQL down": {"blind": "warning"}, "Nginx slow": {"blind": "warning"}}


def test_review_asks_only_about_disagreements_and_keeps_the_blind_label(monkeypatch, tmp_path):
    labels = {"MySQL down": {"blind": "warning"}, "Nginx slow": {"blind": "warning"}}
    assert run(monkeypatch, tmp_path, ["c"], label.review, labels) == {
        "MySQL down": {"blind": "warning", "final": "critical"}, "Nginx slow": {"blind": "warning"}}


def test_review_waits_until_every_alert_has_a_blind_label(monkeypatch, tmp_path, capsys):
    labels = {"MySQL down": {"blind": "warning"}}
    assert run(monkeypatch, tmp_path, ["c"], label.review, labels) == labels
    assert "1 alerts still need" in capsys.readouterr().out
