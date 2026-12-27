"""Find what a changed requirement affects, and check the change request that covers it.

Usage:
  python scripts/impact.py show SRS-008             List the records that a change would affect.
  python scripts/impact.py check BASE [report.md]   Compare the working tree with the Git
                                                    revision BASE, and check data/change-requests.yaml.

The check fails if a requirement changed without a change request, if an affected
record has no decision, or if a decision does not match the files.
"""
import ast
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml

import samd
from samd import ROOT

UPDATED, NO_CHANGE = "updated", "no_change"
KINDS = ["System requirement", "Risk", "Software item", "API operation", "Test case",
         "Reference question", "Plan"]
QUANTITY = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)[ -]?(second|minute|hour|day|mmHg|kPa)s?\b")


@dataclass
class Record:
    kind: str
    title: str
    text: str  # Everything that belongs to the record, so a comparison finds any change.
    requirements: set
    tests: dict = field(default_factory=dict)  # Test function -> source, for a test case


def dump(value):
    return yaml.safe_dump(value, allow_unicode=True, width=1000)


def test_functions(root):
    """Map each test case to the source of the test functions that execute it."""
    found = {}
    for path in sorted((root / "tests" / "system").glob("test_*.py")):
        source = path.read_text("utf-8")
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.FunctionDef):
                continue
            for mark in node.decorator_list:
                if (isinstance(mark, ast.Call) and isinstance(mark.func, ast.Attribute)
                        and mark.func.attr == "tc"):
                    lines = source.splitlines()[node.decorator_list[0].lineno - 1:node.end_lineno]
                    found.setdefault(mark.args[0].value, {})[
                        f"{path.name}::{node.name}"] = "\n".join(lines)
    return found


def snapshot(root=ROOT):
    """Return the requirements and the records that depend on them."""
    data = samd.load(root)
    requirements = {r["id"]: r for r in data["software-requirements"]}
    records = {}
    for s in data["system-requirements"]:
        records[s["id"]] = Record("System requirement", s["text"], dump(s), {
            r["id"] for r in requirements.values() if s["id"] in r["traces_to"]})
    for k in data["risks"]:
        records[k["id"]] = Record("Risk", k["harm"], dump(k),
                                  {c["requirement"] for c in k["controls"]})
    for i in data["software-items"]:
        code = [(root / path).read_text("utf-8") for path in i["source"] if (root / path).exists()]
        # An item also depends on the controls of the risks that it contributes to.
        controls = {c["requirement"] for k in data["risks"] if k["software_item"] == i["id"]
                    for c in k["controls"]}
        records[i["id"]] = Record("Software item", i["name"], "\n".join([dump(i), *code]),
                                  set(i["implements"]) | controls)
    for name, op in samd.operations(data["openapi"]):
        records[f"API-{op['operationId']}"] = Record("API operation", name, dump(op),
                                                     set(op.get("x-requirements") or []))
    tests = test_functions(root)
    for t in data["test-cases"]:
        code = tests.get(t["id"], {})
        records[t["id"]] = Record("Test case", t["title"], "\n".join([dump(t), *code.values()]),
                                  set(t["verifies"]), code)
    for q in samd.read_yaml(root / "knowledge-base" / "questions.yaml"):
        records[q["id"]] = Record("Reference question", q["question"], dump(q), set(q["sources"]))
    for name, text in data["plans"].items():
        title = text.split("\n", 1)[0].removeprefix("# ")
        records[f"DOC-{name.removesuffix('.md')}"] = Record(
            "Plan", title, text, set(re.findall(r"\bSRS-[0-9]{3}\b", text)))
    path = root / "data" / "change-requests.yaml"
    requests = (samd.read_yaml(path) or []) if path.exists() else []
    return requirements, records, requests


def snapshot_of(revision):
    """Read the files of a Git revision without a change to the working tree."""
    archive = subprocess.run(["git", "archive", revision], cwd=ROOT, capture_output=True, check=True)
    with tempfile.TemporaryDirectory() as folder:
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
            tar.extractall(folder, filter="data")
        return snapshot(Path(folder))


def affected(requirement, *snapshots):
    """Return the IDs of the records that depend on the requirement in any of the snapshots."""
    ids = {id for _, records, _ in snapshots for id, r in records.items()
           if requirement in r.requirements}
    find = lambda id: next(records[id] for _, records, _ in reversed(snapshots) if id in records)
    return {id: find(id) for id in sorted(ids, key=lambda id: (KINDS.index(find(id).kind), id))}


def quantities(text):
    return set(QUANTITY.findall(text))


def contains(text, quantity):
    """Find a quantity as text, such as '5 minutes', or in code, such as 'minutes=5'."""
    number, unit = re.escape(quantity[0]), quantity[1]
    return re.search(rf"(?<![\d.]){number}[ -]?{unit}s?\b|\b{unit}s? ?= ?{number}(?![\d.])", text)


def changed_requirements(old, new):
    return [id for id in sorted(old[0].keys() | new[0].keys())
            if id in old[0] and old[0][id] != new[0].get(id)]


