# CuffNote documentation

CuffNote is a fictional medical device. This site is a training project that shows how to manage medical device documentation as code. Do not use it for patient care or as evidence of conformity.

## A requirement change in 2 minutes

<video controls preload="none" playsinline poster="images/change-control-video.jpg" style="width: 100%" aria-label="Video about a requirement change, with text on the screen and no sound">
  <source src="videos/change-control.mp4" type="video/mp4">
</video>

The video has text on the screen and no sound. It shows how the change of SRS-008 from 5 to 2 minutes moves through the repository:

1. `scripts/impact.py` lists nine affected records.
2. [Pull request 15](https://github.com/yasonzah/samd-docs-as-code/pull/15) changes the requirement only. All 44 tests pass, but the change control fails, and the rule for `main` blocks the merge.
3. [Pull request 16](https://github.com/yasonzah/samd-docs-as-code/pull/16) contains a decision for each affected record. The check passes.
4. The workflow collects the release evidence. A person decides about the release.

The page [Change control](change-control.md) describes the steps and the limits.

## Intended purpose

CuffNote collects blood pressure readings that adults with diagnosed hypertension take at home. It shows the readings to the assigned clinician and flags those that reach the limit set for the patient. The clinician uses this information to decide on therapy. CuffNote is not intended for emergencies or for continuous monitoring.

## Classification

| Scheme | Class | Reason |
| --- | --- | --- |
| Software safety class (IEC 62304:2006+A1:2015, clause 4.3) | C, provisional | A missing flag can delay therapy and contribute to a stroke. Class C also applies until the manufacturer assigns a class. |
| Medical device class (Regulation (EU) 2017/745, Annex VIII, Rule 11) | IIa, provisional | The information drives clinical management of a serious condition (MDCG 2019-11 classification table). |

## Documents

| Document | Standard |
| --- | --- |
| [Software development plan](development-plan.md) | IEC 62304, clause 5.1 |
| [Software requirements specification](generated/srs.md) | IEC 62304, clause 5.2 |
| [Software architecture](generated/architecture.md) | IEC 62304, clause 5.3 |
| [Risk management plan](risk-management-plan.md) | ISO 14971, clause 4.4 |
| [Risk table](generated/risks.md) | ISO 14971, clauses 5 to 7 |
| [Traceability matrix](generated/traceability.md) | IEC 62304, clauses 5.1.1 and 7.3.3 |
| [API reference](api/index.md) | None |
| [Automated checks](checks.md) | None |
| [Change control and release evidence](change-control.md) | IEC 62304, clauses 5.8, 6.2, and 8.2 |
| [Evidence checker](evidence-checker.md) | None |
| [Knowledge base](knowledge-base.md) | None |
| [MCP server](mcp-server.md) | None |
| [Agent evaluation](agent-evaluation.md) | None |
| [Comparison with plain RAG](rag-comparison.md) | None |
