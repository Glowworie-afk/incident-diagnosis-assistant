import pytest

from ida.intake import Annotation, reason

NOW = 1800000000000
VALID = dict(
    id=8,
    dashboardUID="ida-overview",
    panelId=4,
    time=NOW - 900000,
    timeEnd=NOW - 500,
    created=NOW,
    tags=["ida-start"],
    text="test",
)


@pytest.mark.parametrize(
    ("override", "expected"),
    [
        ({}, None),
        ({"time": NOW - 3600500}, None),
        ({"time": NOW - 3600501}, "Invalid interval"),
        ({"time": NOW - 500}, "Invalid interval"),
        ({"timeEnd": NOW + 1}, "Invalid interval"),
        ({"time": NOW - 86400001}, "Invalid interval"),
        ({"panelId": 5}, "Unmapped panel"),
        ({"dashboardUID": "other"}, "Unmapped panel"),
        ({"text": "x" * 501}, "Note too long"),
        ({"tags": ["ida-start", "ida-revise"]}, "Ambiguous tags"),
    ],
)
def test_scope(override, expected):
    assert reason(Annotation.model_validate(VALID | override)) == expected


@pytest.mark.parametrize(
    "text,valid",
    [
        ("IDA-1 v1 mount=ro", True),
        ("IDA-0042 v1 mount=ro", True),
        ("IDA-1 v1", False),
        ("IDA-1 v0 bad", False),
        ("IDA-1 v2 a\nb", False),
        ("IDA-0 v1 invalid", False),
    ],
)
def test_revision_format(text, valid):
    item = Annotation.model_validate(VALID | {"text": text, "tags": ["ida-revise"]})
    assert (reason(item) is None) == valid
