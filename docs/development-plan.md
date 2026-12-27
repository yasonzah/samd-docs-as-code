# Software development plan

This plan covers the development of CuffNote (IEC 62304:2006+A1:2015, clause 5.1). CuffNote is fictional, so the plan describes activities that nobody has carried out, except for the documentation checks and the demonstration in this repository. The demonstration in `cuffnote/` shows the behavior of the software items with data in memory.

## Processes and deliverables

Development follows a V-model with short iterations. Each iteration adds a set of requirements and repeats the activities for them.

| Activity | Deliverable | State |
| --- | --- | --- |
| Requirements analysis | [Software requirements specification](generated/srs.md) | Draft |
| Architectural design | [Software architecture](generated/architecture.md) | Draft |
| Detailed design | Detailed design for each software unit | Not started |
| Implementation | Source code and unit test records | Demonstration only |
| Integration | Integration test records | Not started |
| System testing | System test records | Automated test cases run on the demonstration |
| Release | [Release evidence](change-control.md#release-evidence) with version, commit, SBOM, test results, and open points | Created for each workflow run. No version is released. |

The [traceability matrix](generated/traceability.md) links system requirements, software requirements, system tests, and risk controls.

Anomalies are recorded as issues in GitHub. Each issue states the affected version, the effect on safety, and the decision. A change request in `data/change-requests.yaml` covers each change of a software requirement. It states a decision for each affected record.

## Plan updates

The plan changes in the same pull request as the activity that it describes. The author checks the plan at the start of each iteration.

## References to system design

The system requirements are in the [software requirements specification](generated/srs.md). The intended purpose and the classification are on the [overview page](index.md).

## Standards, methods, and tools

| Subject | Choice |
| --- | --- |
| Software life cycle | IEC 62304:2006+A1:2015 |
| Risk management | ISO 14971:2019 |
| API description | OpenAPI 3.1, checked with Redocly |
| Records | YAML, checked with JSON Schema and `scripts/samd.py` |
| Language | Vale with the rules in `styles/` |
| System tests | pytest and Playwright, linked to the test cases with `scripts/trace_results.py` |
| Website | MkDocs |

## Integration

Items are integrated in the order of their dependencies: access control, flagging service, reading service, clinician portal, and patient app. Each step adds one item. The integration tests of earlier items are repeated after each step. SOUP is integrated with the item that uses it.

## Verification

| Deliverable | Method | Acceptance criterion |
| --- | --- | --- |
| Requirements | Automated checks and review | All checks pass and the reviewer approves the pull request. |
| Architecture | Automated checks and review | Each requirement belongs to an item, and the reviewer confirms the interfaces. |
| Detailed design | Review | The reviewer confirms that the design implements the architecture. |
| Software units | Unit tests and code review | All unit tests pass and the reviewer approves the pull request. |
| Integrated items | Integration tests | All interface tests pass. |
| Software system | Test cases in the [traceability matrix](generated/traceability.md) | Each test case passes, or the risk of the failure is evaluated and accepted. |

## Risk management

The [risk table](generated/risks.md) is updated when a requirement, a software item, or a SOUP version changes. Each risk names the software item that contributes to it. Each control is a software requirement with a test case.

Published anomaly lists of SOUP are evaluated before each release and before each SOUP update.

## Documentation

| Document | Purpose | Source |
| --- | --- | --- |
| Development plan | Defines the activities | `docs/development-plan.md` |
| Requirements | Define the behavior | `data/system-requirements.yaml`, `data/software-requirements.yaml` |
| Architecture | Defines items, interfaces, and SOUP | `data/software-items.yaml`, `data/soup.yaml` |
| Risk table | Records risks and controls | `data/risks.yaml` |
| Test cases | Define the system tests | `data/test-cases.yaml`, `tests/system/` |
| Test report | Records the results for each requirement and risk control | Workflow artifact `test-report` |
| Change requests | Record the reason and the impact of a change | `data/change-requests.yaml` |
| Release evidence | Collects the evidence for one version | Workflow artifact `release-evidence` |

The author changes a document in a branch. A second person reviews it in a pull request. The merge into `main` records the approval.

## Configuration management

All records, pages, scripts, and tool settings are configuration items in one Git repository. A commit identifies the state of all items. A release is a Git tag. The SOUP list names the exact version of each product. The development lead is responsible for the repository.

## Supporting items

The tools that can affect the documents are controlled too. `requirements.txt`, `package-lock.json`, and the workflow in `.github/workflows/` define their versions.

## Control before verification

An item is committed to a branch before it is verified. The checks and the review therefore apply to an identified version.

## Common software defects

| Defect | Relevance | Prevention |
| --- | --- | --- |
| Mixed units | A value in kPa looks like a low value in mmHg. | SRS-003 and the `unit` field in the API |
| Missing value treated as a number | An empty limit creates no flag. | SRS-007 |
| Time zone errors | Readings appear in the wrong order. | Time values with an offset in the API |
| Lost messages between processes | A stored reading is never compared with the limit. | One transaction for the reading and its queue entry, SRS-008, and SRS-013 |
| Missing access check | A caller reads data of another patient. | SRS-009 and one item for all access decisions |
