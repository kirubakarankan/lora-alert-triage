"""Score triage answers on the test set.

    python evaluate.py warning|rules            run a baseline
    python evaluate.py qwen3:1.7b          run a model in Ollama
    python evaluate.py                          score every saved answer file again

Raw answers are kept in answers/, so the scores can be checked without a model.
"""

import json
import sys
import time
from pathlib import Path
from statistics import median

import rules
from triage import ask, parse

ANSWERS = Path("answers")


def score(alerts, answers):
    result = dict.fromkeys(("severity", "area", "both", "missed", "false_alarms", "invalid"), 0)
    by_area = {}
    for alert in alerts:
        got = parse(answers[alert["name"]]["answer"])
        severity = got is not None and got["severity"] == alert["severity"]
        area = got is not None and got["area"] == alert["area"]
        critical = got is not None and got["severity"] == "critical"
        result["severity"] += severity
        result["area"] += area
        result["both"] += severity and area
        result["missed"] += alert["severity"] == "critical" and not critical
        result["false_alarms"] += alert["severity"] == "warning" and critical
        result["invalid"] += got is None
        row = by_area.setdefault(alert["area"], {"alerts": 0, "severity": 0, "area": 0})
        row["alerts"] += 1
        row["severity"] += severity
        row["area"] += area
    seconds = median(answers[a["name"]]["seconds"] for a in alerts)
    return result | {"seconds": seconds, "by_area": by_area}


def run(alerts, answer):
    answers = {}
    for alert in alerts:
        start = time.perf_counter()
        text = answer(alert)
        answers[alert["name"]] = {"answer": text, "seconds": round(time.perf_counter() - start, 3)}
    return answers


def report(name, alerts, answers):
    r, n = score(alerts, answers), len(alerts)
    print(f"{name:20} severity {r['severity']}/{n}  area {r['area']}/{n}  both {r['both']}/{n}  "
          f"missed criticals {r['missed']}  false alarms {r['false_alarms']}  invalid {r['invalid']}  "
          f"{r['seconds']:.2f} s")


def answerer(name):
    if name == "warning":
        # The area is the most common one in the training alerts.
        return lambda alert: json.dumps({"severity": "warning", "area": "database"})
    if name == "rules":
        return lambda alert: json.dumps(rules.predict(alert))
    return lambda alert: ask(alert, name)


def main():
    alerts = json.loads(Path("test_set.json").read_text())
    if len(sys.argv) > 1:
        answer = answerer(sys.argv[1])
        answer(alerts[0])  # load the model first, so loading is not timed
        path = ANSWERS / f"{sys.argv[1].replace(':', '-')}.json"
        ANSWERS.mkdir(exist_ok=True)
        path.write_text(json.dumps(run(alerts, answer), indent=1, ensure_ascii=False) + "\n")
    for path in sorted(ANSWERS.glob("*.json")):
        report(path.stem, alerts, json.loads(path.read_text()))


if __name__ == "__main__":
    main()
