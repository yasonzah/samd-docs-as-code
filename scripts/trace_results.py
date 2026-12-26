"""Link the results of the executed tests to test cases, requirements, and risks.

Usage:
  python scripts/trace_results.py build/junit.xml build/trace-report.md

The first file is the JUnit report of `pytest tests/system`. The second file is
the report that this script writes. The script fails if a link is missing or if
a test did not pass.
"""
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import samd

PASSED, FAILED, OPEN = "Passed", "Failed", "Not executed"


@dataclass(frozen=True)
class Result:
    name: str
    test_cases: tuple
    outcome: str  # "passed", "failed", or "skipped"


def read_junit(path):
    results = []
    for case in ET.parse(path).iter("testcase"):
        outcome = "passed"
        if case.find("failure") is not None or case.find("error") is not None:
            outcome = "failed"
        elif case.find("skipped") is not None:  # Also an expected failure (xfail).
            outcome = "skipped"
        ids = tuple(p.get("value") for p in case.iter("property") if p.get("name") == "test_case")
        name = ".".join(filter(None, [case.get("classname"), case.get("name")]))
        results.append(Result(name, ids, outcome))
    return results


def case_status(test_case, results):
    outcomes = {r.outcome for r in results if test_case["id"] in r.test_cases}
    if "failed" in outcomes:
        return FAILED
    return PASSED if outcomes == {"passed"} else OPEN


def combine(statuses):
    """A requirement passes only if each of its test cases passes."""
    if FAILED in statuses:
        return FAILED
    return PASSED if statuses and set(statuses) == {PASSED} else OPEN


def requirement_status(requirement, tests, status):
    return combine([status[t["id"]] for t in tests if requirement in t["verifies"]])


def affected(test_case, risks):
    """Name the requirements of a test case and the risks that they control."""
    refs = list(test_case["verifies"])
    refs += [r["id"] for r in risks
             if any(c["requirement"] in test_case["verifies"] for c in r["controls"])]
    return ", ".join(refs)


def trace_errors(data, results):
    errors = []
    tests, risks = data["test-cases"], data["risks"]
    known = {t["id"] for t in tests}
    for result in results:
        if not result.test_cases:
            # A file that pytest cannot import also ends up here.
            errors.append(f"[trace] {result.name} ({result.outcome}) names no test case")
        for ref in result.test_cases:
            if ref not in known:
                errors.append(f"[trace] {result.name} names unknown {ref}")
    for test in tests:
        linked = [r for r in results if test["id"] in r.test_cases]
        effect = f"Affected: {affected(test, risks)}"
        if test["method"] == "manual":
            if linked:
                errors.append(f"[trace] {test['id']} is manual, but {linked[0].name} executes it")
            continue
        if not linked:
            errors.append(f"[trace] {test['id']} has no executed test. {effect}")
        for outcome in ("failed", "skipped"):
            count = sum(r.outcome == outcome for r in linked)
            if count:
                errors.append(f"[result] {test['id']} {outcome} in {count} of {len(linked)} "
                              f"tests. {effect}")
    return errors


def report(data, results, errors):
    tests, risks = data["test-cases"], data["risks"]
    status = {t["id"]: case_status(t, results) for t in tests}
    count = lambda value: sum(s == value for s in status.values())
    verdict = "The check failed." if errors else "The check passed."
    lines = [
        "# Test and traceability report\n",
        f"{verdict} Test cases: {count(PASSED)} passed, {count(FAILED)} failed, "
        f"{count(OPEN)} not executed.\n"]
    if errors:
        lines += ["## Problems\n", *(f"- {error}" for error in errors), ""]
    lines += [
        "## Risk controls\n",
        samd.table(["Risk", "Harm", "Control", "Test cases", "Result"], [
            [r["id"], r["harm"], c["requirement"],
             ", ".join(t["id"] for t in tests if c["requirement"] in t["verifies"]),
             requirement_status(c["requirement"], tests, status)]
            for r in risks for c in r["controls"]]),
        "## Requirements\n",
        samd.table(["Requirement", "Test cases", "Result"], [
            [r["id"], ", ".join(t["id"] for t in tests if r["id"] in t["verifies"]),
             requirement_status(r["id"], tests, status)]
            for r in data["software-requirements"]]),
        "## Test cases\n",
        samd.table(["Test case", "Title", "Method", "Tests", "Result"], [
            [t["id"], t["title"], t["method"].capitalize(),
             sum(t["id"] in r.test_cases for r in results), status[t["id"]]] for t in tests]),
    ]
    return "\n".join(lines)


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    junit, output = Path(argv[1]), Path(argv[2])
    if not junit.exists():
        print(f"[trace] {junit} is missing. Run: make test")
        return 1
    data, results = samd.load(), read_junit(junit)
    invalid = samd.validate(data)
    if invalid:
        print("\n".join(invalid))
        return 1
    errors = trace_errors(data, results)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report(data, results, errors), encoding="utf-8")
    print("\n".join(errors) if errors else "All test cases are traced to passed tests or are manual.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
