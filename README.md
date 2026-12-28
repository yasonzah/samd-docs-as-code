# SaMD documentation as code

[![Documentation](https://github.com/yasonzah/samd-docs-as-code/actions/workflows/docs.yml/badge.svg)](https://github.com/yasonzah/samd-docs-as-code/actions/workflows/docs.yml)

**[Open the documentation site](https://yasonzah.github.io/samd-docs-as-code/)**

This training project manages the documentation of a medical device as code. Requirements, risks, architecture, and test cases are YAML records. Each pull request checks them against rules based on IEC 62304 and ISO 14971, runs the test cases on a small demonstration of the software, and builds a website with the traceability matrix. After a merge, the workflow publishes the website. The same records become a knowledge base for AI assistants, and reference questions check its search. AI agents read it through an MCP server.

The device is CuffNote, a blood pressure diary that flags high readings for the clinician. CuffNote is fictional. Do not use this repository for patient care or as evidence of conformity.

## The problem

Medical device teams often keep requirements, risks, and tests in separate documents and link them by hand. A link breaks when one document changes, and the gap appears in an audit. Here a broken link fails the build.

For example, this is the output after someone deletes a test case and raises a residual risk:

```text
[risk] RISK-001 residual risk is unacceptable
[coverage] SRS-005 has no test case
```

## How it works

```mermaid
flowchart LR
  data["YAML records<br/>data/"] --> check["Checks<br/>scripts/samd.py"]
  api["API description<br/>openapi/"] --> check
  plans["Plans<br/>docs/"] --> check
  check --> trace["Traceability of results<br/>scripts/trace_results.py"]
  code["Demonstration<br/>cuffnote/"] --> tests["Test cases<br/>tests/system/"]
  tests --> trace
  check --> pages["Generated pages<br/>docs/generated/"]
  pages --> vale["Language rules<br/>Vale"]
  plans --> vale
  vale --> site["Website<br/>MkDocs and GitHub Pages"]
  check --> kb["Knowledge base<br/>scripts/kb.py"]
  questions["Reference questions<br/>knowledge-base/"] --> search["Search check"]
  kb --> search
  kb --> server["MCP server<br/>scripts/mcp_server.py"]
  server --> agent["AI agent"]
```

![Traceability matrix that links system requirements, software requirements, software items, API operations, test cases, and risks](docs/images/traceability.png)

## What to look at

| Topic | File | Standard |
| --- | --- | --- |
| Software development plan | [development-plan.md](docs/development-plan.md) | IEC 62304, 5.1 |
| Software requirements specification | [srs.md](docs/generated/srs.md) | IEC 62304, 5.2 |
| Software architecture and SOUP | [architecture.md](docs/generated/architecture.md) | IEC 62304, 5.3 |
| Risk management plan | [risk-management-plan.md](docs/risk-management-plan.md) | ISO 14971, 4.4 |
| Risk table | [risks.md](docs/generated/risks.md) | ISO 14971, 5 to 7 |
| Demonstration of the software | [`cuffnote/`](cuffnote) | IEC 62304, 5.5 |
| Executed test cases | [`tests/system/`](tests/system) | IEC 62304, 5.7 |
| Traceability matrix | [traceability.md](docs/generated/traceability.md) | IEC 62304, 5.1.1 and 7.3.3 |
| API description | [`openapi.yaml`](openapi/openapi.yaml) | OpenAPI 3.1 |
| Change control and release evidence | [change-control.md](docs/change-control.md) | IEC 62304, 5.8, 6.2, and 8.2 |
| Evidence checker with an AI module | [evidence-checker.md](docs/evidence-checker.md) | ISO 14971, 7.2 |
| List of automated checks | [checks.md](docs/checks.md) | Both |
| Knowledge base and search check | [knowledge-base.md](docs/knowledge-base.md) | None |
| MCP server for AI agents | [MCP server page](docs/mcp-server.md) | None |
| Evaluation with a language model | [agent-evaluation.md](docs/agent-evaluation.md) | None |
| Comparison of the agent with plain RAG | [rag-comparison.md](docs/rag-comparison.md) | None |

![Software architecture page with a diagram of five software items](docs/images/architecture.png)

## A failed and a successful workflow

[Pull request 7](https://github.com/yasonzah/samd-docs-as-code/pull/7) contains two deliberate defects and their correction.

| Change | Tests | Traceability | Workflow |
| --- | --- | --- | --- |
| First version | Passed | Passed | [Successful](https://github.com/yasonzah/samd-docs-as-code/actions/runs/51986319017) |
| `>=` becomes `>` in the comparison with the limit | 5 failed | Failed | [Failed](https://github.com/yasonzah/samd-docs-as-code/actions/runs/51986471763) |
| The code is correct again, but the tests of TC-012 are deleted | Passed | Failed | [Failed](https://github.com/yasonzah/samd-docs-as-code/actions/runs/51986620823) |
| The tests are back | Passed | Passed | [Successful](https://github.com/yasonzah/samd-docs-as-code/pull/7/checks) |

The third row is the reason for the traceability check. All remaining tests pass, but a control for a possible stroke is no longer tested:

```text
[trace] TC-012 has no executed test. Affected: SRS-013, RISK-001
```

To repeat the demonstration, change `>=` to `>` in `cuffnote/flagging.py` and run `make test`.

## A change of a requirement

[![Video: one requirement changes, what else changes with it?](docs/images/change-control-video.jpg)](https://yasonzah.github.io/samd-docs-as-code/#a-requirement-change-in-2-minutes)

The [video on the documentation site](https://yasonzah.github.io/samd-docs-as-code/#a-requirement-change-in-2-minutes) shows this change in 2 minutes, without sound.

The clinician sees a warning if the flagging service stops. A change request shortens the detection time in SRS-008 from 5 to 2 minutes. Two pull requests show the same change:

| Pull request | Content | Tests of CuffNote | Change control |
| --- | --- | --- | --- |
| [Incomplete](https://github.com/yasonzah/samd-docs-as-code/pull/15) | Only the requirement changes | 44 passed | Failed |
| [Complete](https://github.com/yasonzah/samd-docs-as-code/pull/16) | The code, the API description, the test, and the reference answer change too, and each affected record has a decision | 44 passed | Passed |

In the first pull request, the code and its test agree on the old value, so all tests pass. The change control finds the difference:

```text
[impact] CR-001 has no decision for TC-008, which depends on SRS-008
[stale] ITEM-005 still contains the old value of SRS-008: 5 minutes
```

Each workflow run also collects the [release evidence](docs/change-control.md#release-evidence): version, commit, SBOM, test results, traceability, and open points.

## Entry screen

![Entry screen with an error message for a systolic value of 49, and with the emergency statement after a reading of 185/95](docs/images/entry-screen.png)

The tests open this screen in Chromium. TC-010 checks in four window sizes that the statement at the top is visible without scrolling. TC-011 checks that a high reading blocks the screen until the patient confirms the statement, even after a reload or without a connection.

To try the screen, run `make demo` and open the address that it prints.

## Design decisions

- **Records instead of tables.** A YAML entry has a stable ID and a schema, so a script can check it and a reviewer sees a small diff.
- **Generated pages in the repository.** A pull request shows the effect of a change on the documents. A check fails if the pages are out of date.
- **Results instead of promises.** The traceability of the results comes from the tests that ran. A failed, skipped, or deleted test fails the build, and the message names the affected risk.
- **Tests for the checks.** Each test breaks one valid record and expects an error, so a check that stops working is noticed.
- **A decision for each affected record.** A changed requirement needs a reason for each linked risk, item, and test. Passed tests alone do not show that the documents agree.
- **The model proposes, a person decides.** A finding needs exact quotes, and it stays open until a person decides.
- **Records as chunks.** Each record becomes one chunk with its links to requirements, risks, and tests, so an AI assistant can cite an exact source.
- **Search check without an API key.** The embedding model runs in the workflow, so each pull request can run the check at no cost.
- **Proof before an answer.** Search scores do not show whether the documents answer a question. The MCP server therefore checks an exact quote for each statement, and tells the agent to refuse if there is none.
- **MkDocs with few plugins.** Material for MkDocs receives critical fixes until May 2027. The same configuration builds with its successor, Zensical.

## Limits

- The checks prove that the records are complete and consistent. They do not prove that a requirement or a risk estimate is correct.
- `cuffnote/` is a demonstration with data in memory. It has no database and no identity provider. The entry screen is a web page in place of the React Native app from the SOUP list, and the clinician portal has no screen. The browser tests use the window sizes of phones, but no real phone.
- The search check covers finding the source. The MCP server checks quotes. No workflow runs a language model. In [one manual run](docs/agent-evaluation.md), Claude Sonnet answered 22 of 22 questions correctly and refused 22 of 22 questions without an answer. In a [comparison on 40 new questions](docs/rag-comparison.md), the agent answered 40 correctly and plain RAG 31. These samples are too small to predict an error rate.
- The safety class (C) and the MDR class (IIa) are provisional.
- The repository covers a part of IEC 62304 and ISO 14971. Detailed design, maintenance, and problem resolution records are missing. The release evidence is an example, and no version is released.

## Local use

You need Python 3.12 or later, Node.js 22 or later, and [Vale](https://vale.sh) 3.

1. Run `make install`.
2. Edit a file in `data/`. The files in `templates/` contain empty entries with comments.
3. Run `make render` to update the generated pages.
4. Run `make test` to run the test cases and write `build/trace-report.md`. To use an installed Chromium, set `CUFFNOTE_BROWSER` to its path.
5. Run `make impact` to check a changed requirement against `origin/main`, and `make release` to collect the release evidence.
6. Run `make all` to run the checks, build the knowledge base in `build/`, and build the site in `site/`.

To try the search, run `python scripts/kb.py search "Can I submit values in kPa?"`. The first run downloads an embedding model of 80 MB.

To connect an AI agent, see [MCP server](docs/mcp-server.md). Claude Code finds the server in `.mcp.json`.

## Structure

| Path | Content |
| --- | --- |
| `data/` | Requirements, risks, change requests, test cases, software items, SOUP, and project policy |
| `evidence/` | Findings with their decisions, and public legal text |
| `templates/` | Empty records and plans with guidance |
| `schemas/` | JSON Schema for each record type |
| `openapi/` | API description |
| `cuffnote/` | Demonstration of the software, one module for each software item |
| `docs/` | Website pages. The script writes `docs/generated/`. |
| `styles/` | Vale rules |
| `scripts/samd.py` | Checks and page generator |
| `scripts/trace_results.py` | Traceability from test results to requirements and risks |
| `scripts/impact.py` | Records that a changed requirement affects, and the check of the change request |
| `scripts/evidence.py` | Evidence chains, and gap findings of a language model |
| `scripts/release_evidence.py` | Package with the evidence for one version |
| `scripts/kb.py` | Knowledge base, search, and search check |
| `scripts/mcp_server.py` | MCP server for AI agents |
| `knowledge-base/` | Reference questions and answers, questions without an answer, and the recorded runs with a language model |
| `tests/` | Tests of the checks. `tests/system/` contains the test cases of CuffNote. |

## Standards

The records follow IEC 62304:2006+A1:2015 and ISO 14971:2019. The repository cites clause numbers and does not reproduce the text of the standards.

## License

This project is available under the [MIT License](LICENSE).
