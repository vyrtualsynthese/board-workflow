"""The contract is a document, a schema and a renderer, and nothing else.

`workflow.json` states the board's columns, steps, moves and checks.
`schema.json` is the shape a consumer may rely on. `workflow.py` renders the
document as the page a repository publishes. A consumer pins a commit of this
repository; it does not copy the files.
"""

import importlib.util
import json
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workflow.json"
SCHEMA = ROOT / "schema.json"


def _renderer():
    spec = importlib.util.spec_from_file_location(
        "board_workflow", ROOT / "workflow.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def workflow():
    return _renderer()


def test_the_document_matches_the_schema():
    jsonschema.validate(
        json.loads(SOURCE.read_text(encoding="utf-8")),
        json.loads(SCHEMA.read_text(encoding="utf-8")),
    )


def test_the_document_carries_a_version():
    assert json.loads(SOURCE.read_text(encoding="utf-8"))["version"]


def test_every_requirement_names_a_check_the_document_defines(workflow):
    source = workflow.load(SOURCE)
    known = {check["id"] for check in source["checks"]}
    named = {name for move in source["moves"] for name in move.get("requires", [])}
    assert named
    assert named <= known


def test_the_six_columns_are_in_contract_order(workflow):
    assert workflow.load(SOURCE)["columns"] == [
        "Idea",
        "Shaping",
        "Backlog",
        "Doing",
        "Validation",
        "Done",
    ]


def test_the_twelve_steps_are_in_order(workflow):
    ids = [step["id"] for step in workflow.load(SOURCE)["steps"]]
    assert ids[0] == "open-the-session"
    assert ids[-1] == "close"
    assert len(ids) == len(set(ids)) == 12
    assert ids.index("list-the-prerequisites") < ids.index("claim-the-card")
    assert ids.index("claim-the-card") < ids.index("write-the-plan")


def test_the_page_renders_from_the_root_of_this_repository(workflow):
    page = workflow.page(workflow.load(SOURCE))
    assert "**Sources** `workflow.json`, `workflow.py`" in page
    assert "```mermaid" in page
    assert "stateDiagram-v2" in page


def test_the_page_prefixes_a_foreign_repository(workflow):
    page = workflow.page(workflow.load(SOURCE), sources_repo="config")
    assert "**Sources** `config:workflow.json`, `config:workflow.py`" in page


def test_a_wrapped_line_in_the_source_does_not_break_the_diagram(workflow):
    source = workflow.load(SOURCE)
    source["moves"].append(
        {
            "from": "Doing",
            "to": "Backlog",
            "when": "paused\nby the operator",
            "by": "agent",
            "requires": [],
        }
    )
    diagram = workflow.mermaid(source)
    body = diagram.split("```mermaid\n", 1)[1].rsplit("\n```", 1)[0]
    for line in body.splitlines():
        assert line.startswith(("stateDiagram-v2", "    "))
    assert "agent - paused by the operator" in body


def test_a_move_added_to_the_document_changes_both_outputs(workflow):
    source = workflow.load(SOURCE)
    source["moves"].append(
        {
            "from": "Doing",
            "to": "Backlog",
            "when": "paused",
            "by": "agent",
            "requires": ["a-reason"],
        }
    )
    source["checks"].append(
        {"id": "a-reason", "run": "the card says why", "by": "agent"}
    )
    assert "paused" in workflow.mermaid(source)
    assert "a-reason" in workflow.page(source)
