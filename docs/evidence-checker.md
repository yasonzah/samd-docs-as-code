# Evidence checker

The evidence checker follows each risk control from the requirement to its test results. A language model can also propose gaps that fixed rules do not find. The model proposes, and a person decides.

## Two parts

| Part | Method | In the workflow |
| --- | --- | --- |
| Evidence chains | Python follows requirement, risk control, software item, test case, and test result. | Yes. A chain without a passed test fails the workflow. |
| Gap findings | Claude reads the records, the code, the tests, and public legal text. | Only the check of the stored findings. No workflow calls a model. |

`python scripts/evidence.py check build/junit.xml build/evidence.json` runs the first part and writes the chains to a file.

## Path of a finding

1. The model returns proposals. Each one has a statement, a suggestion, and exact quotes with their source.
2. The script rejects a proposal if a quote is not in the named source, or if a number or a record ID in the statement has no proof.
3. The other proposals go to `evidence/findings.yaml` with the decision `open`. The script cannot set another decision.
4. A person changes the decision to `accepted`, `rejected`, or `closed`, and adds a name, a date, and a reason. The merge records the approval.
5. Later pull requests check the quotes again. If a document changes, an open or accepted finding with an old quote fails the workflow.

Open and accepted findings appear in the [release evidence](change-control.md#release-evidence).

## Sources

The records and the demonstration are synthetic. The legal text comes from Annex I of Regulation (EU) 2017/745 in the version of 5 April 2017 and is in `evidence/regulations.yaml`. The file contains no text from IEC or ISO standards, because copyright protects them.

## Run a review

1. Install the client: `pip install -r requirements-ai.txt`.
2. Set an Anthropic API key in `ANTHROPIC_API_KEY`.
3. Run `python scripts/evidence.py review`.

To use another tool, send it the output of `python scripts/evidence.py prompt`, save the answer as JSON, and run `python scripts/evidence.py import answer.json "Name of the model"`.

## First review

The first six findings come from Claude Opus 5.6 on 2026-12-27. Claude worked in a Claude Code session, which also wrote the checker, and used the `import` command. The `review` command has not run against the real API. Its tests replace the API with a fixed answer.

The owner of the repository accepted all six findings on 2026-12-28. They stay in the list of open points until a change closes them.

## Limits of the checker

- An exact quote shows that the source contains the text. It does not show that the finding is correct.
- The model can miss a gap. An empty list does not show that the evidence is complete.
- One review is not a measurement of quality. Nobody has compared the findings with a review by an expert.
- The script checks that a decision has a name. It cannot check who wrote it. The history of the pull request shows this.
