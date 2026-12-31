"""Validate model output before publishing a report."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
References = Annotated[list[Text], Field(min_length=1)]


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Text
    refs: References


class Hypothesis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cause: Text
    support: References
    against: list[Text]
    missing: list[Text]
    check: Text


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid")
    facts: list[Fact]
    hypotheses: Annotated[list[Hypothesis], Field(max_length=3)]
    change: Text | None = None

    def check_references(self, allowed: set[str]) -> None:
        """Use only IDs visible in this investigation and revision."""
        cited = {ref for fact in self.facts for ref in fact.refs}
        for hypothesis in self.hypotheses:
            cited.update(hypothesis.support)
            cited.update(hypothesis.against)
        if not cited <= allowed:
            raise ValueError("Evidence reference outside the current revision")
