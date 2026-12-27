"""Tests of the knowledge base. Each broken input is expected to fail its check."""
import copy
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import kb  # noqa: E402
import samd  # noqa: E402


@pytest.fixture
def data():
    return copy.deepcopy(samd.load())


@pytest.fixture
def questions():
    return samd.read_yaml(kb.QUESTIONS)


def by_id(chunks):
    return {c["id"]: c for c in chunks}


def test_each_record_and_operation_has_one_chunk(data):
    ids = [c["id"] for c in kb.build(data, "v1")]
    assert len(ids) == len(set(ids))
    expected = {r["id"] for name in samd.RECORDS for r in data[name]}
    expected |= {f"API-{op['operationId']}" for _, op in samd.operations(data["openapi"])}
    assert expected <= set(ids)


def test_chunk_names_its_source_and_links(data):
    chunk = by_id(kb.build(data, "v1"))["SRS-007"]
    assert chunk["source"] == "data/software-requirements.yaml"
    assert chunk["version"] == "v1"
    assert chunk["links"]["risks"] == ["RISK-005"]
    assert chunk["links"]["test_cases"] == ["TC-007"]


def test_plan_section_names_its_clause(data):
    chunk = by_id(kb.build(data, "v1"))["DOC-development-plan-integration"]
    assert chunk["clause"] == "IEC 62304, 5.1.5"
    assert chunk["page"] == "development-plan/#integration"


def test_hash_changes_only_with_the_content(data):
    before = by_id(kb.build(data, "v1"))
    data["soup"][0]["version"] = "9.9.9"
    after = by_id(kb.build(data, "v2"))
    assert {id for id in before if before[id]["hash"] != after[id]["hash"]} == {"SOUP-001"}


def test_repository_questions_match_the_documents(data, questions):
    assert kb.question_errors(questions, kb.build(data, "v1")) == []


def test_changed_limit_makes_the_reference_answer_fail(data, questions):
    requirement = next(r for r in data["software-requirements"] if r["id"] == "SRS-007")
    requirement["text"] = requirement["text"].replace("135", "140")
    errors = kb.question_errors(questions, kb.build(data, "v1"))
    assert any('[fact] Q-008: "135" is not in SRS-007' in error for error in errors), errors


@pytest.mark.parametrize("changes, expected", [
    ({"sources": ["SRS-999"]}, "[source] Q-001 refers to unknown chunk SRS-999"),
    ({"id": "Q-002"}, "[id] Q-002"),
    ({"sources": []}, "[schema] questions: Q-001"),
])
def test_broken_question_is_reported(data, questions, changes, expected):
    questions[0].update(changes)
    errors = kb.question_errors(questions, kb.build(data, "v1"))
    assert any(expected in error for error in errors), errors


# These tests replace the embedding model, so they need no download.

def index(*texts):
    chunks = [{"id": f"C-{n}", "title": "", "text": text} for n, text in enumerate(texts)]
    return kb.Index(chunks, "CuffNote", lambda text: np.ones(1))


def test_search_understands_the_words_of_the_user():
    result = index("The patient enters a reading.", "The clinician sets a limit.")
    assert result.rankings("Which threshold does the doctor use?")["BM25"] == ["C-1"]


@pytest.mark.parametrize("place, passes", [(1, True), (5, True), (6, False), (None, False)])
def test_source_outside_the_first_results_is_reported(place, passes):
    questions = [{"id": "Q-001", "question": "Where is the source?"}]
    assert (kb.search_errors(questions, [{"Combined": place}]) == []) == passes


def test_agent_run_covers_each_question(questions):
    folder = kb.QUESTIONS.parent
    no_answer = samd.read_yaml(folder / "no-answer.yaml")
    run = samd.read_yaml(folder / "agent-run.yaml")
    assert [r["id"] for r in run] == [q["id"] for q in questions + no_answer]


def test_comparison_run_covers_each_question():
    folder = kb.QUESTIONS.parent
    asked = samd.read_yaml(folder / "comparison-questions.yaml")
    run = samd.read_yaml(folder / "comparison-run.yaml")
    assert [r["id"] for r in run] == [q["id"] for q in asked]


def test_comparison_page_matches_the_grades():
    folder = kb.QUESTIONS.parent
    run = samd.read_yaml(folder / "comparison-run.yaml")
    correct = {side: sum(r[side]["grade"] == "correct" for r in run) for side in ("agent", "rag")}
    page = (kb.ROOT / "docs" / "rag-comparison.md").read_text("utf-8")
    assert f"| Total | {len(run)} | {correct['agent']} | {correct['rag']} |" in page
