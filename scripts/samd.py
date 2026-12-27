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
RECORDS = ["system-requirements", "software-requirements", "test-cases", "risks",
           "software-items", "soup"]
CLASSES = "ABC"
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
    data["plans"] = {name: (root / "docs" / name).read_text("utf-8")
                     for name in data["policy"]["plans"]}
    data["openapi"] = read_yaml(root / "openapi" / "openapi.yaml")
    data["source"] = {p.relative_to(root).as_posix() for p in (root / "cuffnote").iterdir()
                      if p.suffix in {".py", ".html"} and not p.name.startswith("__")}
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


def sections(markdown):
    """Map each level 2 heading to the text below it."""
    parts = re.split(r"^## +(.+?) *$", markdown, flags=re.MULTILINE)
    return dict(zip(parts[1::2], (body.strip() for body in parts[2::2])))


def architecture_errors(data, ids):
    errors = []
    system_class = data["policy"]["software_safety_class"]
    items = {item["id"]: item for item in data["software-items"]}
    used = {
        "software-requirements": {r for i in items.values() for r in i["implements"]},
        "soup": {s for i in items.values() for s in i.get("soup", [])},
    }
    for item in items.values():
        refs = [("software-requirements", r) for r in item["implements"]]
        refs += [("soup", s) for s in item.get("soup", [])]
        refs += [("software-items", i["to"]) for i in item.get("interfaces", [])]
        for name, ref in refs:
            if ref not in ids[name]:
                errors.append(f"[link] {item['id']} refers to unknown {ref}")
        if CLASSES.index(item["safety_class"]) > CLASSES.index(system_class):
            errors.append(f"[class] {item['id']} has a higher class than the software system")
        if item["safety_class"] < system_class and "segregation" not in item:
            errors.append(f"[class] {item['id']} is below class {system_class} "
                          "but has no segregation rationale")
    if all(item["safety_class"] < system_class for item in items.values()):
        errors.append(f"[class] no software item has the system class {system_class}")
    for ref in sorted(ids["software-requirements"] - used["software-requirements"]):
        errors.append(f"[coverage] {ref} is not allocated to a software item")
    listed = {path: item["id"] for item in items.values() for path in item["source"]}
    for path in sorted(listed.keys() - data["source"]):
        errors.append(f"[link] {listed[path]} refers to missing file {path}")
    for path in sorted(data["source"] - listed.keys()):
        errors.append(f"[coverage] {path} belongs to no software item")
    for ref in sorted(ids["soup"] - used["soup"]):
        errors.append(f"[coverage] {ref} is not used by a software item")

    for risk in data["risks"]:
        item = items.get(risk["software_item"])
        if item is None:
            errors.append(f"[link] {risk['id']} refers to unknown {risk['software_item']}")
        elif (risk["initial"]["severity"] >= data["policy"]["serious_injury_from"]
                and item["safety_class"] != "C"):
            errors.append(f"[class] {risk['id']} can lead to serious injury, "
                          f"but {item['id']} is class {item['safety_class']}")
    return errors


def plan_errors(data):
    errors = []
    for name, rule in data["policy"]["plans"].items():
        # A comment with guidance does not count as content.
        text = re.sub(r"<!--.*?-->", "", data["plans"][name], flags=re.DOTALL)
        plan = sections(text)
        for clause, title in rule["sections"].items():
            where = f"docs/{name}: section \"{title}\" ({rule['standard']}, {clause})"
            if not plan.get(title):
                errors.append(f"[plan] {where} is missing or empty")
            elif PLACEHOLDER.search(plan[title]):
                errors.append(f"[placeholder] {where} is not finished")
        if PLACEHOLDER.search(text.split("\n## ")[0]):
            errors.append(f"[placeholder] docs/{name}: the introduction is not finished")
    version = data["policy"]["version"]
    scope = sections(data["plans"]["risk-management-plan.md"]).get("Scope", "")
    if not PLACEHOLDER.search(scope) and f"version {version} of" not in scope:
        errors.append(f"[version] docs/risk-management-plan.md: the scope does not name version {version}")
    return errors


