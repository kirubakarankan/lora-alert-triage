"""Write train.jsonl and validation.jsonl from the alerts the test set does not use.

No service is shared between training, validation and test, and near-copies are removed too:
"MySQL flapping" and "Apache flapping" are the same alert for another product.
"""

import json
import random
import re
from collections import Counter
from pathlib import Path

from triage import messages

COPY = 0.6  # share of common words; "Mimir request errors" and "Loki request errors" score 0.64


def words(alert, text):
    """The words of a text, without the product name."""
    return set(re.findall(r"\w+", text.lower())) - set(re.findall(r"\w+", alert["service"].lower()))


def overlap(a, b):
    """Common words divided by all words. The same name for two products is a full overlap."""
    if words(a, a["name"]) == words(b, b["name"]) != set():
        return 1
    x, y = (words(alert, f"{alert['name']} {alert['description']}") for alert in (a, b))
    return len(x & y) / len(x | y) if x | y else 0


def without_copies(alerts, others):
    return [a for a in alerts if all(overlap(a, other) < COPY for other in others)]


def pick_validation(alerts):
    """One whole service per area. Areas with under 40 alerts keep everything for training."""
    rng = random.Random(6)
    areas = Counter(a["area"] for a in alerts)
    services = Counter((a["area"], a["service"]) for a in alerts)
    return {
        rng.choice(sorted(s for (of, s), size in services.items() if of == area and 8 <= size <= 25))
        for area in sorted(areas) if areas[area] >= 40
    }


def example(alert):
    answer = json.dumps({"severity": alert["severity"], "area": alert["area"]})
    return {"prompt": messages(alert), "completion": [{"role": "assistant", "content": answer}]}


def main():
    test = json.loads(Path("test_set.json").read_text())
    used = {a["service"] for a in test}
    unused = [a for a in json.loads(Path("alerts.json").read_text()) if a["service"] not in used]
    pool = without_copies(unused, test)
    chosen = pick_validation(pool)
    validation = [a for a in pool if a["service"] in chosen]
    train = without_copies([a for a in pool if a["service"] not in chosen], validation)
    print(f"{len(unused)} alerts, {len(unused) - len(pool)} near-copies of test alerts removed, "
          f"{len(pool) - len(validation) - len(train)} near-copies of validation alerts removed")
    for name, alerts in (("train", train), ("validation", validation)):
        Path(f"{name}.jsonl").write_text("".join(json.dumps(example(a), ensure_ascii=False) + "\n" for a in alerts))
        counts = Counter(a["severity"] for a in alerts) + Counter(a["area"] for a in alerts)
        print(f"{name}: {len(alerts)} {dict(counts)}")
    print("validation services:", ", ".join(sorted(chosen)))


if __name__ == "__main__":
    main()
