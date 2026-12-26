# MCP server

The MCP server lets AI agents search and read this documentation. The Model Context Protocol (MCP) is an open standard that connects agents to tools and data. `scripts/mcp_server.py` runs on the local machine, uses the [knowledge base](knowledge-base.md), and only reads documents. It has no API key and calls no language model.

## Tools

| Tool | Result |
| --- | --- |
| `search_documents` | The closest documents for a question, and the words of the question that occur in no document |
| `get_document` | One document with its source, clause, and the titles of related records |
| `check_answer` | A verdict on each statement of a planned answer |

An agent can follow the links from a risk to its controls and from a control to its test cases.

## Refusal

The search always returns documents, even if none of them answers the question. An agent that trusts the results can invent an answer. The server therefore asks the agent to prove each statement before it answers. A proof is a document ID and an exact quote.

`check_answer` rejects a statement in these cases:

- The document does not exist.
- The quote is not in the document.
- The quote has fewer than three words.
- The statement contains a number or a record ID that is not in the quote.

| Verdict | Meaning | Next step for the agent |
| --- | --- | --- |
| `supported` | Each statement has proof | Answer and cite the documents |
| `not_supported` | Some statements have no proof | Correct them or leave them out |
| `refuse` | No statement has proof | Search again, or reply that the documentation does not answer the question |

For example, an agent states that the default limit is 140 mmHg and quotes `SRS-007`. This is the main part of the result:

```json
{
  "verdict": "refuse",
  "statements": [
    {
      "text": "The default limit is 140 mmHg systolic.",
      "document_id": "SRS-007",
      "supported": false,
      "problems": ["140 is in the statement but not in the quote."]
    }
  ]
}
```

## Connection

The server needs Python 3.12 or later. On macOS, the command `python` is often missing, and `python3` can be an older version. Run `python3 --version` to check it. If the version is older, use the command of a later version in step 1, such as `python3.13`.

1. Create a virtual environment in the repository: `python3 -m venv .venv`.
2. Activate it: `source .venv/bin/activate`. The command `python` now starts the Python of this environment.
3. Install the packages: `python -m pip install -r requirements.txt`. The server does not need Node.js or the browser that `make install` adds.
4. Download the embedding model of 80 MB: `python scripts/kb.py search "limit"`. Without this step, the first search of the agent downloads it.

For Claude Code, start `claude` in the repository, in the terminal where the environment is active. The file `.mcp.json` describes the server, and Claude Code asks for approval before it starts the server. The command `/mcp` shows if the server is connected. If the environment is not active, the connection fails.

To connect without an active environment, register the server once with full paths. Run this command in the repository:

```bash
claude mcp add --scope local cuffnote-docs -- "$PWD/.venv/bin/python" "$PWD/scripts/mcp_server.py"
```

Claude Code then uses this entry in place of `.mcp.json` when you start it in this repository. It can warn that the server is defined in two scopes. Ignore this warning, and do not remove the project entry, because that changes `.mcp.json`.

For another MCP client, use this configuration with the full path of the repository:

```json
{
  "mcpServers": {
    "cuffnote-docs": {
      "command": "/path/to/samd-docs-as-code/.venv/bin/python",
      "args": ["/path/to/samd-docs-as-code/scripts/mcp_server.py"]
    }
  }
}
```

Restart the server after a change to the documents. Each result names the Git commit that the server read.

## Limits of the server

- `check_answer` compares text. An exact quote can still be irrelevant to the question, or say the opposite of the statement. The agent judges the meaning.
- The server cannot force an agent to call `check_answer`. It asks for the call in its instructions.
- The tests cover the server and the rules for refusal. They do not run a language model. The [agent evaluation](agent-evaluation.md) reports one manual run.
