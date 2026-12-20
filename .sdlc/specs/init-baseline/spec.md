# Feature Spec: Init shape baseline

**Feature Key:** INITB
**Status:** approved 2026-12-20

When `sdlc init` first runs in a project that already has source files, the shape gates would report that code's existing lint debt as new warnings, and `sdlc implement` would fail on it. `init` therefore records the shape baseline the way `sdlc ratchet update` does, and `--dry-run` says what it would create.

## Requirements

- `REQ-001` (AC-014): WHEN `sdlc init` completes its scaffolding in a project where the shape checks scan at least one file and there is no `.sdlc/ratchet.json`, the engine SHALL write the baseline that `sdlc ratchet update` would write and report the counts it recorded.
- `REQ-002` (AC-014): IF the checks report an error after the scaffolding, THEN `sdlc init` SHALL write no baseline and say that `sdlc ratchet update` records it once the errors are fixed.
- `REQ-003` (AC-014): WHERE `--no-baseline` is given, `sdlc init` SHALL write no baseline.
- `REQ-004` (AC-014): WHILE `.sdlc/ratchet.json` exists or the shape checks scan no file in the project, `sdlc init` SHALL leave the baseline alone.
- `REQ-005` (AC-016): WHEN `sdlc init --dry-run` runs, the CLI SHALL print `would create:` followed by each path it would write, including `.sdlc/ratchet.json` when it would record a baseline, and write nothing.

## Non-Functional Requirements

| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-001 | Deciding which files count reads directory names and file names only | no file contents read | unit tests |

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/artifacts/init_baseline.py` | The lines `init --dry-run` prints | stdlib |
| `src/sdlc/workflow/init_project.py` | Runs the scaffolding, decides with the shape checks' own file walk whether a baseline is due, then records it | `checks/ratchet.py`, `checks/runner.py`, `checks/shape/files.py`, `checks/traceability.py` |
| `src/sdlc/cli/commands/artifacts.py` | The `--no-baseline` flag and the `init` output | `workflow/init_project.py`, `artifacts/init_baseline.py` |

## Design & Contracts

- **API / CLI surface:** `sdlc init [--dry-run] [--no-baseline] [--json]`. JSON gains `baseline` (the recorded counts, or null) and `baseline_note` (why none was written, or empty).
- **Correctness:** the baseline is recorded after the scaffolding, so it sees the config that `init` just wrote, and a file counts when the shape checks would scan it (same walk, same `scan.skip_directories`, any language). It is recorded once: a second `init` finds `.sdlc/ratchet.json` and leaves it. A dry run runs no checks, so it lists `.sdlc/ratchet.json` whenever a real run would attempt a baseline.
- **Entities:** none.

## Test Plan
*Test naming convention: `case_<behaviour_stated_as_a_sentence>` using `tests/harness.py`.*

| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | `case_init_records_a_baseline_for_existing_code` | a project with one over-long function, `init` → `.sdlc/ratchet.json` holds its count and the output names it |
| UT-002 | REQ-002 | `case_init_writes_no_baseline_while_errors_remain` | a project whose config is broken, `init` → no ratchet file, the note names `sdlc ratchet update` |
| UT-003 | REQ-003 | `case_no_baseline_flag_skips_it` | the same project, `init --no-baseline` → no ratchet file |
| UT-004 | REQ-004 | `case_an_existing_baseline_or_an_empty_project_is_left_alone` | a project with a ratchet file keeps it byte for byte; a project with nothing to scan gets none |
| UT-005 | REQ-005 | `case_dry_run_prints_would_create` | `init --dry-run` → `would create:` and the paths, nothing on disk |
| UT-006 | NFR-001 | `case_source_detection_reads_names_only` | an unreadable file still counts |
| UT-007 | REQ-001 | `case_a_project_the_shape_checks_can_measure_gets_a_baseline` | a project holding only `lib/a.rb`, 400 lines, `init` → the baseline holds `file-length` |
| UT-008 | REQ-001, REQ-004 | `case_the_config_skip_list_decides_what_counts` | `scan.skip_directories` names `lib`; code in `lib/` and `app/` → counted from `app/` only; code only in `lib/`, `node_modules/` or prose → no baseline |
