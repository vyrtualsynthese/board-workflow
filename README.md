# board-workflow

The board's process as one versioned document, shared by the command line and the gate.

A card moves through six columns and a fixed order of steps; each move runs checks, and a
check is a name both runtimes resolve to their own code. This repository holds that process
as data, so a consumer pins a version instead of taking whatever the other repository's
`develop` holds that morning.

## The files

| file | what it is |
|---|---|
| `workflow.json` | the document: columns, steps, moves, checks, and a `version` |
| `schema.json` | the JSON Schema another repository validates the document against |
| `workflow.py` | the renderer: loads the document and draws the docs page |

The runtime is the Python standard library alone. `jsonschema` and `ruff` are test-time only.

## Consuming it

Pin a commit, do not copy the files. A consumer keeps the commit SHA in its own tree and
reads this checkout from one directory:

```bash
git clone https://github.com/vyrtualsynthese/board-workflow ~/.config/board-workflow
git -C ~/.config/board-workflow checkout <the-pinned-sha>
```

- the Python consumer loads `workflow.py` by path and reads `workflow.json` beside it;
- the JavaScript consumer reads `workflow.json` and resolves a check id to its own function.

Neither consumer edits these files. A change to the process is a change here, a new tag, and a
pin bump in each consumer.

## Checking it

```bash
python -m pytest -q
ruff check .
ruff format --check .
```
