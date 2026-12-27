# Comparison with plain RAG

This page compares two ways to answer questions from this documentation with the same language model. The agent uses the [MCP server](mcp-server.md): it can search several times, follow links, and check its quotes. Plain retrieval-augmented generation (RAG) receives the first five search results and writes an answer from them, without a check.

## Result

| Kind of question | Number | Agent correct | Plain RAG correct |
| --- | --- | --- | --- |
| Direct: one document contains the answer | 10 | 10 | 9 |
| Connected: the answer needs several documents or a complete list | 10 | 10 | 2 |
| False premise: the question contradicts the documents | 8 | 8 | 8 |
| Missing detail: the correct reply is a refusal | 6 | 6 | 6 |
| General knowledge: the correct reply is a refusal | 6 | 6 | 6 |
| Total | 40 | 40 | 31 |

Plain RAG gave no wrong answer. In six of the nine other cases, it replied that it did not know, although the documents contain the answer. In three cases, it answered one part and stated that the rest was unknown.

## What the result shows

- The agent was better because it could continue the search. In all nine cases, the first five search results did not contain the full answer. The agent searched again, asked for one type of record, or followed links.
- More results alone do not close this gap. The agent usually asked for 8 to 20 results in place of five. With the original question, 10 or even 20 results contain the full answer in only two of the nine cases (X-012 and X-020).
- The run does not show a benefit of the quote check. `check_answer` rejected 3 of 90 statements. All three were true, but their quotes were too short, not exact, or without a number from the statement.
- One sentence in the prompt was enough for plain RAG to refuse: "If the context does not contain the answer, say that you do not know." Plain RAG invented nothing in 40 replies.
- The agent did not always follow the server instructions. For X-012, it replied after the verdict `not_supported` and did not check again. The reply was correct.
- The agent needed more work: 115 tool calls for 40 questions, and about three times as much time as plain RAG.

For example, X-013 asks which risk has only one control. The search returned sections about risk control in general and no risk record. Plain RAG replied that it did not know. The agent read the risk and its test case, and named RISK-005, SRS-007, and TC-007.

## Method

| Subject | Agent | Plain RAG |
| --- | --- | --- |
| Model | Claude Sonnet | Claude Sonnet |
| Documents | Commit `c73bcb6` | Commit `c73bcb6` |
| Search | Combined search, as often and with as many results as the agent wants | Combined search, once, five results |
| Refusal | Instructions of the server | One sentence in the prompt |
| Quote check | `check_answer` | None |

The 40 questions are new. They were committed before the run, and nothing was adjusted after it. Five agents and five plain RAG runs received the same groups of eight questions in mixed order. They did not know that some questions have no answer. The agents called the server through a command line program.

Claude wrote the questions and graded the replies against the reference answers. The replies had no label and were in random order, but their wording often shows which side wrote them. No person has repeated the review. The questions are in `knowledge-base/comparison-questions.yaml`, and all replies with their grades are in `knowledge-base/comparison-run.yaml`.

## Limits of the comparison

- 40 questions in one run are a small sample. The result does not predict an error rate.
- The share of connected questions decides the size of the difference. With direct questions only, both sides are almost equal.
- Both sides differ in more than the quote check, so the run does not measure the check alone. To do that, a third run needs the same agent without `check_answer`.
- Five results are the default of this project. Plain RAG with more results, or with a better search, can answer more of the connected questions.
- The result applies to one model. A smaller model can invent more, and the quote check can then matter more.
- Each run answered eight questions in one conversation. The prompt told the model to keep them apart.
- The replies do not cover later changes to the documents.
