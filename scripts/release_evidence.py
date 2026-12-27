"""Collect the evidence for one version of CuffNote in one folder.

Usage:
  python scripts/release_evidence.py build/release-evidence

The script reads these files. `make release` creates them.
  build/junit.xml, build/trace-report.md, build/evidence.json   Test results and traceability
  build/sbom.json                                               SBOM of the demonstration
  build/impact-report.md and .json                              Optional: change impact report
  build/issues.json                                             Optional: open issues from GitHub

The package records facts. It does not approve a release.
"""
import datetime
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import kb
import samd
import trace_results as trace
from samd import ROOT

BUILD = ROOT / "build"
REQUIRED = ["junit.xml", "trace-report.md", "evidence.json", "sbom.json"]
COPIES = {
    "build/junit.xml": "test-results.xml",
    "build/trace-report.md": "trace-report.md",
    "build/evidence.json": "evidence-chains.json",
    "build/sbom.json": "sbom.cdx.json",
    "build/impact-report.md": "impact-report.md",
    "docs/generated/traceability.md": "traceability-matrix.md",
    "docs/generated/risks.md": "risk-table.md",
    "data/change-requests.yaml": "change-requests.yaml",
    "evidence/findings.yaml": "findings.yaml",
}


def soup_points(soup, sbom):
    """Compare the SOUP list with the packages that the demonstration installs."""
    installed = {c["name"].lower(): c.get("version", "") for c in sbom.get("components", [])}
    listed = {s["name"].lower(): s for s in soup}
    points = []
    for name, record in listed.items():
        if name not in installed:
            points.append([record["id"], f"{record['name']} {record['version']} is in the SOUP list, "
                                         "but not in the demonstration."])
        elif installed[name] != record["version"]:
            points.append([record["id"], f"The SOUP list names {record['name']} {record['version']}, "
                                         f"but version {installed[name]} is installed."])
    missing = sorted(f"{name} {version}" for name, version in installed.items() if name not in listed)
    if missing:
        points.append(["SBOM", f"{len(missing)} installed packages are not in the SOUP list: "
                               f"{', '.join(missing)}."])
    return points


def open_points(data, findings, issues, sbom):
    """List everything that is not finished. An empty issue list differs from a missing one."""
    points = [[f["id"], f"{f['title']}. Decision: {f['decision']}."]
              for f in findings if f["decision"] in {"open", "accepted"}]
    points += [[t["id"], f"Manual test case without a recorded result: {t['title']}"]
               for t in data["test-cases"] if t["method"] == "manual"]
    points += soup_points(data["soup"], sbom)
    if issues is None:
        points.append(["GitHub", "The open issues were not read."])
    else:
        points += [[f"Issue {i['number']}", i["title"]] for i in issues if "pull_request" not in i]
    return points


def summary(manifest, points):
    tests = manifest["test_cases"]
    return "\n".join([
        f"# Release evidence: {manifest['product']} {manifest['version']}\n",
        "CuffNote is fictional. This package is an example and not evidence of conformity.\n",
        samd.table(["Item", "Value"], [
            ["Version", manifest["version"]],
            ["Commit", f"`{manifest['commit']}`"],
            ["Commit of the pull request", f"`{manifest['pull_request_commit'] or 'None'}`"],
            ["Created", manifest["created"]],
            ["Workflow run", manifest["workflow_run"] or "None (local computer)"],
            ["Test cases", f"{tests['passed']} passed, {tests['failed']} failed, "
                           f"{tests['not_executed']} not executed"],
            ["Tests", manifest["tests"]],
            ["Problems", len(manifest["problems"])],
            ["Change requests", ", ".join(manifest["change_requests"]) or "None"],
            ["Components in the SBOM", manifest["sbom_components"]],
            ["Open points", len(points)],
            ["Release decision", "Not made. A person decides."]]),
        *(["## Problems\n", *(f"- {p}" for p in manifest["problems"]), ""]
          if manifest["problems"] else []),
        "## Open points\n",
        samd.table(["Source", "Point"], points),
        "## Files\n",
        samd.table(["File", "Content"], [[name, text] for name, text in FILES if name in manifest["files"]]),
        "`SHA256SUMS` contains the hash of each file. To check them, run `sha256sum -c SHA256SUMS`.\n",
    ])


