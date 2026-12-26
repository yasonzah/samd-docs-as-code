"""Tests of the MCP server. They call the tools through an MCP client, as an agent does."""
import os
import sys

import anyio
import numpy as np
import pytest
from mcp import Client, StdioServerParameters

import kb
import mcp_server
import samd

QUESTIONS = samd.read_yaml(kb.QUESTIONS)
DEFAULT_LIMITS = {
    "text": "Without a limit from the clinician, CuffNote uses 135 mmHg systolic.",
    "document_id": "SRS-007",
    "quote": "limits of 135 mmHg systolic and 85 mmHg diastolic if the clinician has set no limit",
}


@pytest.fixture(scope="module")
def server():
    # The stand-in for the embedding model needs no download.
    data = samd.load()
    return mcp_server.create_server(kb.build(data, "v1"), data["policy"]["product"],
                                    lambda: lambda text: np.ones(1))


def call(target, tool, **arguments):
    async def run():
        async with Client(target) as client:
            return await client.call_tool(tool, arguments)
    return anyio.run(run)


def check(server, *statements):
    return call(server, "check_answer", statements=list(statements)).structured_content


def test_each_tool_is_read_only_and_described(server):
    async def run():
        async with Client(server) as client:
            return client.instructions, (await client.list_tools()).tools
    instructions, tools = anyio.run(run)
    assert mcp_server.REFUSAL in instructions
    assert {t.name for t in tools} == {"search_documents", "get_document", "check_answer"}
    assert all(t.annotations.read_only_hint and t.description for t in tools)


def test_search_returns_text_with_its_source_and_version(server):
    result = call(server, "search_documents", question="Can I submit values in kPa?")
    content = result.structured_content
    assert content["version"] == "v1"
    assert len(content["documents"]) == kb.TOP
    document = content["documents"][0]
    assert document["text"] and (kb.ROOT / document["source"]).is_file()


def test_search_filters_by_type(server):
    result = call(server, "search_documents", question="limit for a patient", type="risk", limit=2)
    assert [d["type"] for d in result.structured_content["documents"]] == ["risk", "risk"]


@pytest.mark.parametrize("question, unknown", [
    ("Does CuffNote support Bluetooth cuffs?", ["bluetooth", "cuffs"]),
    ("Which threshold does the doctor set?", []),  # Terms.yml knows both words.
])
def test_search_names_words_that_no_document_contains(server, question, unknown):
    result = call(server, "search_documents", question=question)
    assert result.structured_content["unknown_words"] == unknown


def test_agent_can_go_from_a_risk_to_its_test_case(server):
    risk = call(server, "get_document", id="RISK-005").structured_content
    assert "SRS-007" in [link["id"] for link in risk["links"]]
    control = call(server, "get_document", id="SRS-007").structured_content
    assert {"id": "TC-007", "title": "TC-007 Default limits for a patient without a limit"} \
        in control["links"]


def test_unknown_document_is_an_error_with_a_next_step(server):
    result = call(server, "get_document", id="SRS-999")
    assert result.is_error
    assert "search_documents" in result.content[0].text


def test_statement_with_an_exact_quote_is_supported(server):
    assert check(server, DEFAULT_LIMITS)["verdict"] == "supported"


def test_quote_can_differ_in_case_and_line_breaks(server):
    quote = DEFAULT_LIMITS["quote"].upper().replace(" ", "\n")
    assert check(server, {**DEFAULT_LIMITS, "quote": quote})["verdict"] == "supported"


@pytest.mark.parametrize("change, problem", [
    ({"quote": "CuffNote connects to Bluetooth cuffs"}, "The quote is not in SRS-007"),
    ({"document_id": "SRS-006"}, "The quote is not in SRS-006"),
    ({"document_id": "SRS-999"}, "SRS-999 does not exist"),
    ({"quote": "135 mmHg"}, "fewer than 3 words"),
    ({"text": "CuffNote uses 140 mmHg systolic."}, "140 is in the statement"),
    ({"text": "The limit of 135 mmHg controls RISK-001."}, "RISK-001 is in the statement"),
])
def test_statement_without_proof_is_refused(server, change, problem):
    result = check(server, {**DEFAULT_LIMITS, **change})
    assert result["verdict"] == "refuse"
    assert mcp_server.REFUSAL in result["next_step"]
    assert problem in result["statements"][0]["problems"][0]


def test_answer_without_statements_is_refused(server):
    assert check(server)["verdict"] == "refuse"


def test_one_wrong_statement_rejects_the_answer(server):
    result = check(server, DEFAULT_LIMITS, {**DEFAULT_LIMITS, "text": "The limit is 140 mmHg."})
    assert result["verdict"] == "not_supported"
    assert [s["supported"] for s in result["statements"]] == [True, False]


@pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: q["id"])
def test_facts_of_the_reference_answers_come_from_readable_documents(server, question):
    for source in question["sources"]:
        document = call(server, "get_document", id=source).structured_content
        text = f"{document['title']}\n{document['text']}".lower()
        assert all(fact.lower() in text for fact in question["facts"])


def test_server_starts_as_a_program():
    # The server must print nothing except protocol messages to stdout.
    program = StdioServerParameters(command=sys.executable, args=["scripts/mcp_server.py"],
                                    cwd=kb.ROOT, env=dict(os.environ))
    assert call(program, "check_answer",
                statements=[DEFAULT_LIMITS]).structured_content["verdict"] == "supported"
