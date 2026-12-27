"""Each test breaks one valid record and expects the matching check to fail."""
import copy
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import samd  # noqa: E402

SRS, TC, SYS, RISK = "software-requirements", "test-cases", "system-requirements", "risks"
ITEM, SOUP = "software-items", "soup"


@pytest.fixture
def data():
    return copy.deepcopy(samd.load())


def test_repository_records_are_valid(data):
    assert samd.validate(data) == []


def edit(name, index, **changes):
    return lambda d: d[name][index].update(changes)


def edit_plan(change, name="development-plan.md"):
    return lambda d: d["plans"].update({name: change(d["plans"][name])})


CASES = {
    "requirement without shall": (edit(SRS, 0, text="The software stores each reading."), "[schema]"),
    "requirement without source": (edit(SRS, 0, traces_to=[]), "[schema]"),
    "risk without controls": (edit(RISK, 0, controls=[]), "[schema]"),
    "unknown field": (edit(SRS, 0, prioritty="high"), "[schema]"),
    "duplicate ID": (edit(SRS, 1, id="SRS-001"), "[id] SRS-001"),
    "placeholder text": (edit(TC, 0, title="TODO name this test case"), "[placeholder] TC-001"),
    "unknown system requirement": (edit(SRS, 0, traces_to=["SYS-999"]), "unknown SYS-999"),
    "unknown requirement in test": (edit(TC, 0, verifies=["SRS-999"]), "unknown SRS-999"),
    "unknown risk control": (
        edit(RISK, 0, controls=[{"type": "protective", "requirement": "SRS-999"}]),
        "unknown control SRS-999"),
    "system requirement not covered": (
        lambda d: d[SYS].append({"id": "SYS-900", "text": "The system shall do more."}),
        "[coverage] SYS-900"),
    "requirement not tested": (lambda d: d[TC].pop(4), "[coverage] SRS-005"),
    "control flag missing": (edit(SRS, 1, risk_control=False), "[risk] SRS-002"),
    "control flag without risk": (edit(SRS, 0, risk_control=True), "[risk] SRS-001"),
    "residual risk unacceptable": (
        edit(RISK, 0, residual={"severity": 4, "probability": 2}), "residual risk is unacceptable"),
    "residual risk above initial": (
        edit(RISK, 0, initial={"severity": 3, "probability": 1}), "higher than the initial"),
    "information as only control": (
        edit(RISK, 3, controls=[{"type": "information", "requirement": "SRS-010"}]),
        "only on information"),
    "safety class too low": (
        lambda d: d["policy"].update(software_safety_class="B"), "[class] RISK-001"),
    "requirement without item": (
        edit(ITEM, 2, implements=["SRS-001"]), "[coverage] SRS-009 is not allocated"),
    "unknown requirement in item": (edit(ITEM, 0, implements=["SRS-999"]), "unknown SRS-999"),
    "unknown SOUP in item": (edit(ITEM, 0, soup=["SOUP-999"]), "unknown SOUP-999"),
    "SOUP without item": (edit(ITEM, 2, soup=["SOUP-002"]), "[coverage] SOUP-004"),
    "interface to unknown item": (
        edit(ITEM, 0, interfaces=[{"to": "ITEM-999", "description": "HTTPS. Sends data."}]),
        "unknown ITEM-999"),
    "risk with unknown item": (edit(RISK, 0, software_item="ITEM-999"), "unknown ITEM-999"),
    "item class above system class": (
        lambda d: d["policy"].update(software_safety_class="B"), "[class] ITEM-001 has a higher"),
    "item class too low for its risk": (
        edit(ITEM, 3, safety_class="B"), "[class] RISK-001 can lead to serious injury, but ITEM-004"),
    "lower class without segregation": (
        edit(ITEM, 4, safety_class="B"), "[class] ITEM-005 is below class C"),
    "no item with system class": (
        lambda d: [i.update(safety_class="B") for i in d[ITEM]], "[class] no software item"),
    "missing source file": (
        lambda d: d["source"].remove("cuffnote/portal.py"),
        "[link] ITEM-005 refers to missing file cuffnote/portal.py"),
    "source file without item": (
        lambda d: d["source"].add("cuffnote/new.py"), "[coverage] cuffnote/new.py"),
    "test case without method": (lambda d: d[TC][0].pop("method"), "[schema]"),
    "manual test case without reason": (edit(TC, 0, method="manual"), "[schema]"),
    "SOUP version is a range": (edit(SOUP, 0, version=">=0.80"), "[schema]"),
    "plan for another version": (
        lambda d: d["policy"].update(version="9.9"), "[version] docs/risk-management-plan.md"),
    "plan section missing": (
        edit_plan(lambda t: t.replace("## Integration\n", "")),
        '[plan] docs/development-plan.md: section "Integration" (IEC 62304, 5.1.5)'),
    "plan section with a comment only": (
        edit_plan(lambda t: t.split("## Common software defects")[0]
                  + "## Common software defects\n\n<!-- Guidance -->\n"),
        "(IEC 62304, 5.1.12) is missing or empty"),
    "placeholder in plan": (
        edit_plan(lambda t: t + "\nTBD\n"), "(IEC 62304, 5.1.12) is not finished"),
    "API operation without requirement": (
        lambda d: next(samd.operations(d["openapi"]))[1].pop("x-requirements"), "[api]"),
    "API operation with unknown requirement": (
        lambda d: next(samd.operations(d["openapi"]))[1].update({"x-requirements": ["SRS-999"]}),
        "[api]"),
}


@pytest.mark.parametrize("case", CASES)
def test_broken_record_is_reported(data, case):
    change, expected = CASES[case]
    change(data)
    errors = samd.validate(data)
    assert any(expected in error for error in errors), errors


def test_duplicate_yaml_key_is_rejected(tmp_path):
    file = tmp_path / "dup.yaml"
    file.write_text("id: SRS-001\nid: SRS-002\n", encoding="utf-8")
    with pytest.raises(yaml.YAMLError, match="duplicate key"):
        samd.read_yaml(file)


@pytest.mark.parametrize("name", [SRS, TC, RISK, ITEM, SOUP])
def test_template_matches_schema_but_is_not_a_finished_record(name, data):
    template = samd.read_yaml(ROOT / "templates" / f"{name}.yaml")
    assert samd.schema_errors(name, template) == []
    data[name] += template
    assert any("[placeholder]" in error for error in samd.validate(data))


@pytest.mark.parametrize("name", ["development-plan.md", "risk-management-plan.md"])
def test_plan_template_has_all_sections_but_is_not_finished(name, data):
    data["plans"][name] = (ROOT / "templates" / name).read_text("utf-8")
    errors = [error for error in samd.plan_errors(data) if f"docs/{name}" in error]
    assert not any(error.startswith("[plan]") for error in errors)
    assert len(errors) == len(data["policy"]["plans"][name]["sections"]) + 1
