import pytest

from prepare import fill, flatten, pick_test

AREAS = {"database": ["MySQL"], "network": ["Nginx"]}


def rule(name, severity="warning", description="Something is wrong"):
    return {"name": name, "description": description, "query": "up == 0", "severity": severity}


def source(**services):
    return {"groups": [{"name": "g", "services": [
        {"name": name, "exporters": [{"rules": rules}]} for name, rules in services.items()
    ]}]}


@pytest.mark.parametrize("text, expected", [
    ("Disk {{ $labels.device }} on {{$labels.instance}}", "Disk device-1 on instance-1"),
    ("{{ $value }} errors", "<value> errors"),
    ('at {{ $value | printf "%.0f" }}%', "at <value>%"),
    ('at {{ printf "%.2f" $value }}/s', "at <value>/s"),
    ("{{humanize $value}} left", "<value> left"),
    ("a label called {{ $labels.value }}", "a label called value-1"),
    ("no blanks", "no blanks"),
])
def test_blanks_are_filled(text, expected):
    assert fill(text) == expected


def test_a_blank_the_code_does_not_know_is_an_error():
    with pytest.raises(ValueError, match="externalLabels"):
        fill("on {{ $externalLabels.cluster }}")


def test_an_alert_keeps_its_text_and_labels_but_not_its_query():
    data = source(MySQL=[rule("MySQL down", "critical", "Down on {{ $labels.instance }}")])
    assert flatten(data, AREAS) == [{
        "name": "MySQL down", "description": "Down on instance-1",
        "service": "MySQL", "area": "database", "severity": "critical",
    }]


def test_info_alerts_are_dropped():
    data = source(MySQL=[rule("MySQL restarted", "info"), rule("MySQL slow")])
    assert [a["name"] for a in flatten(data, AREAS)] == ["MySQL slow"]


@pytest.mark.parametrize("name, description", [
    ("MySQL errors Critical", "Many errors"), ("MySQL errors", "Reached the WARNING level"),
])
def test_an_alert_that_gives_away_its_severity_is_dropped(name, description):
    data = source(MySQL=[rule(name, description=description), rule("MySQL slow")])
    assert [a["name"] for a in flatten(data, AREAS)] == ["MySQL slow"]


def test_a_service_without_an_area_is_an_error():
    with pytest.raises(KeyError, match="Kafka"):
        flatten(source(Kafka=[rule("Kafka lag")]), AREAS)


def test_an_exporter_without_rules_is_fine():
    data = {"groups": [{"services": [{"name": "MySQL", "exporters": [{"slug": "x", "rules": None}]}]}]}
    assert flatten(data, AREAS) == []


def alerts():
    return [
        {"name": f"{area} {service} {i}", "service": f"{area}-{service}", "area": area}
        for area in ("database", "network") for service in range(6) for i in range(10)
    ]


def test_every_area_gets_the_same_number_of_test_alerts():
    test = pick_test(alerts(), per_area=15, per_service=8)
    assert [sum(a["area"] == area for a in test) for area in ("database", "network")] == [15, 15]


def test_no_service_fills_its_area_alone():
    test = pick_test(alerts(), per_area=15, per_service=8)
    counts = {a["service"]: 0 for a in test}
    for a in test:
        counts[a["service"]] += 1
    assert max(counts.values()) <= 8


def test_the_pick_does_not_change_between_runs_or_with_input_order():
    assert pick_test(alerts(), 15, 8) == pick_test(alerts()[::-1], 15, 8)


def test_an_area_with_too_few_alerts_is_an_error():
    with pytest.raises(ValueError, match="database"):
        pick_test(alerts()[:10], per_area=15, per_service=8)
