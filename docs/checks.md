# Automated checks

Each pull request runs these checks. A failed check fails the workflow.

| Check | What it catches | Related clause |
| --- | --- | --- |
| Record structure | Missing fields, unknown fields, and requirements without "shall" | IEC 62304, 5.2.2 |
| Identifiers | Duplicate identifiers and placeholder text | IEC 62304, 5.2.6 |
| Coverage | Requirements without a source or without a test case | IEC 62304, 5.1.1 and 5.2.6 |
| Risk evaluation | Unacceptable residual risk | ISO 14971, 7.3 |
| Risk control | Risks without controls, and unacceptable risks that rely only on information for safety | ISO 14971, 7.1 |
| Safety class | Serious harm in the risk table while the software safety class is below C | IEC 62304, 4.3 |
| Architecture | Requirements without a software item, unused SOUP, and links to unknown items | IEC 62304, 5.3.1 and 5.3.6 |
| Item class | Items above the system class, lower classes without a segregation rationale, and serious harm from an item below class C | IEC 62304, 4.3 and 5.3.5 |
| SOUP version | A version range in place of an exact version | IEC 62304, 8.1.2 |
| Development plan | Missing or empty sections and placeholder text | IEC 62304, 5.1.1 to 5.1.12 |
| Risk management plan | Missing or empty sections and placeholder text | ISO 14971, 4.4 |
| API links | API operations without a software requirement | Project rule |
| OpenAPI | Errors in the API description | Project rule |
| Source files | Files in `cuffnote/` without a software item, and items that name a missing file | Project rule |
| Test cases | Behavior of the demonstration that differs from the expected result or from the API description | IEC 62304, 5.7.1 |
| Test results | Automated test cases without an executed test, tests without a test case, and failed or skipped tests | IEC 62304, 5.7.4, and ISO 14971, 7.2 |
| Evidence chains | Risk controls without a passed test, with the path from the requirement to the result | ISO 14971, 7.2 |
| [Change control](change-control.md) | Changed requirements without a change request, affected records without a decision, and old values in linked records | IEC 62304, 6.2 and 8.2 |
| [Findings](evidence-checker.md) | Proposed gaps without an exact quote, and decisions without a name and a reason | Project rule |
| Version | A risk management plan for another version | Project rule |
| Generated pages | Pages that do not match the records | Project rule |
| Language | Vague words, wrong modal verbs, inconsistent terms, and spelling | Project rule |
| Site | Broken links between pages | Project rule |
| Reference answers | Answers in the [knowledge base](knowledge-base.md) that no longer match the documents | Project rule |
| Search | Reference questions that no longer find the correct source | Project rule |
| Agent answers | An [MCP server](mcp-server.md) that accepts a statement without an exact quote from the documents | Project rule |

## Path from a risk to a test result

The records link each risk to its controls, each control to its test cases, and each requirement to a software item with its source files. The last link is in the test code. A marker names the test case that the test executes:

```python
@pytest.mark.tc("TC-007")
def test_default_limits(system, systolic, diastolic, flags):
```

Pytest writes the marker and the outcome to a report in JUnit format. `scripts/trace_results.py` compares this report with the records. It then writes a table of the risk controls with their test results to the workflow summary. The table comes from the tests that ran, so a deleted or skipped test cannot count as passed.

A test case with the method "manual" states why no automated test exists. It appears as "Not executed" and does not fail the check.

## Limits of the checks

The checks prove that records are complete and consistent. They do not prove that a requirement is correct, or that a risk estimate is realistic. A passed test applies to the demonstration in `cuffnote/`, which has no database and no identity provider. The time in the tests is simulated. The browser tests run in Chromium with the window sizes of phones, but not on a real phone. A qualified person reviews the content.

The safety class check is stricter than the standard. IEC 62304 permits a lower class if risk control measures outside the software reduce the risk.
