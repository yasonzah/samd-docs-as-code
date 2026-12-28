# Risk management plan

This plan covers risk management for CuffNote (ISO 14971:2019, clause 4.4). CuffNote is fictional, so nobody has carried out the reviews and the data collection that the plan describes. The automated tests run only on a demonstration. The team roles are examples.

## Scope

The plan covers version 0.2 of CuffNote: the patient app, the services, and the clinician portal. Blood pressure monitors are outside the scope, but wrong values from a monitor are analyzed as foreseeable input. The [overview page](index.md) states the intended purpose.

| Life cycle phase | Risk management activity |
| --- | --- |
| Requirements and architecture | Risk analysis, risk evaluation, and choice of controls |
| Implementation and test | Verification of controls |
| Release | Evaluation of the overall residual risk and risk management review |
| Use, maintenance, and retirement | Collection and review of information, and update of the risk table |

## Responsibilities and authorities

| Role | Responsibility | Authority |
| --- | --- | --- |
| Risk manager | Maintains this plan and the [risk table](generated/risks.md) | Approves the estimates and stops a release if an activity is incomplete |
| Clinical expert | Estimates severity and the probability of harm | Confirms that the benefit outweighs the overall residual risk |
| Development lead | Identifies software causes and implements controls | Approves the technical feasibility of controls |
| Head of the manufacturer | Defines the policy for acceptable risk | Accepts the overall residual risk |

The person who estimates a risk does not approve the same estimate.

## Review of activities

The risk manager reviews the risk management file before each release. The review confirms that this plan was carried out, that the overall residual risk is acceptable, and that methods to collect production and post-production information exist (clause 9).

These events trigger an extra review:

- A change of the intended purpose, a software item, or a SOUP version.
- A complaint or an anomaly that reveals a new hazardous situation.
- A probability of harm that is higher than the estimate.

## Criteria for risk acceptability

The scales and the acceptability matrix are in the [risk table](generated/risks.md). `data/policy.yaml` is their source. The automated checks fail if a residual risk exceeds the limit.

| Severity | Highest acceptable probability | Reason |
| --- | --- | --- |
| S1 | P5 | Discomfort is temporary and also occurs with a paper diary. |
| S2 | P3 | The injury heals without medical intervention, but regular occurrence shows a defect in the design. |
| S3 | P2 | The injury needs medical intervention. An unlikely occurrence is acceptable because the injury is not permanent. |
| S4 and S5 | P1 | The patient can lose health permanently or die. Only a risk that is not expected to occur is acceptable. |

These rules also apply:

- Severity describes the worst credible outcome of the stated harm. A stroke can be fatal, so it is S5. A hip fracture can permanently reduce mobility, so it is S4.
- Each risk has at least one control, even if the initial risk is acceptable. Risks are reduced as far as possible without an adverse effect on the benefit-risk ratio (Regulation (EU) 2017/745, Annex I, section 2).
- Controls follow the priority order of clause 7.1: inherently safe design, protective measures, and information for safety. Information alone does not make an unacceptable risk acceptable.
- For a software cause, the initial estimate assumes that the software failure occurs. The probability then covers only the events between the failure and the harm.
- If the probability of harm cannot be estimated, the risk table records P5 until data support a lower value.
- An unacceptable residual risk blocks the release. The project does not use a benefit-risk analysis to accept a single risk.

## Overall residual risk

The team evaluates all residual risks together before release (clause 8). The overall residual risk is acceptable if all of these conditions are met:

- Each single residual risk is acceptable.
- Risks that lead to the same harm are combined, and the combined probability stays within the limit for that severity.
- The clinical expert confirms in writing that the benefit of regular home readings outweighs the overall residual risk, compared with a paper diary.

Most risks in the current table lead to a stroke, so their combined probability is the main subject of this evaluation. The instructions for use disclose significant residual risks.

## Verification of risk controls

Each control is a software requirement with a test case. The [traceability matrix](generated/traceability.md) shows the links.

| Question | Method | Evidence |
| --- | --- | --- |
| Is the control implemented? | System test | Record of the passed test case |
| Is a technical control effective? | Fault injection, such as a stopped service, a wrong unit, or a missing limit | Record that the hazardous situation did not occur |
| Is a control that depends on the user effective? | Summative usability evaluation (IEC 62366-1) of SRS-008, SRS-010, and SRS-012 | Evaluation report |

After verification, the team checks whether a control creates a new risk. For example, frequent warnings can lead a clinician to ignore them.

## Production and post-production information

| Source | Review interval | Responsible |
| --- | --- | --- |
| Complaints and support requests | Each week | Risk manager |
| Rejected readings, late flags, and heartbeat gaps | Each month | Development lead |
| Published anomaly lists of SOUP | Each month and before each release | Development lead |
| Clinical literature and hypertension guidelines | Each year | Clinical expert |
| Safety notices for similar products | Each quarter | Risk manager |

The risk manager checks whether the information reveals an unknown hazard, or shows that an estimate or an acceptability criterion is no longer valid. In both cases the risk table changes in a pull request, and the team decides on action for products in use (clause 10). This process feeds the post-market surveillance system (Regulation (EU) 2017/745, Article 83).