def stale_errors(id, old, new):
    """Find affected records that still contain a value that the requirement no longer has."""
    if id not in new[0]:
        return []
    errors = []
    for number, unit in sorted(quantities(old[0][id]["text"]) - quantities(new[0][id]["text"])):
        for ref in affected(id, old, new):
            record = new[1].get(ref)
            if record is None:
                continue
            # Another requirement of the same record can still have this value.
            others = [new[0][r]["text"] for r in record.requirements - {id} if r in new[0]]
            if contains(record.text, (number, unit)) and not any(
                    contains(text, (number, unit)) for text in others):
                errors.append(f"[stale] {ref} still contains the old value of {id}: "
                              f"{number} {unit}{'s' if unit.islower() else ''}")
    return errors


def decision_errors(request, id, old, new):
    errors = []
    decisions = {d["id"]: d["decision"] for d in request["impact"]}
    for ref, record in affected(id, old, new).items():
        if ref not in decisions:
            errors.append(f"[impact] {request['id']} has no decision for {ref}, "
                          f"which depends on {id}")
            continue
        before, after = old[1].get(ref), new[1].get(ref)
        same = before is not None and after is not None and before.text == after.text
        if decisions[ref] == UPDATED and same:
            errors.append(f"[impact] {request['id']} says that {ref} is updated, but it is unchanged")
        elif decisions[ref] == NO_CHANGE and not same:
            errors.append(f"[impact] {request['id']} says that {ref} needs no change, but it changed")
        elif (decisions[ref] == UPDATED and before and after and before.tests
                and before.tests == after.tests):
            errors.append(f"[impact] {request['id']} says that {ref} is updated, "
                          "but its tests are unchanged")
    return errors


def check(old, new):
    """Return the changed requirements, the change request of each one, and the errors."""
    requests = new[2]
    errors = samd.schema_errors("change-requests", requests)
    if errors:
        return {}, errors
    listed = [r["id"] for r in requests]
    errors += [f"[id] {id} is used more than once in change-requests"
               for id in sorted({i for i in listed if listed.count(i) > 1})]
    active = [r for r in requests if r not in old[2]]  # Approved requests are already in BASE.
    errors += [f"[change] {r['id']} was approved earlier and is missing. Do not delete it."
               for r in old[2] if r["id"] not in listed]
    changed = changed_requirements(old, new)
    covered = {}
    for id in changed:
        covered[id] = next((r for r in active if id in r["changes"]), None)
        if covered[id] is None:
            errors.append(f"[change] {id} changed, but no new change request names it. "
                          f"Affected: {', '.join(affected(id, old, new))}")
        else:
            errors += decision_errors(covered[id], id, old, new)
        errors += stale_errors(id, old, new)
    for request in active:
        for id in request["changes"]:
            if id not in changed:
                errors.append(f"[change] {request['id']} names {id}, which did not change")
        known = {ref for id in request["changes"] for ref in affected(id, old, new)}
        errors += [f"[impact] {request['id']} has a decision for {d['id']}, which is not affected"
                   for d in request["impact"] if d["id"] not in known]
    return covered, errors


def report(old, new, covered, errors):
    lines = ["# Change impact report\n",
             ("The check failed." if errors else "The check passed.")
             + f" Changed requirements: {len(covered)}.\n"]
    if errors:
        lines += ["## Problems\n", *(f"- {error}" for error in errors), ""]
    for id, request in covered.items():
        after = new[0].get(id, {"text": "Deleted."})
        decisions = {d["id"]: d for d in request["impact"]} if request else {}
        rows = []
        for ref, record in affected(id, old, new).items():
            decision = decisions.get(ref, {"decision": "Missing", "reason": ""})
            rows.append([ref, record.kind, record.title,
                         decision["decision"].replace("_", " ").capitalize(), decision["reason"]])
        lines += [f"## {id}\n",
                  f"Change request: {request['id'] + ' ' + request['title'] if request else 'None'}\n",
                  f"- Before: {old[0][id]['text']}", f"- After: {after['text']}\n",
                  samd.table(["Affected", "Type", "Title", "Decision", "Reason"], rows)]
    return "\n".join(lines)


def main(argv):
    if len(argv) == 3 and argv[1] == "show":
        current = snapshot()
        if argv[2] not in current[0]:
            print(f"[impact] {argv[2]} does not exist")
            return 1
        print(f"{argv[2]}: {current[0][argv[2]]['text']}\n")
        for id, record in affected(argv[2], current).items():
            print(f"{record.kind:<19} {id:<24} {record.title}")
            for name in record.tests:
                print(f"{'':<19} {'':<24} {name}")
        return 0
    if len(argv) not in (3, 4) or argv[1] != "check":
        print(__doc__)
        return 2
    old, new = snapshot_of(argv[2]), snapshot()
    covered, errors = check(old, new)
    if len(argv) == 4:
        output = Path(argv[3])
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(report(old, new, covered, errors), encoding="utf-8")
        # The release evidence reads the problems from this file.
        output.with_suffix(".json").write_text(
            json.dumps({"changed": sorted(covered), "problems": errors}, indent=2) + "\n", encoding="utf-8")
    print("\n".join(errors) if errors else
          f"Changed requirements: {', '.join(covered) or 'none'}. All decisions match the files.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
