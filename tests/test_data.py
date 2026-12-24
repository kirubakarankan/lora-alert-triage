import json
from pathlib import Path

from prepare import PER_AREA, PER_SERVICE, pick_test

ALERTS = json.loads(Path("alerts.json").read_text())
TEST = json.loads(Path("test_set.json").read_text())


def test_names_are_unique_because_the_labels_are_stored_by_name():
    assert len({a["name"] for a in ALERTS}) == len(ALERTS)


def test_the_test_set_is_the_one_the_code_picks():
    assert TEST == pick_test(ALERTS, PER_AREA, PER_SERVICE)
