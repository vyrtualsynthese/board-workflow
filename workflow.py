#!/usr/bin/env python3
"""workflow — the board's moves as one file, rendered as the docs page it draws.

`workflow.json` beside this module is the only statement of what a card may do
and who may do it. The `board-gate` plugin refuses a move into Validation using
the `requires` list there, and this module renders the same file as
`docs/agent/board-workflow.md`, so one edit changes the refusal and the
diagram together. `tests/test_board_workflow.py` fails when the page on disk is
not what this renders, which is the drift this module exists to end.

A check id is a name, never prose: `handover-facts` is `gate.js`'s
`missingFacts()` as `vk move` calls it, and `audit-clean` is
`audit.py --task`. Both runtimes resolve the name to their own implementation,
so the file is the join between them rather than a third copy.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

SOURCE = Path(__file__).resolve().with_name("workflow.json")
VALIDATION = "Validation"


def load(path: Path = SOURCE) -> Dict[str, Any]:
    """The workflow source, as the file states it."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def moves(source: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Every move the source states, in its order."""
    return list(source.get("moves") or [])


def find(
    source: Dict[str, Any], origin: Optional[str], target: Optional[str]
) -> Dict[str, Any]:
    """One move as the source states it, or an empty dict.

    An origin the source does not name answers an empty move, because a card
    read that cannot say which column it came from is not a move the source can
    describe. Both ends are compared, so `find` cannot answer the move into
    `Validation` for a caller that asked about another origin.
    """
    for move in moves(source):
        if move.get("to") == target and move.get("from") == origin:
            return move
    return {}


