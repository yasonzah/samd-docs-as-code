# Change control and release evidence

This page describes how a changed software requirement moves through the repository, and which evidence each version leaves (IEC 62304, clauses 5.8, 6.2, and 8.2).

## Steps of a change

1. List the affected records: `python scripts/impact.py show SRS-008`.
2. Add a change request to `data/change-requests.yaml`. The file `templates/change-requests.yaml` contains an empty entry.
3. Decide for each affected record: `updated` or `no_change`, with a reason.
4. Change the requirement and the records, run `make render`, and open a pull request.
5. The workflow compares the pull request with its target branch. A reviewer reads the impact report in the workflow summary.
6. The merge into `main` records the approval.

## Affected records

`scripts/impact.py` finds these records for a requirement:

| Record | Link |
| --- | --- |
| System requirement | The requirement traces to it. |
| Risk | The requirement controls it. |
| Software item with its source files | It implements the requirement, or it contributes to a risk that the requirement controls. |
| API operation | It names the requirement in `x-requirements`. |
| Test case with its test functions | It verifies the requirement. |
| Reference question | Its answer cites the requirement. |
| Development plan and risk management plan | The text names the requirement. |

## Checks of a pull request

| Message | Meaning |
| --- | --- |
| `[change]` | A requirement changed without a new change request, or a request names a requirement that did not change. |
| `[impact]` | An affected record has no decision, or the decision does not match the files. |
| `[stale]` | An affected record still contains a value that the requirement no longer has, such as "5 minutes" or `minutes=5`. |

A test case with the decision `updated` needs a changed test function. A new title alone is not enough.

## Release evidence

Each workflow run creates the artifact `release-evidence`. On a local computer, run `make release`.

| Content | File |
| --- | --- |
| Version, commit, workflow run, and open points | `README.md` and `manifest.json` |
| Test results | `test-results.xml` and `trace-report.md` |
| Traceability | `traceability-matrix.md` and `evidence-chains.json` |
| Software bill of materials (SBOM) in CycloneDX format | `sbom.cdx.json` |
| Changes and their impact | `change-requests.yaml` and `impact-report.md` |
| Proposed gaps and decisions | `findings.yaml` |
| Hash of each file | `SHA256SUMS` |

The list of open points contains undecided and accepted [findings](evidence-checker.md), open GitHub issues, and differences between the SOUP list and the SBOM. The package does not approve a release. A person makes this decision.

## Limits of change control

- The check starts from a changed software requirement. A change of code, a risk, or SOUP alone needs no change request here.
- The script finds linked records only. If a link is missing, the record is missing in the report.
- The search for old values covers numbers with a unit. It does not find a value that is written as a word or calculated.
- The script checks that a reason exists. A reviewer checks that it is correct.
- The SBOM contains the Python packages of the demonstration. It does not contain the operating system or the documentation tools.
- GitHub deletes the artifact of a workflow run after 90 days. A real manufacturer archives the package of each release.
