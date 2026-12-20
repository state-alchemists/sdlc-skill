# Feature Spec: Spec status

**Feature Key:** SPECSTATUS
**Status:** approved 2026-12-20

## Why

Today a freshly approved spec fails the gate (exit 2, one `trace-code` and one `trace-test` error per requirement) until code exists. Skills have to warn "expect trace errors", CI on the main branch cannot hold a spec ahead of its code, and nothing on disk says whether a spec was approved. That last point is the brief's open question 1. A one-line status fixes all three. Git history of that line records who approved it and when.

## Requirements

- `REQ-001` (AC-005): The validator SHALL read a spec's status from its first `**Status:**` line, whose value is `draft` or `approved`, optionally followed by an approval date in `YYYY-MM-DD` form.
- `REQ-002` (AC-001): IF a spec has no `**Status:**` line, THEN the validator SHALL treat the spec as `approved`.
- `REQ-003` (AC-005): IF a `**Status:**` line holds any other value or a malformed date, THEN the validator SHALL report a `spec-status` ERROR naming the allowed values.
- `REQ-004` (AC-001): WHILE the status of a spec is `draft`, the validator SHALL report the missing `IMPLEMENTS:` tags, missing `COVERS:` tags and uncovered planned tests of that spec as one `trace-pending` INFO finding carrying their counts, in place of `trace-code`, `trace-test` and `plan-test-uncovered`.
- `REQ-005` (AC-009): WHILE a spec's status is `draft`, the validator SHALL report every other finding for that spec at its usual severity.
- `REQ-006` (AC-005): IF an `IMPLEMENTS:` or `COVERS:` tag names the Feature Key of a draft spec, THEN the validator SHALL report one `draft-with-code` WARNING for that spec, naming the first tagged file.
- `REQ-007` (AC-005): IF `sdlc implement` is given a draft spec, THEN the CLI SHALL refuse with exit code 2 and a message naming the `**Status:**` line to change.
- `REQ-008` (AC-016): WHEN `sdlc check --json` or `sdlc validate --json` runs, the CLI SHALL include a `specs` list giving each spec's slug, Feature Key, status and approval date.
- `REQ-009` (AC-010): The shipped spec template SHALL carry `**Status:** draft` on the line after `**Feature Key:**`.

## Requirements With No In-Code Verification
*The shipped template is Markdown, which the validator never scans, so no source file can carry this requirement's `IMPLEMENTS:` tag. It is verified by UT-009.*

- `REQ-009`: the template starts as a draft — in Markdown; verified by UT-009.

## Design & Contracts

- **Grammar:** `**Status:** draft` · `**Status:** approved` · `**Status:** approved 2026-12-20`. Case-sensitive, lowercase values. Only the first `**Status:**` line counts, and lines inside fenced blocks never count (the same `scan_code_fences` rule as the rest of `parse_spec`).
- **Backward compatibility:** no line means `approved`, so every existing spec, in this repository and in users' projects, behaves exactly as today. No migration.
- **Closing the loophole:** a draft never fails the gate, so "leave it as draft" could hide missing code. REQ-006 closes that. Once any code or test claims a draft spec's key, `--strict` fails until the spec is approved. A draft with no code is harmless; a draft with code is a spec someone forgot to approve.
- **Why INFO, not silence:** `trace-pending` keeps the remaining work visible in every run. `sdlc status` (STATUS:REQ-001) uses it to tell `drafted` from `approved`.
- **Where the code lives:** `traceability/` already holds the ten files `dir-fanout` allows, so the status reading is a stdlib leaf beside `scan_scope.py` rather than a new `traceability/spec_status.py`. `check`'s JSON gets its `specs` list from the traceability report (`checks/traceability.py`), not from `cli/formatters.py`, which only serializes it.
- **A malformed line reads as `approved`:** `spec-status` is an ERROR and the spec stays enforced for code, so a typo can never switch the check off.
- **Not in scope:** an `implemented` value. It belongs with drift detection (suspect links), later. A `sdlc spec approve` command comes in Phase 3; until then the `sdlc-spec` skill edits the line (companion delta B).

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/spec_status.py` | `STATUS_LINE_PATTERN`, `read_spec_status()`, `get_spec_summaries()`: the one reading of the status line | stdlib |
| `src/sdlc/traceability/spec_parse.py` | `status`, `approved_on` and `status_error` in `parse_spec()` | `spec_status.py` |
| `src/sdlc/traceability/spec_key.py` | The `spec-status` ERROR | `spec_parse.py` |
| `src/sdlc/traceability/coverage.py` | `trace-pending` and `draft-with-code` for drafts | `spec_status.py`, `spec_key.py` |
| `src/sdlc/traceability/engine.py` | The `specs` list on the `validate` report (`base.py` carries it into the JSON) | `spec_parse.py`, `spec_key.py`, `coverage.py`, `spec_status.py` |
| `src/sdlc/checks/traceability.py`, `finding.py` | The `specs` list on the `check` report and its JSON | `traceability/` |
| `src/sdlc/workflow/implement.py` | Refusing a draft spec | `spec_status.py`, `traceability/`, `config/`, `checks/`, `agents/`, `artifacts/` |
| `src/sdlc/assets/templates/spec.md` | The `**Status:** draft` line | — |

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` in `tests/test_sdlc_spec_status.py`.*

| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | `case_status_line_parsed_with_and_without_date` | `draft`; `approved`; `approved 2026-12-20` → status and date |
| UT-002 | REQ-001 | `case_status_line_inside_fence_ignored` | a `**Status:** draft` example in a fenced block → spec stays approved; only the first line counts |
| UT-003 | REQ-002 | `case_missing_status_means_approved` | spec without the line → `trace-code` ERROR as today |
| UT-004 | REQ-003 | `case_bad_status_value_is_error` | `done`, `approved 20-12-2026`, `approved 2026-13-45`, `draft 2026-12-20`, `Draft` → `spec-status` ERROR naming the allowed values, exit 2 |
| UT-005 | REQ-004 | `case_draft_reports_trace_pending`, `case_trace_pending_agrees_in_number` | draft spec, 3 reqs, no code → one `trace-pending` INFO with counts, exit 0 under `--strict` |
| UT-006 | REQ-004 | `case_draft_suppresses_plan_test_uncovered` | draft with a planned UT-001 and no test → no `plan-test-uncovered`; an approved spec still warns |
| UT-007 | REQ-005 | `case_draft_keeps_structural_findings` | draft with a non-EARS requirement and an undefined AC → `ears` and `ac-citation` as for an approved spec |
| UT-008 | REQ-006 | `case_draft_with_code_warns` | draft whose key appears in one `IMPLEMENTS:` → `draft-with-code` WARNING naming the file, exit 1 under `--strict` |
| IT-001 | REQ-007 | `case_implement_refuses_draft_spec` | `run_implement_workflow` on a draft → exit 2, message names `**Status:**`, no runner started |
| IT-002 | REQ-008 | `case_check_json_lists_spec_status` | `check --json` and `validate --json` → `specs[]` with slug, key, status, date for each spec |
| UT-009 | REQ-009 | `case_template_has_draft_status_line` | shipped template: `**Status:** draft` directly after `**Feature Key:**` |

## Rules compliance

- RULE-001: the parsing is stdlib `re`.
- RULE-003: every row above was seen failing against the parent source, except UT-003, which pins today's behaviour for specs without the line.
- RULE-004: the grammar lives once, in `CONVENTIONS.md` § Feature slugs, EARS & IDs, with one added bullet. Skills point to it.
- RULE-006 (no model in the gate): untouched; status is read from the file.

## Decisions (2026-12-20)

1. Two values only, `draft` and `approved`. `implemented` waits for drift detection.
2. A missing line means approved, so there is no migration and no behaviour change for existing specs.
3. The approver is not recorded in the file: `git log -L` on the status line answers "who" without a field that could be filled in wrongly.
