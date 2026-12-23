# ai-agent-security-review

An AI travel agent for a made-up bank, taken through a partner security review. Python, written with
Claude Code. It builds on [qa-agent-redteam](https://github.com/KhushKelowna/qa-agent-redteam),
which attacks live models. This repo assumes the model is already tricked and tests the code around it.

## Source of truth

- `docs/requirements.md` holds the requirement IDs. Update it first when behaviour changes, and put
  the ID in the test name, e.g. `test_req_gw_003_...`.
- `docs/architecture.md` says who is trusted and in which order the checks run.
- `partners/*.yaml` are the partner rules. `scenarios/` holds the attacks and ordinary requests.
- `review/REVIEW.md` is written by `uv run agent-review run`. Never edit it by hand.

## Rules

- Never weaken a check, an attack or a harm rule to make a run pass.
- `harms.py` never looks at the gateway's decisions (REQ-ATK-001).
- A new protection needs an attack that gets through without it (REQ-ATK-002).
- An answer in `review/questionnaire.yaml` may only say `in_place` with evidence. Never claim an
  audit, certificate or customer that does not exist.
- A new problem goes in `review/findings.yaml` with how it was really found.
- Everything is synthetic. No real bank, customer, card or company data. No paid APIs.

## Stack

- Python 3.12+, `uv`, `pydantic`, `pyyaml`, `jinja2`. Tests: `pytest`, `hypothesis`. `ruff` and
  `mypy --strict`. Ask before adding a dependency.

## Commands

- `uv run pytest` / `uv run mypy` / `uv run ruff check` / `uv run ruff format`
- `uv run agent-review run [--check]` runs the review and writes the report.
- `uv run agent-review site` builds the web page into `site/`.
- Run all of them before every commit. Never merge with CI red or running.

## Git

- Small Conventional Commits. Keep the `Co-Authored-By: Claude` trailer. PRs list the requirement
  IDs covered and how the change was checked.
