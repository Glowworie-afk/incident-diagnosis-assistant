import pytest
from pydantic import ValidationError

from ida.report import Report


def test_no_evidence_allows_no_conclusion():
    Report(facts=[], hypotheses=[]).check_references(set())


def test_valid_fact():
    Report.model_validate(
        {"facts": [{"text": "HTTP 500", "refs": ["E01"]}], "hypotheses": []}
    ).check_references({"E01"})


@pytest.mark.parametrize("refs", [[], [" "], ["E01", ""]])
def test_missing_reference_rejected(refs):
    with pytest.raises(ValidationError):
        Report.model_validate(
            {"facts": [{"text": "HTTP 500", "refs": refs}], "hypotheses": []}
        )


@pytest.mark.parametrize("field", ["refs", "support", "against"])
def test_out_of_scope_reference_rejected(field):
    fact = {"text": "HTTP 500", "refs": ["E01"]}
    cause = {
        "cause": "只读挂载",
        "support": ["E01"],
        "against": [],
        "missing": ["挂载配置"],
        "check": "核对挂载",
    }
    target = fact if field == "refs" else cause
    target[field] = ["E99"]
    report = Report.model_validate({"facts": [fact], "hypotheses": [cause]})
    with pytest.raises(ValueError, match="outside"):
        report.check_references({"E01"})


def test_four_hypotheses_rejected():
    cause = {
        "cause": "只读挂载",
        "support": ["E01"],
        "against": [],
        "missing": [],
        "check": "核对配置",
    }
    with pytest.raises(ValidationError) as exc:
        Report.model_validate({"facts": [], "hypotheses": [cause] * 4})
    assert exc.value.errors()[0]["type"] == "too_long"
