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
| Generated pages | Pages that do not match the records | Project rule |
| Language | Vague words, wrong modal verbs, inconsistent terms, and spelling | Project rule |
| Site | Broken links between pages | Project rule |
| Reference answers | Answers in the [knowledge base](knowledge-base.md) that no longer match the documents | Project rule |
| Search | Reference questions that no longer find the correct source | Project rule |

## Limits of the checks

The checks prove that records are complete and consistent. They do not prove that a requirement is correct, that a risk estimate is realistic, or that a test has passed. A qualified person reviews the content.

The safety class check is stricter than the standard. IEC 62304 permits a lower class if risk control measures outside the software reduce the risk.
