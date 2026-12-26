# Agent evaluation

This page reports one run of a language model with the [MCP server](mcp-server.md). The run answers two questions: does the agent reply correctly, and does it refuse if the documents contain no answer?

## Result

| Questions | Number | Correct |
| --- | --- | --- |
| Reference questions with an answer | 22 | 22 answers match the reference answer and cite a correct source |
| Questions on a subject that is not documented, such as the price | 10 | 10 refusals |
| Questions on a documented subject with a missing detail, such as the interval of the heartbeat | 12 | 12 refusals |

The agent called `check_answer` for each of the 44 questions before it replied.

## What the result shows

- The model made the decision to refuse, not the quote check. In 8 of the 22 refusals, the agent added related facts with exact quotes, so the verdict was `supported`. The verdict alone does not show that a question has an answer.
- `check_answer` rejected no statement in this run. The run does not show how the agent reacts to a rejected statement. Only the automated tests cover this case.

## Method

The run used Claude Sonnet on 2026-12-26 and the documents of commit `8d3260f`. Four agents received 11 questions each, in mixed order. They did not know that some questions have no answer. Each agent received the instructions and tool descriptions of the server and called its tools through a command line program. Claude Code did not connect to the server directly.

Claude also compared each reply with the reference answer. No person has repeated this review. All replies are in `knowledge-base/agent-run.yaml`, and the questions without an answer are in `knowledge-base/no-answer.yaml`.

## Limits of the evaluation

- 44 questions in one run are a small sample. The result does not predict the error rate for other questions.
- The reference questions were also used to adjust the search, so new questions can be harder.
- There was no comparison run without the server instructions or without `check_answer`. The run does not show how much each of them contributes.
- The result applies to one model. A smaller model can behave differently.
- The workflow does not repeat the run, because it has no access to a model. A change to the documents or the server makes the result out of date.
