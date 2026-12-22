"""Validate the SaMD records and render them as Markdown pages.

Usage:
  python scripts/samd.py validate   Check records, links between them, and risk rules.
  python scripts/samd.py render     Write docs/generated/*.md.
  python scripts/samd.py check      Validate, and fail if docs/generated is out of date.
"""
import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
RECORDS = ["system-requirements", "software-requirements", "test-cases", "risks"]
HTTP_METHODS = {"get", "put", "post", "delete", "patch", "head", "options", "trace"}
PLACEHOLDER = re.compile(r"\b(TODO|TBD|TBC|FIXME|XXX)\b", re.IGNORECASE)


class StrictLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate keys instead of keeping the last one."""

    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(k, deep=True) for k, _ in node.value]
        for key in keys:
            if keys.count(key) > 1:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r}", node.start_mark)
        return super().construct_mapping(node, deep)


def read_yaml(path):
    with open(path, encoding="utf-8") as file:
        return yaml.load(file, StrictLoader)


def load(root=ROOT):
    data = {name: read_yaml(root / "data" / f"{name}.yaml") for name in RECORDS}
    data["policy"] = read_yaml(root / "data" / "policy.yaml")
    data["openapi"] = read_yaml(root / "openapi" / "openapi.yaml")
    return data


def schema_errors(name, records):
    schema = json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text("utf-8"))
    errors = []
    for error in Draft202012Validator(schema).iter_errors(records):
        path = list(error.absolute_path)
        label = f"entry {path[0] + 1}" if path else "file"
        if path and isinstance(records[path[0]], dict):
            label = records[path[0]].get("id", label)
        field = ".".join(str(p) for p in path[1:])
        errors.append(f"[schema] {name}: {label}{' ' + field if field else ''}: {error.message}")
    return errors


def acceptable(level, policy):
    return level["probability"] <= policy["max_acceptable_probability"][level["severity"]]


def operations(openapi):
    for path, item in openapi.get("paths", {}).items():
        for method, operation in item.items():
            if method in HTTP_METHODS:
                yield f"{method.upper()} {path}", operation


def validate(data):
    errors = [e for name in RECORDS for e in schema_errors(name, data[name])]
    if errors:
        return errors  # The link checks need well-formed records.

    policy = data["policy"]
    systems, requirements, tests, risks = (data[name] for name in RECORDS)
    ids = {name: {r["id"] for r in data[name]} for name in RECORDS}

    for name in RECORDS:
        listed = [r["id"] for r in data[name]]
        for dup in sorted({i for i in listed if listed.count(i) > 1}):
            errors.append(f"[id] {dup} is used more than once in {name}")
        for record in data[name]:
            if PLACEHOLDER.search(json.dumps(record, ensure_ascii=False)):
                errors.append(f"[placeholder] {record['id']} still contains placeholder text")

    traced, verified, controls = set(), set(), set()
    for req in requirements:
        for ref in req["traces_to"]:
            traced.add(ref)
            if ref not in ids["system-requirements"]:
                errors.append(f"[link] {req['id']} traces to unknown {ref}")
    for test in tests:
        for ref in test["verifies"]:
            verified.add(ref)
            if ref not in ids["software-requirements"]:
                errors.append(f"[link] {test['id']} verifies unknown {ref}")

    for risk in risks:
        for control in risk["controls"]:
            controls.add(control["requirement"])
            if control["requirement"] not in ids["software-requirements"]:
                errors.append(f"[link] {risk['id']} uses unknown control {control['requirement']}")
        initial, residual = risk["initial"], risk["residual"]
        if not acceptable(residual, policy):
            errors.append(f"[risk] {risk['id']} residual risk is unacceptable")
        if any(residual[k] > initial[k] for k in ("severity", "probability")):
            errors.append(f"[risk] {risk['id']} residual risk is higher than the initial risk")
        if not acceptable(initial, policy) and {c["type"] for c in risk["controls"]} == {"information"}:
            errors.append(f"[risk] {risk['id']} relies only on information for safety")
        if (initial["severity"] >= policy["serious_injury_from"]
                and policy["software_safety_class"] != "C"):
            errors.append(
                f"[class] {risk['id']} can lead to serious injury, "
                f"but the software safety class is {policy['software_safety_class']}")

    for system in systems:
        if system["id"] not in traced:
            errors.append(f"[coverage] {system['id']} has no software requirement")
    for req in requirements:
        if req["id"] not in verified:
            errors.append(f"[coverage] {req['id']} has no test case")
        if req.get("risk_control", False) != (req["id"] in controls):
            errors.append(f"[risk] {req['id']} risk_control flag does not match data/risks.yaml")

    for name, operation in operations(data["openapi"]):
        refs = operation.get("x-requirements") or []
        if not refs:
            errors.append(f"[api] {name} has no x-requirements")
        for ref in refs:
            if ref not in ids["software-requirements"]:
                errors.append(f"[api] {name} refers to unknown {ref}")
    return errors


def table(header, rows):
    def line(cells):
        return "| " + " | ".join(str(c).replace("|", "\\|") for c in cells) + " |"
    return "\n".join([line(header), line(["---"] * len(header)), *map(line, rows)]) + "\n"


def page(title, intro, *parts):
    note = "<!-- Generated by scripts/samd.py from data/*.yaml. Do not edit. -->\n"
    return "\n".join([note, f"# {title}\n", intro + "\n", *parts])


def render(data):
    policy = data["policy"]
    systems, requirements, tests, risks = (data[name] for name in RECORDS)
    joined = lambda items: ", ".join(items) or "None"

    def level(value):
        verdict = "acceptable" if acceptable(value, policy) else "unacceptable"
        return f"S{value['severity']} P{value['probability']}, {verdict}"

    srs = page(
        "Software requirements specification",
        "This page lists the software requirements of "
        f"{policy['product']} (IEC 62304, clause 5.2). Software safety class: "
        f"{policy['software_safety_class']}, provisional.",
        "## System requirements\n",
        table(["ID", "Requirement"], [[s["id"], s["text"]] for s in systems]),
        "## Software requirements\n",
        table(["ID", "Type", "Requirement", "Source", "Risk control"],
              [[r["id"], r["type"], r["text"], joined(r["traces_to"]),
                "Yes" if r.get("risk_control") else "No"] for r in requirements]),
    )
    scale = lambda key, letter: table(
        ["Level", "Name", "Meaning"],
        [[f"{letter}{n}", v["name"], v["meaning"]] for n, v in policy[key].items()])
    matrix = table(
        ["Severity", *(f"P{p}" for p in policy["probability"])],
        [[f"S{s}", *("Acceptable" if acceptable({"severity": s, "probability": p}, policy)
                     else "Unacceptable" for p in policy["probability"])]
         for s in policy["severity"]])
    risk_page = page(
        "Risk table",
        "This page records risk analysis, evaluation, and control (ISO 14971, clauses 5 to 7). "
        "S is the severity of harm. P is the probability of harm.",
        "## Risk analysis\n",
        table(["ID", "Hazard", "Sequence of events", "Hazardous situation", "Harm"],
              [[r["id"], r["hazard"], r["sequence"], r["hazardous_situation"], r["harm"]]
               for r in risks]),
        "## Risk evaluation and control\n",
        table(["ID", "Initial risk", "Controls", "Residual risk"],
              [[r["id"], level(r["initial"]),
                joined(f"{c['requirement']} ({c['type']})" for c in r["controls"]),
                level(r["residual"])] for r in risks]),
        "## Severity scale\n", scale("severity", "S"),
        "## Probability scale\n", scale("probability", "P"),
        "## Acceptability matrix\n", matrix,
    )
    rows = []
    for req in requirements:
        rid = req["id"]
        rows.append([
            joined(req["traces_to"]), rid,
            joined(f"`{n}`" for n, op in operations(data["openapi"])
                   if rid in op.get("x-requirements", [])),
            joined(t["id"] for t in tests if rid in t["verifies"]),
            joined(r["id"] for r in risks if rid in [c["requirement"] for c in r["controls"]]),
        ])
    trace = page(
        "Traceability matrix",
        "This page links system requirements, software requirements, API operations, "
        "test cases, and risks (IEC 62304, clauses 5.1.1 and 7.3.3).",
        "## Requirements\n",
        table(["System", "Software", "API operation", "Test case", "Risk"], rows),
        "## Risk controls\n",
        table(["Risk", "Software item", "Control", "Test case"],
              [[r["id"], r["software_item"], c["requirement"],
                joined(t["id"] for t in tests if c["requirement"] in t["verifies"])]
               for r in risks for c in r["controls"]]),
        "## Test cases\n",
        "Each test case is a specification. No test has been executed.\n",
        table(["ID", "Title", "Expected result"],
              [[t["id"], t["title"], t["expected"]] for t in tests]),
    )
    return {"srs.md": srs, "risks.md": risk_page, "traceability.md": trace}


def main(argv):
    if len(argv) != 2 or argv[1] not in {"validate", "render", "check"}:
        print(__doc__)
        return 2
    try:
        data = load()
    except yaml.YAMLError as error:
        print(f"[yaml] {error}")
        return 1
    errors = validate(data)
    out = ROOT / "docs" / "generated"
    if not errors and argv[1] == "render":
        out.mkdir(parents=True, exist_ok=True)
        for name, text in render(data).items():
            (out / name).write_text(text, encoding="utf-8")
    if not errors and argv[1] == "check":
        for name, text in render(data).items():
            path = out / name
            if not path.exists() or path.read_text("utf-8") != text:
                errors.append(f"[stale] docs/generated/{name} is out of date. Run: make render")
    print("\n".join(errors) if errors else "All SaMD record checks passed.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
