"""Each test breaks the link between a test case and its result, and expects an error."""
import pytest

import samd
import trace_results as trace

DATA = samd.load()
AUTOMATED = [t["id"] for t in DATA["test-cases"] if t["method"] == "automated"]
# The records can be free of manual test cases, so the tests add one.
DATA["test-cases"].append({"id": "TC-900", "title": "Manual test case", "verifies": ["SRS-010"],
                           "method": "manual", "reason": "Example", "expected": "Example"})


def passed(*ids, name="tests.test_x", outcome="passed"):
    return trace.Result(name, ids, outcome)


@pytest.fixture
def results():
    return [passed(ref) for ref in AUTOMATED]


def test_complete_results_have_no_errors(results):
    assert trace.trace_errors(DATA, results) == []


CASES = {
    "test case without a test": (lambda r: r.pop(0), "[trace] TC-001 has no executed test"),
    "failed test": (
        lambda r: r.append(passed("TC-007", outcome="failed")),
        "[result] TC-007 failed in 1 of 2 tests. Affected: SRS-007, RISK-005"),
    "skipped test": (
        lambda r: r.append(passed("TC-001", outcome="skipped")), "[result] TC-001 skipped"),
    "test without a test case": (lambda r: r.append(passed()), "names no test case"),
    "unknown test case": (lambda r: r.append(passed("TC-999")), "names unknown TC-999"),
    "manual test case with a test": (
        lambda r: r.append(passed("TC-900")), "[trace] TC-900 is manual"),
}


@pytest.mark.parametrize("case", CASES)
def test_broken_result_is_reported(results, case):
    change, expected = CASES[case]
    change(results)
    errors = trace.trace_errors(DATA, results)
    assert len(errors) == 1 and expected in errors[0], errors


@pytest.mark.parametrize("statuses, expected", [
    ([trace.PASSED, trace.PASSED], trace.PASSED),
    ([trace.PASSED, trace.OPEN], trace.OPEN),
    ([trace.OPEN, trace.FAILED], trace.FAILED),
    ([], trace.OPEN)])
def test_requirement_passes_only_if_all_test_cases_pass(statuses, expected):
    assert trace.combine(statuses) == expected


def test_report_shows_the_risk_of_a_failed_test(results):
    results.append(passed("TC-007", outcome="failed"))
    text = trace.report(DATA, results, trace.trace_errors(DATA, results))
    row = next(line for line in text.splitlines() if line.startswith("| RISK-005"))
    assert row.endswith("| SRS-007 | TC-007 | Failed |")


JUNIT = """<testsuites><testsuite>
<testcase classname="a" name="1"><properties><property name="test_case" value="TC-001"/></properties></testcase>
<testcase classname="a" name="2"><properties><property name="test_case" value="TC-002"/></properties><failure/></testcase>
<testcase classname="a" name="3"><properties><property name="test_case" value="TC-003"/></properties><skipped/></testcase>
<testcase classname="" name="tests.system.test_x"><error/></testcase>
</testsuite></testsuites>"""


def test_junit_report_is_read(tmp_path):
    file = tmp_path / "junit.xml"
    file.write_text(JUNIT, encoding="utf-8")
    assert [(r.test_cases, r.outcome) for r in trace.read_junit(file)] == [
        (("TC-001",), "passed"), (("TC-002",), "failed"), (("TC-003",), "skipped"),
        ((), "failed")]
