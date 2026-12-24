"""Download the public alert rules and split off a test set, whole services at a time.

Writes alerts.json (every usable alert) and test_set.json (the alerts to label).
"""

import json
import random
import re
import urllib.request
from pathlib import Path

import yaml

COMMIT = "303898342160b5e203897bdeebb50e33ae682da0"
URL = f"https://raw.githubusercontent.com/samber/awesome-prometheus-alerts/{COMMIT}/_data/rules.yml"
PER_AREA, PER_SERVICE = 19, 8  # 8 areas, so 152 test alerts


def fill(text):
    """Fill the template blanks: a made-up name for a label, <value> for a number.

    Made-up numbers could contradict the text ("above 80%, now 12%"), so there are none.
    """
    def value(blank):
        label = re.search(r"\$labels\.(\w+)", blank[0])
        if label:
            return f"{label[1]}-1"
        if "$value" in blank[0]:
            return "<value>"
        raise ValueError(f"unknown blank: {blank[0]}")

    return re.sub(r"\{\{.*?\}\}", value, text)


def usable(rule):
    """Drop info alerts (only 37, too few to measure) and alerts whose text states a severity."""
    text = f"{rule['name']} {rule['description']}"
    return rule["severity"] != "info" and not re.search(r"\b(critical|warning)\b", text, re.IGNORECASE)


def flatten(source, areas):
    area_of = {service: area for area, services in areas.items() for service in services}
    return [
        {
            "name": rule["name"],
            "description": fill(rule["description"]),
            "service": service["name"],
            "area": area_of[service["name"]],
            "severity": rule["severity"],
        }
        for group in source["groups"]
        for service in group["services"]
        for exporter in service["exporters"]
        for rule in exporter.get("rules") or []
        if usable(rule)
    ]


def pick_test(alerts, per_area, per_service):
    """Pick random services until each area has enough alerts, then mix the order."""
    rng = random.Random(6)
    alerts = sorted(alerts, key=lambda a: a["name"])
    test = []
    for area in sorted({a["area"] for a in alerts}):
        services = sorted({a["service"] for a in alerts if a["area"] == area})
        rng.shuffle(services)
        picked = []
        for service in services:
            if len(picked) == per_area:
                break
            rows = [a for a in alerts if a["service"] == service]
            size = min(len(rows), per_service, per_area - len(picked))
            picked += rng.sample(rows, size)
        if len(picked) < per_area:
            raise ValueError(f"only {len(picked)} test alerts for {area}")
        test += picked
    rng.shuffle(test)
    return test


def main():
    with urllib.request.urlopen(URL, timeout=60) as response:
        source = yaml.safe_load(response.read())
    alerts = flatten(source, json.loads(Path("areas.json").read_text()))
    test = pick_test(alerts, PER_AREA, PER_SERVICE)
    for path, rows in (("alerts.json", alerts), ("test_set.json", test)):
        Path(path).write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(alerts)} alerts, {len(test)} of them in the test set "
          f"from {len({a['service'] for a in test})} services")


if __name__ == "__main__":
    main()