def into_validation(source: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The move the gate enforces: the one that ends in Validation.

    Two moves land there (from Doing, and the out-of-session route from
    Backlog) and they require the same three checks, so the first is the whole
    answer for a gate that only needs the list.
    """
    for move in moves(source):
        if move.get("to") == VALIDATION:
            return move
    return None


def _label(move: Dict[str, Any]) -> str:
    """One move as a Mermaid transition label: who, when, and what it checks."""
    parts = [move.get("by") or "agent", move.get("when") or ""]
    requires = [name for name in move.get("requires") or []]
    text = ": ".join(part for part in parts if part)
    if requires:
        text = "%s [%s]" % (text, ", ".join(requires)) if text else ", ".join(requires)
    sets = move.get("sets") or {}
    if sets:
        written = ", ".join(
            "%s=%s" % (key, value) for key, value in sorted(sets.items())
        )
        text = "%s; sets %s" % (text, written) if text else "sets " + written
    # `:` and `;` end a Mermaid label, and a newline ends the line it is on: the
    # source's prose reaches this as a single line or the diagram grows a stray
    # state named after whatever followed the break.
    text = " ".join(text.split())
    return text.replace(":", " -").replace(";", ",")


def mermaid(source: Dict[str, Any]) -> str:
    """The moves as a state diagram, fenced so MkDocs and GitHub both draw it."""
    lines = ["```mermaid", "stateDiagram-v2"]
    for column in source.get("columns") or []:
        lines.append("    %s" % column)
    lines.append("    [*] --> Idea")
    for move in source.get("moves") or []:
        origin = move["from"]
        target = move["to"]
        label = _label(move)
        if origin == target:
            # A move that stays put is a note on the state, not an arrow.
            lines.append("    %s : %s" % (origin, label))
        else:
            lines.append("    %s --> %s : %s" % (origin, target, label))
    lines.append("```")
    return "\n".join(lines)


def _cell(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ")


def table(source: Dict[str, Any]) -> str:
    """The checks as a table: what it is called, what it runs, who runs it."""
    rows: List[str] = [
        "| check | what it runs | who runs it |",
        "|---|---|---|",
    ]
    for check in source.get("checks") or []:
        rows.append(
            "| `%s` | %s | %s |"
            % (_cell(check["id"]), _cell(check.get("run")), _cell(check.get("by")))
        )
    return "\n".join(rows)


def move_table(source: Dict[str, Any]) -> str:
    """The moves as a table, in the order the source lists them."""
    rows: List[str] = [
        "| from | to | when | by | requires | sets |",
        "|---|---|---|---|---|---|",
    ]
    for move in source.get("moves") or []:
        requires = (
            ", ".join("`%s`" % name for name in move.get("requires") or []) or "nothing"
        )
        sets = move.get("sets") or {}
        written = ", ".join("%s = %s" % (k, v) for k, v in sorted(sets.items())) or "—"
        rows.append(
            "| %s | %s | %s | %s | %s | %s |"
            % (
                _cell(move["from"]),
                _cell(move["to"]),
                _cell(move.get("when")),
                _cell(move.get("by")),
                requires,
                _cell(written),
            )
        )
    return "\n".join(rows)


def steps_table(source: Dict[str, Any]) -> str:
    """The steps as a table: what each is called, what it produces, who runs it, what stops it."""
    rows: List[str] = [
        "| # | step | produces | lane | the stop |",
        "|---|---|---|---|---|",
    ]
    for number, step in enumerate(source.get("steps") or [], start=1):
        # The id is on every row, not only the ones that carry a skill: it is the
        # anchor a pack's `after` names, so a reader must be able to look it up.
        carries = step.get("carries") or []
        name = "`%s` — %s" % (step["id"], step["name"])
        if carries:
            name += " (%s)" % ", ".join("`%s`" % skill for skill in carries)
        rows.append(
            "| %d | %s | %s | `%s` | %s |"
            % (
                number,
                _cell(name),
                _cell(step.get("produces")),
                _cell(step.get("lane")),
                _cell(step.get("stop") or "—"),
            )
        )
    return "\n".join(rows)


def merge_steps(
    core: List[Dict[str, Any]], extra: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """The core steps in order, with each pack step directly after the step it names.

    Two steps after the same anchor keep their declared order, and a step after a
    pack step lands after that one, so a project may chain its own. An anchor that
    does not exist drops nothing silently: `validate_steps` has already named it,
    and a cycle is its finding too, so this is only ever handed a clean pair.
    """
    children: Dict[str, List[Dict[str, Any]]] = {}
    for step in extra:
        children.setdefault(step.get("after"), []).append(step)

    ordered: List[Dict[str, Any]] = []

    def emit(step: Dict[str, Any]) -> None:
        ordered.append(step)
        for child in children.get(step["id"], []):
            emit(child)

    for step in core:
        emit(step)
    return ordered


def validate_steps(
    core: List[Dict[str, Any]],
    extra: List[Dict[str, Any]],
    gates: List[str],
    board_checks: Optional[set] = None,
) -> List[str]:
    """What is wrong with a project's appended steps, as sentences; empty is clean.

    Four findings, in this order: an `after` naming no step in the core list or
    the pack; an `id` that is already a core step's; a `gate` that is neither a
    board check nor one of the project's own gate names; a cycle among the
    appended steps. Shape — a missing `id`, a key that would alter another step —
    is `packs.py`'s question, because it is answerable without the core list.
    """
    core_ids = {step["id"] for step in core}
    by_id = {step["id"]: step for step in core}
    for step in extra:
        by_id.setdefault(step["id"], step)

    problems: List[str] = []
    for step in extra:
        after = step.get("after")
        if after not in by_id:
            problems.append(
                "%s comes after '%s', which is no step of this workflow"
                % (step["id"], after)
            )
    for step in extra:
        if step["id"] in core_ids:
            problems.append(
                "%s is already a step of this workflow; a project appends and never renames"
                % step["id"]
            )
    known = set(gates or []) | set(board_checks or ())
    for step in extra:
        gate = step.get("gate")
        if gate and gate not in known:
            problems.append(
                "%s names gate '%s', which is neither a board check nor this project's own"
                % (step["id"], gate)
            )
    for step in extra:
        seen = set()
        current = by_id.get(step.get("after"))
        while current is not None:
            if current["id"] in seen:
                problems.append(
                    "%s unfolds forever through %s" % (step["id"], current["id"])
                )
                break
            seen.add(current["id"])
            current = by_id.get(current.get("after"))
    return problems


def _requires(source: Dict[str, Any], origin: str, target: str) -> List[str]:
    """What one named move requires, or nothing when the source has no such move."""
    move = find(source, origin, target)
    return list(move.get("requires") or [])


def page(source: Dict[str, Any], sources_repo: Optional[str] = None) -> str:
    """The docs page, rendered from the source and nothing else.

    `sources_repo` names the repository when the page is rendered outside the
    one that holds the source. Its Sources then carry that prefix, which is the
    spelling the staleness report skips; without it they are local paths, read
    against the repository the page lives in.
    """
    gate = into_validation(source)
    requires = ", ".join("`%s`" % name for name in (gate or {}).get("requires") or [])
    accepted = ", ".join(
        "`%s`" % name for name in _requires(source, "Backlog", "Doing")
    )
    prefix = "%s:" % sources_repo if sources_repo else ""
    sources = ", ".join(
        "`%s%s`" % (prefix, name) for name in ("workflow.json", "workflow.py")
    )
    return "\n".join(
        [
            "# Board workflow",
            "",
            "> **In one line.** A card's moves, the checks each one runs and who may make it live",
            "> in one file, `workflow.json`; this page is that file rendered, and the",
            "> `board-gate` plugin refuses a move using the same `requires` list.",
            ">",
            "> **Use it when** you are moving a card, or asking which check a move runs and who may",
            "> make it · **Verified** by `vk workflow --check` against the source · **Kind:** reference",
            ">",
            "> **Sources** %s" % sources,
            "",
            "Do not edit this page: `vk workflow --write` rewrites it from the source, and",
            "`config`'s `tests/test_board_workflow.py` fails when the two disagree.",
            "",
            "## The moves",
            "",
            mermaid(source),
            "",
            "The columns above are the six buckets, in contract order. An arrow is a move an",
            "agent or the operator may make; a label after a colon is a note on a card that stays",
            "where it is.",
            "",
            move_table(source),
            "",
            "## The steps",
            "",
            "A technical card goes through these in order. Each names what it produces, which is",
            "the thing the next step reads; a stop is what can refuse the step. The order is the",
            "project's own: `vk workflow --steps` prints it with the steps this repository appends.",
            "",
            steps_table(source),
            "",
            "## The checks",
            "",
            "A check id is a name both runtimes resolve to their own implementation, so adding a",
            "name to a move makes it enforced without a second edit. A name no check defines is a",
            "test failure, not a silent pass.",
            "",
            table(source),
            "",
            "## The two refusals",
            "",
            "A card entering `Doing` from `Backlog` needs a claim: a comment holding a block that",
            "opens with `Claim:`, whose `Prerequisites:` line or any line under it answers with at",
            "least one `- ` item, or `none` and a reason after a dash. That move requires %s."
            % (accepted or "nothing on its own"),
            "The check proves an answer exists, never that it is true, which is the operator's read.",
            "A card already in `Doing` was claimed when it got there, so the stop-partway move,",
            "`Doing → Doing`, asks for nothing. Neither do the two operator moves back into `Doing`,",
            "from `Validation` and from `Done`: both set `percent_done` 0.5, which `vk move` writes",
            "whoever runs the move. A card dragged in the web UI is not a tool call, so its",
            "`percent_done` is still set by hand.",
            "",
            "```text",
            "vk: card 950 is not claimed: the claim comment",
            "```",
            "",
            "A move into `Validation` is the other one the `board-gate` plugin refuses. It requires",
            "%s, and the four handover facts are the ones the audit's check 14 reads as well:"
            % (requires or "nothing"),
            "a `PR:` line, a `Cards:` line, a `Memory:` line and a `Verification` section, all in",
            "the card's handover comment.",
            "",
            "The plugin refuses the move and names the shape each missing fact accepts:",
            "",
            "```text",
            "board-gate: card 704 cannot move to Validation — the handover's Memory: line must "
            "name the memory summary, e.g. 'Memory: <summary>'",
            "```",
            "",
            "## See also",
            "",
            "- [Board and worktrees](board-and-worktrees.md) for the board itself: columns, order,",
            "  frozen cards and the handover specimen.",
            "- [Plugin hooks](plugin-hooks.md) for what a hook can refuse, which is the whole",
            "  mechanism this page's refusal rests on.",
            "- [Project packs](project-packs.md) for a repository that adds its own gates and",
            "  appends its own steps through the pack's `workflow` field.",
            "",
        ]
    )
