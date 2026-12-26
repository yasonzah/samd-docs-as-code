# Knowledge base

The knowledge base prepares this documentation for AI assistants that use retrieval-augmented generation (RAG). Such an assistant first searches for relevant text and then writes an answer from it. `scripts/kb.py` builds the text chunks and checks the search.

## Chunks

A chunk is a piece of text that the search returns as a whole. The script writes one JSON object per line to `chunks.jsonl`. The workflow stores the file as the artifact `knowledge-base`.

| Source | One chunk for each |
| --- | --- |
| `data/*.yaml` | Requirement, risk, software item, SOUP product, and test case |
| `openapi/openapi.yaml` | API operation, with its request fields and responses |
| `docs/*.md` | Section |
| `data/policy.yaml` | Severity scale, probability scale, and acceptability matrix |

The chunks do not come from the generated tables. A table row has no meaning without its header, and one table contains many answers.

| Field | Content |
| --- | --- |
| `id` | Stable identifier, such as `SRS-007` or `API-setLimit` |
| `type`, `title`, `text` | Kind of chunk, heading, and searchable text |
| `source`, `page` | File in the repository and address on this site |
| `clause` | Clause of the standard that a plan section covers |
| `links` | Related requirements, risks, software items, SOUP, and test cases |
| `hash` | Changes only if the content of the chunk changes |
| `version` | Git commit of the documents |

## Search

The search combines two rankings with reciprocal rank fusion:

- BM25 compares words. It finds identifiers and exact values.
- Vectors compare meaning. The model all-MiniLM-L6-v2 calculates them on the local machine.

Users do not know the terms of the documents. The search therefore replaces words with the preferred terms from the Vale rule in `styles/SaMD/Terms.yml`. It also reads "the product" as CuffNote.

## Quality check

`knowledge-base/questions.yaml` contains questions from developers, support staff, and auditors. Each question has a reference answer, the chunks that contain the answer, and facts from it.

| Check | It fails if |
| --- | --- |
| Reference answer | A fact, such as a limit of 135 mmHg, is no longer in the source |
| Search | No correct source is in the first five results |

The workflow summary shows the place of the correct source for each question. It compares BM25, vectors, and the combined search.

## Limits of the knowledge base

- The check covers the search. It does not check an answer that a language model writes.
- The search returns five chunks for each question, even if the documents contain no answer. The scores do not separate these cases reliably, so the assistant that uses the chunks decides when to refuse. The [MCP server](mcp-server.md) helps with this decision.
- The questions were also used to adjust the search. The result shows that a change breaks nothing, but it does not predict the quality for new questions.
- The vectors cover the first 256 tokens of a chunk. BM25 covers the full text.
