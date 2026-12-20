# Feature Spec: CLI aliases and plain help

**Feature Key:** ALIAS
**Status:** approved 2026-12-20

## Why

Two commands do what a newer name says better, and three commands print help that names their parts rather than what they do. A reader who has never seen the code should be able to guess `sdlc check --only trace` and `sdlc init --minimal`, and to learn from `--help` what `implement`, `ratchet` and `weed` change in the project. The old forms stay, so no script breaks.

## Requirements

- `REQ-001` (AC-016): WHEN `sdlc check --only trace` runs, the CLI SHALL run what `sdlc validate` runs with the same `--root`, `--feature`, `--strict`, `--verbose` and `--json` and return its exit code.
- `REQ-002` (AC-016): IF `--only trace` is given with `--diff`, `--paths`, `--with-tests`, `--no-map` or `--no-external`, THEN `sdlc check` SHALL exit 2 and run nothing, naming the flag.
- `REQ-003` (AC-016): WHEN `sdlc init --minimal` runs, the CLI SHALL do what `sdlc init --config-only` does.
- `REQ-004` (AC-016): The `--help` of `sdlc implement`, `sdlc ratchet` and `sdlc weed` SHALL say in plain words what the command does and which project file it changes.

## Non-Functional Requirements

| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-001 | The old forms `sdlc validate` and `sdlc init --config-only` keep working | same output and exit code as before | unit tests |

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/cli/commands/checks.py` | `check --only trace`, and the help text of `ratchet` | `traceability/` |
| `src/sdlc/cli/commands/artifacts.py` | `init --minimal` | `artifacts/`, `config/` |
| `src/sdlc/cli/commands/workflow.py` | The help text of `implement` | `workflow/` |
| `src/sdlc/cli/commands/weed.py` | The help text of `weed` | `garden/` |

## Design & Contracts

- **API / CLI surface:** `sdlc check --only trace`; `sdlc init --minimal [--preset P]`. `--only` takes `trace` only. `--minimal` and `--config-only` set the same option.
- **Correctness:** the alias forwards to the handler `validate` uses, so the two cannot drift. A flag `validate` has no use for is refused, not ignored, so `--only trace --with-tests` never reads as a green test run.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` in `tests/test_sdlc_cli_aliases.py`.*

| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | `case_check_only_trace_runs_what_validate_runs` | a project with a spec and a missing test, `--json` and `--strict`: same output and exit code as `validate`; `validate` is unchanged |
| UT-002 | REQ-002 | `case_check_only_trace_refuses_flags_validate_cannot_honour` | each of the five flags → exit 2, nothing printed on stdout, the flag named |
| UT-003 | REQ-003 | `case_init_minimal_is_config_only` | two fresh projects, one per flag → the same `.sdlc/config.json` and nothing else written; `--config-only` still works |
| UT-004 | REQ-004 | `case_help_of_implement_ratchet_and_weed_says_what_they_do` | each help names what it changes (`.sdlc/ratchet.json`, `.sdlc/weeds.json`, the approved spec and its checks) and uses no jargon the plain-words test lists |

## Rules compliance

- RULE-001: stdlib only (`argparse`).
- RULE-003: every row above is to be seen failing against the parent source.