def validate(data):
    errors = [e for name in RECORDS for e in schema_errors(name, data[name])]
    if errors:
        return errors  # The link checks need well-formed records.

    policy = data["policy"]
    systems, requirements, tests, risks, items, soup = (data[name] for name in RECORDS)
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
    return errors + architecture_errors(data, ids) + plan_errors(data)


def table(header, rows):
    def line(cells):
        return "| " + " | ".join(str(c).replace("|", "\\|") for c in cells) + " |"
    return "\n".join([line(header), line(["---"] * len(header)), *map(line, rows)]) + "\n"


def page(title, intro, *parts):
    note = "<!-- Generated by scripts/samd.py from data/*.yaml. Do not edit. -->\n"
    return "\n".join([note, f"# {title}\n", intro + "\n", *parts])


def render(data):
    policy = data["policy"]
    systems, requirements, tests, risks, items, soup = (data[name] for name in RECORDS)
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
            joined(i["id"] for i in items if rid in i["implements"]),
            joined(f"`{n}`" for n, op in operations(data["openapi"])
                   if rid in op.get("x-requirements", [])),
            joined(t["id"] for t in tests if rid in t["verifies"]),
            joined(r["id"] for r in risks if rid in [c["requirement"] for c in r["controls"]]),
        ])
    trace = page(
        "Traceability matrix",
        "This page links system requirements, software requirements, software items, API operations, "
        "test cases, and risks (IEC 62304, clauses 5.1.1 and 7.3.3).",
        "## Requirements\n",
        table(["System", "Software", "Item", "API operation", "Test case", "Risk"], rows),
        "## Risk controls\n",
        table(["Risk", "Software item", "Control", "Test case"],
              [[r["id"], r["software_item"], c["requirement"],
                joined(t["id"] for t in tests if c["requirement"] in t["verifies"])]
               for r in risks for c in r["controls"]]),
        "## Test cases\n",
        "The tests in `tests/system/` execute each automated test case on the demonstration in "
        "`cuffnote/`. The report of each pull request shows the results.\n",
        table(["ID", "Title", "Method", "Expected result"],
              [[t["id"], t["title"], t["method"].capitalize(), t["expected"]] for t in tests]),
    )
    diagram = ["```mermaid", "flowchart LR"]
    diagram += [f'  {i["id"]}["{i["name"]}<br/>{i["id"]}, class {i["safety_class"]}"]'
                for i in items]
    diagram += [f'  {i["id"]} --> {link["to"]}' for i in items
                for link in i.get("interfaces", [])]
    diagram += ["```", ""]
    names = {i["id"]: i["name"] for i in items}
    architecture = page(
        "Software architecture",
        f"This page divides {policy['product']} into software items (IEC 62304, clause 5.3). "
        "An arrow points from the item that sends a request or data to the item that receives it.",
        "## Overview\n",
        "\n".join(diagram),
        "## Software items\n",
        table(["ID", "Name", "Purpose", "Class", "Requirements", "SOUP"],
              [[i["id"], i["name"], i["purpose"], i["safety_class"], joined(i["implements"]),
                joined(i.get("soup", []))] for i in items]),
        "## Interfaces\n",
        table(["From", "To", "Description"],
              [[i["name"], names[link["to"]], link["description"]]
               for i in items for link in i.get("interfaces", [])]),
        "## Source files\n",
        "The files are a demonstration with data in memory. The patient app is a web page, and the clinician portal has no screen.\n",
        table(["Item", "Files"],
              [[i["name"], ", ".join(f"`{path}`" for path in i["source"])] for i in items]),
        "## Segregation for risk control\n",
        table(["Item", "Segregation"],
              [[i["name"], i["segregation"]] for i in items if "segregation" in i]),
        "## SOUP\n",
        "SOUP is software of unknown provenance. The products are real, but their selection is "
        "an example. Nobody has evaluated their published anomaly lists (clause 7.1.3).\n",
        table(["ID", "Name", "Manufacturer", "Version", "Requirements", "Environment"],
              [[s["id"], s["name"], s["manufacturer"], s["version"], s["requirements"],
                s["environment"]] for s in soup]),
    )
    return {"srs.md": srs, "risks.md": risk_page, "traceability.md": trace,
            "architecture.md": architecture}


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
