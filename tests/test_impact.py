"""Each test changes a requirement or a decision and expects the matching result."""
import copy

import pytest

import impact

BASE = impact.snapshot()
# The tests do not depend on the current text of SRS-008.
OLD_TEXT = "The software shall show the clinician a warning if the flagging service has recorded no heartbeat for 7 minutes."
NEW_TEXT = OLD_TEXT.replace("7 minutes", "3 minutes")
UPDATED = {"API-getFlaggingStatus", "ITEM-005", "TC-008"}


@pytest.fixture
def old():
    old = copy.deepcopy(BASE)
    old[0]["SRS-008"]["text"] = OLD_TEXT
    old[2].clear()
    for id in UPDATED:
        old[1][id].text = "Old: 7 minutes"
    old[1]["TC-008"].tests = {"test": "advance(420)"}
    return old


@pytest.fixture
def new(old):
    """A complete change: the requirement, three records, and a decision for each affected record."""
    new = copy.deepcopy(old)
    new[0]["SRS-008"]["text"] = NEW_TEXT
    for id in UPDATED:
        new[1][id].text = "New: 3 minutes"
    new[1]["TC-008"].tests = {"test": "advance(180)"}
    new[2].append({
        "id": "CR-900", "title": "Shorter detection time", "reason": "Example of a change request",
        "changes": ["SRS-008"], "impact": [
            {"id": id, "decision": "updated" if id in UPDATED else "no_change",
             "reason": "Example reason"} for id in impact.affected("SRS-008", old, new)]})
    return new


def decide(new, id, decision):
    next(d for d in new[2][0]["impact"] if d["id"] == id)["decision"] = decision


def test_affected_records_have_every_type():
    found = impact.affected("SRS-008", BASE)
    assert {"SYS-003", "RISK-001", "ITEM-004", "ITEM-005", "API-getFlaggingStatus", "TC-008",
            "Q-013", "DOC-risk-management-plan"} <= found.keys()
    assert "RISK-002" not in found and "TC-012" not in found
    assert "test_screens.py::test_warning_if_the_flagging_service_is_stopped" in found["TC-008"].tests


def test_complete_change_has_no_errors(old, new):
    covered, errors = impact.check(old, new)
    assert errors == []
    assert covered["SRS-008"]["id"] == "CR-900"


def test_no_change_needs_no_request(old):
    assert impact.check(old, copy.deepcopy(old)) == ({}, [])


CASES = {
    "no change request": (lambda n: n[2].clear(), "[change] SRS-008 changed, but no new change request"),
    "missing decision": (
        lambda n: n[2][0]["impact"].remove(next(d for d in n[2][0]["impact"] if d["id"] == "RISK-001")),
        "[impact] CR-900 has no decision for RISK-001"),
    "updated, but unchanged": (
        lambda n: decide(n, "RISK-001", "updated"), "RISK-001 is updated, but it is unchanged"),
    "no change, but changed": (
        lambda n: decide(n, "ITEM-005", "no_change"), "ITEM-005 needs no change, but it changed"),
    "test case without a new test": (
        lambda n: n[1]["TC-008"].tests.update(test="advance(420)"), "its tests are unchanged"),
    "old value in a record": (
        lambda n: setattr(n[1]["ITEM-005"], "text", "timedelta(minutes=7)"),
        "[stale] ITEM-005 still contains the old value of SRS-008: 7 minutes"),
    "unaffected record": (
        lambda n: n[2][0]["impact"].append(
            {"id": "RISK-002", "decision": "no_change", "reason": "Example reason"}),
        "RISK-002, which is not affected"),
    "request without a change": (
        lambda n: n[2][0]["changes"].append("SRS-001"), "names SRS-001, which did not change"),
    "request without a reason": (lambda n: n[2][0].pop("reason"), "[schema]"),
}


@pytest.mark.parametrize("case", CASES)
def test_incomplete_change_is_reported(old, new, case):
    change, expected = CASES[case]
    change(new)
    errors = impact.check(old, new)[1]
    assert any(expected in error for error in errors), errors


def test_earlier_request_does_not_cover_a_new_change(old, new):
    old[2].append(copy.deepcopy(new[2][0]))
    assert any("no new change request" in error for error in impact.check(old, new)[1])


def test_deleted_request_is_reported(old):
    new = copy.deepcopy(old)
    old[2].append({"id": "CR-001"})
    assert impact.check(old, new)[1] == [
        "[change] CR-001 was approved earlier and is missing. Do not delete it."]


def test_value_of_another_requirement_is_not_stale(old, new):
    new[1]["ITEM-005"].text = "within 5 minutes"
    old[0]["SRS-008"]["text"] = OLD_TEXT.replace("7", "5")
    new[1]["ITEM-005"].requirements.add("SRS-013")  # SRS-013 also contains 5 minutes.
    assert not any("ITEM-005" in error for error in impact.stale_errors("SRS-008", old, new))


@pytest.mark.parametrize("text, expected", [
    ("after 5 minutes", True), ("timedelta(minutes=5)", True), ("a 5-minute limit", True),
    ("after 15 minutes", False), ("after 1.5 minutes", False), ("minutes=50", False),
    ("5 seconds", False)])
def test_quantity_is_found_as_a_whole(text, expected):
    assert bool(impact.contains(text, ("5", "minute"))) is expected


def test_report_shows_missing_decisions(old, new):
    new[2].clear()
    covered, errors = impact.check(old, new)
    text = impact.report(old, new, covered, errors)
    assert "The check failed." in text
    assert "| TC-008 | Test case |" in text and "| Missing |" in text


def test_git_revision_is_read():
    assert "SRS-008" in impact.snapshot_of("HEAD")[0]
