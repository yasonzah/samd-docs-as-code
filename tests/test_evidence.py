"""The checks of evidence chains, and of findings that a language model proposed."""
import copy
from types import SimpleNamespace

import pytest

import evidence
import samd
import trace_results as trace

DATA = samd.load()
SOURCES = {"SRS-900": "The software shall stop after 9 seconds.", "MDR-I-17.4": "Public legal text"}
PROPOSAL = {"title": "No test for the stop", "statement": "No test shows the stop of SRS-900 after 9 seconds.",
            "suggestion": "Add a test case.",
            "quotes": [{"source": "SRS-900", "quote": "shall stop after 9 seconds"}]}


def finding(**changes):
    return {"id": "GAP-900", **copy.deepcopy(PROPOSAL), "proposed_by": "A model",
            "proposed_on": "2026-12-27", "decision": "open", **changes}


def results(**changed):
    return [trace.Result(f"test_{t['id']}", (t["id"],), changed.get(t["id"].replace("-", "_"), "passed"))
            for t in DATA["test-cases"]]


def test_each_risk_control_has_a_chain():
    found = evidence.chains(DATA, results())
    assert len(found) == sum(len(r["controls"]) for r in DATA["risks"])
    assert evidence.chain_errors(found) == []


def test_chain_with_a_failed_test_names_the_risk():
    found = evidence.chains(DATA, results(TC_008="failed"))
    assert evidence.chain_errors(found) == ["[evidence] SRS-008 -> RISK-001 -> TC-008: Failed"]


def test_findings_of_the_repository_are_valid():
    findings = samd.read_yaml(evidence.FINDINGS)
    assert evidence.finding_errors(findings, evidence.load_sources(DATA)) == []


def test_valid_finding_has_no_errors():
    assert evidence.finding_errors([finding()], SOURCES) == []


CASES = {
    "invented quote": (finding(quotes=[{"source": "SRS-900", "quote": "shall stop after 8 seconds"}]),
                       "a quote is not in SRS-900"),
    "unknown source": (finding(quotes=[{"source": "SRS-901", "quote": "shall stop after 9 seconds"}]),
                       "source SRS-901 does not exist"),
    "short quote": (finding(quotes=[{"source": "SRS-900", "quote": "9 seconds"}]), "fewer than 3 words"),
    "number without proof": (finding(statement="No test shows the stop after 10 seconds."),
                             "10 is in no quote"),
    "finding without a quote": (finding(quotes=[]), "[schema]"),
    "decision without a person": (finding(decision="accepted"), "[schema]"),
    "open finding with a person": (finding(decided_by="Someone"), "[schema]"),
}


@pytest.mark.parametrize("case", CASES)
def test_invalid_finding_is_reported(case):
    entry, expected = CASES[case]
    errors = evidence.finding_errors([entry], SOURCES)
    assert any(expected in error for error in errors), errors


def test_quote_of_a_closed_finding_can_be_out_of_date():
    decided = {"decided_by": "A person", "decided_on": "2026-12-28", "reason": "Example reason"}
    outdated = [{"source": "SRS-900", "quote": "text that was removed"}]
    assert evidence.finding_errors([finding(decision="closed", quotes=outdated, **decided)], SOURCES) == []
    assert evidence.finding_errors([finding(decision="accepted", quotes=outdated, **decided)], SOURCES)


def test_only_proposals_with_proof_are_added_and_they_are_open():
    invented = {**PROPOSAL, "title": "An invented quote", "quotes": [
        {"source": "SRS-900", "quote": "this text does not exist"}]}
    without = {**PROPOSAL, "title": "Without any quote", "quotes": []}
    proposals = [evidence.Proposal(**p) for p in (PROPOSAL, invented, without, PROPOSAL)]
    added, rejected = evidence.add([finding(title="Another title")], proposals, SOURCES, "A model",
                                   "2026-12-27")
    assert [(f["id"], f["decision"]) for f in added] == [("GAP-901", "open")]
    assert [title for title, _ in rejected] == ["An invented quote", "Without any quote", PROPOSAL["title"]]


class FakeClient:
    """Return a fixed answer in place of the Claude API."""

    def __init__(self, stop_reason="end_turn"):
        self.stop_reason = stop_reason
        self.beta = SimpleNamespace(messages=self)

    def parse(self, **request):
        self.request = request
        return SimpleNamespace(stop_reason=self.stop_reason, model="a-model",
                               parsed_output=evidence.Proposals(findings=[PROPOSAL]))


def test_model_receives_the_sources_and_known_findings():
    client = FakeClient()
    proposals, model = evidence.ask(client, SOURCES, [finding(title="A known gap")])
    text = client.request["messages"][0]["content"]
    assert SOURCES["SRS-900"] in text and "A known gap (open)" in text
    assert proposals[0].title == PROPOSAL["title"] and model == "a-model"


def test_incomplete_answer_is_not_used():
    with pytest.raises(RuntimeError, match="max_tokens"):
        evidence.ask(FakeClient("max_tokens"), SOURCES, [])
