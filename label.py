"""Label the test set by hand, without seeing the severity the source gave.

    python3 label.py            label (stop with Ctrl-D, run again to continue)
    python3 label.py --review   decide the alerts where the blind label and the source disagree
"""

import json
import sys
from pathlib import Path

SEVERITY = {"c": "critical", "w": "warning"}
POLICY = """
Assume a production system that customers use.
  critical = somebody must act now, even at 3 a.m.
  warning  = it can wait until working hours
"""


def ask(prompt, choices):
    while True:
        answer = input(prompt).strip().lower()
        if answer in choices:
            return answer


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def save(path, labels):
    path.write_text(json.dumps(labels, indent=1, ensure_ascii=False) + "\n")


def show(alert, position):
    print(f"\n[{position}] {alert['name']}\n    {alert['description']}")


def blind(alerts, path):
    labels = load(path)
    i = 0
    while i < len(alerts):
        name = alerts[i]["name"]
        if name in labels:
            i += 1
            continue
        show(alerts[i], f"{i + 1}/{len(alerts)}")
        try:
            answer = ask("    c = critical, w = warning, u = undo the last one: ", ["c", "w", "u"])
        except (EOFError, KeyboardInterrupt):
            print(f"\nSaved {len(labels)} of {len(alerts)}. Run again to continue.")
            return
        if answer == "u":
            i = max(i - 1, 0)
            labels.pop(alerts[i]["name"], None)
        else:
            labels[name] = {"blind": SEVERITY[answer]}
        save(path, labels)
    print("\nAll labelled. Next: python3 label.py --review")


def review(alerts, path):
    labels = load(path)
    missing = sum(a["name"] not in labels for a in alerts)
    if missing:
        print(f"{missing} alerts still need a blind label. Run label.py first.")
        return
    differ = [a for a in alerts if labels[a["name"]]["blind"] != a["severity"]]
    print(f"The blind labels and the source agree on {len(alerts) - len(differ)} of {len(alerts)}.")
    todo = [a for a in differ if "final" not in labels[a["name"]]]
    for i, alert in enumerate(todo, 1):
        label = labels[alert["name"]]
        show(alert, f"{i}/{len(todo)}")
        print(f"    blind label: {label['blind']}   source: {alert['severity']}")
        try:
            label["final"] = SEVERITY[ask("    final, c or w: ", SEVERITY)]
        except (EOFError, KeyboardInterrupt):
            print("\nSaved. Run again to continue.")
            return
        save(path, labels)
    print("\nReview finished.")


if __name__ == "__main__":
    print(POLICY)
    step = review if "--review" in sys.argv else blind
    step(json.loads(Path("test_set.json").read_text()), Path("labels.json"))