FILES = [
    ("manifest.json", "Version, commit, and results in machine-readable form"),
    ("test-results.xml", "Result of each test, in JUnit format"),
    ("trace-report.md", "Results for each risk control, requirement, and test case"),
    ("evidence-chains.json", "Path from each requirement to its risk, code, and tests"),
    ("traceability-matrix.md", "Links between all records"),
    ("risk-table.md", "Risks, controls, and residual risks"),
    ("change-requests.yaml", "Approved and proposed changes with their impact"),
    ("impact-report.md", "Impact of the requirements that this pull request changes"),
    ("findings.yaml", "Gaps that a language model proposed, with the decisions"),
    ("sbom.cdx.json", "Software bill of materials of the demonstration, in CycloneDX format"),
]


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    missing = [name for name in REQUIRED if not (BUILD / name).exists()]
    if missing:
        print(f"[release] Missing in build/: {', '.join(missing)}. Run: make release")
        return 1
    data = samd.load()
    errors = samd.validate(data)
    results = trace.read_junit(BUILD / "junit.xml")
    errors += trace.trace_errors(data, results)
    impact = BUILD / "impact-report.json"
    if impact.exists():
        errors += json.loads(impact.read_text("utf-8"))["problems"]
    sbom = json.loads((BUILD / "sbom.json").read_text("utf-8"))
    issues_file = BUILD / "issues.json"
    issues = json.loads(issues_file.read_text("utf-8")) if issues_file.exists() else None
    findings = samd.read_yaml(ROOT / "evidence" / "findings.yaml") or []
    points = open_points(data, findings, issues, sbom)

    output = Path(argv[1])
    output.mkdir(parents=True, exist_ok=True)
    copied = {target: ROOT / source for source, target in COPIES.items() if (ROOT / source).exists()}
    for name, _ in FILES:  # Files of an earlier run would otherwise look current.
        (output / name).unlink(missing_ok=True)
    for target, source in copied.items():
        shutil.copyfile(source, output / target)

    status = [trace.case_status(t, results) for t in data["test-cases"]]
    server, repo, run = (os.environ.get(f"GITHUB_{key}") for key in ("SERVER_URL", "REPOSITORY", "RUN_ID"))
    manifest = {
        "product": data["policy"]["product"],
        "version": data["policy"]["version"],
        # In a pull request, the workflow tests the merge of the branch with its target.
        "commit": kb.commit(),
        "pull_request_commit": os.environ.get("PR_HEAD_SHA") or None,
        "created": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "workflow_run": f"{server}/{repo}/actions/runs/{run}" if run else None,
        "test_cases": {"passed": status.count(trace.PASSED), "failed": status.count(trace.FAILED),
                       "not_executed": status.count(trace.OPEN)},
        "tests": len(results),
        "problems": errors,
        "change_requests": [r["id"] for r in samd.read_yaml(ROOT / "data/change-requests.yaml") or []],
        "sbom_components": len(sbom.get("components", [])),
        "open_points": [{"source": source, "point": point} for source, point in points],
        "files": sorted([*copied, "manifest.json"]),
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output / "README.md").write_text(summary(manifest, points), encoding="utf-8")
    names = sorted(["README.md", *manifest["files"]])
    (output / "SHA256SUMS").write_text("".join(
        f"{hashlib.sha256((output / name).read_bytes()).hexdigest()}  {name}\n" for name in names))
    print(f"{len(names) + 1} files written to {output}. Open points: {len(points)}")
    print("\n".join(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
