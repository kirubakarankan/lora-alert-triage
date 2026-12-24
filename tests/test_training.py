import json
from pathlib import Path

import pytest

import triage
from training import example, overlap, pick_validation, without_copies


def alert(name, description="", service="MySQL", area="database", severity="critical"):
    return {"name": name, "description": description, "service": service, "area": area, "severity": severity}


def test_the_same_alert_for_another_product_is_a_full_overlap():
    assert overlap(alert("MySQL flapping", "MySQL changed state"),
                   alert("Apache flapping", "Apache changed state", service="Apache")) == 1


def test_the_same_name_is_a_copy_even_when_the_description_differs():
    assert overlap(alert("MySQL down", "The primary stopped answering queries"),
                   alert("Apache down", "Nobody can open the site", service="Apache")) == 1


def test_different_alerts_do_not_overlap():
    assert overlap(alert("MySQL flapping"), alert("Apache workers busy", service="Apache")) == 0


def test_an_alert_that_is_only_its_product_name_does_not_crash():
    assert overlap(alert("MySQL"), alert("Apache", service="Apache")) == 0


def test_near_copies_are_removed_and_the_rest_stays():
    rows = [alert("MySQL flapping"), alert("MySQL slow queries")]
    assert without_copies(rows, [alert("Apache flapping", service="Apache")]) == rows[1:]


def pool():
    sizes = {"database": (10, 10, 30, 2), "network": (10, 10, 30, 2), "storage": (10, 8)}
    return [alert(f"{area} {i} {n}", service=f"{area}-{i}", area=area)
            for area, services in sizes.items() for i, size in enumerate(services) for n in range(size)]


def test_validation_is_one_whole_middle_sized_service_per_area():
    chosen = pick_validation(pool())
    assert len(chosen) == 2 and {name.split("-")[0] for name in chosen} == {"database", "network"}
    assert all(name.endswith(("-0", "-1")) for name in chosen)


def test_the_pick_does_not_depend_on_the_input_order():
    assert pick_validation(pool()) == pick_validation(pool()[::-1])


def test_an_example_asks_what_we_ask_later_and_holds_an_answer_we_accept():
    row = example(alert("MySQL down", "It is down"))
    assert row["prompt"] == triage.messages(alert("MySQL down", "It is down"))
    assert row["completion"][0]["role"] == "assistant"
    assert triage.parse(row["completion"][0]["content"]) == {"severity": "critical", "area": "database"}


def questions(path):
    return [json.loads(line)["prompt"][1]["content"] for line in Path(path).read_text().splitlines()]


@pytest.mark.parametrize("path", ["train.jsonl", "validation.jsonl"])
def test_no_test_service_is_in_the_real_files(path):
    test_services = {a["service"] for a in json.loads(Path("test_set.json").read_text())}
    service = {f"{a['name']}\n{a['description']}": a["service"] for a in json.loads(Path("alerts.json").read_text())}
    assert questions(path)
    assert not {service[q] for q in questions(path)} & test_services


def test_training_and_validation_do_not_share_a_service():
    service = {f"{a['name']}\n{a['description']}": a["service"] for a in json.loads(Path("alerts.json").read_text())}
    assert not {service[q] for q in questions("train.jsonl")} & {service[q] for q in questions("validation.jsonl")}
