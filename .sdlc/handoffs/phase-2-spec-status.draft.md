# Feature Spec: Spec status (DRAFT for approval)

**Feature Key:** SPECSTATUS *(proposed; claim with `sdlc key claim SPECSTATUS spec-status` on approval)*

*Draft, 2026-12-20. Lands before `sdlc status` (`phase-2-project-status.draft.md`), which reads it. Kept here until its code exists, for the reason this spec removes: a spec with no code yet fails `sdlc check --strict`. On approval, it ships in the same change as its code, as `.sdlc/specs/spec-status/spec.md` with `**Status:** approved 2026-MM-DD`, together with the two companion deltas below.*

## Why

Today a freshly approved spec fails the gate (exit 2, one `trace-code` and one `trace-test` error per requirement) until code exists. Skills have to warn "expect trace errors", CI on the main branch cannot hold a spec ahead of its code, and nothing on disk says whether a spec was approved. That last point is the brief's open question 1. A one-line status fixes all three. Git history of that line records who approved it and when.

## Requirements

- `REQ-001` (AC-005): The validator SHALL read a spec's status from its first `**Status:**` line, whose value is `draft` or `approved`, optionally followed by an approval date in `YYYY-MM-DD` form.
- `REQ-002` (AC-001): IF a spec has no `**Status:**` line, THEN the validator SHALL treat the spec as `approved`.
- `REQ-003` (AC-005): IF a `**Status:**` line holds any other value or a malformed date, THEN the validator SHALL report a `spec-status` ERROR naming the allowed values.
- `REQ-004` (AC-001): WHILE a spec's status is `draft`, the validator SHALL report that spec's missing `IMPLEMENTS:` tags, missing `COVERS:` tags and uncovered planned tests as one `trace-pending` INFO finding carrying their counts, in place of `trace-code`, `trace-test` and `plan-test-uncovered`.
- `REQ-005` (AC-009): WHILE a spec's status is `draft`, the validator SHALL report every other finding for that spec at its usual severity.
- `REQ-006` (AC-005): IF an `IMPLEMENTS:` or `COVERS:` tag names the Feature Key of a draft spec, THEN the validator SHALL report one `draft-with-code` WARNING for that spec, naming the first tagged file.
- `REQ-007` (AC-005): IF `sdlc implement` is given a draft spec, THEN the CLI SHALL refuse with exit code 2 and a message naming the `**Status:**` line to change.
- `REQ-008` (AC-016): WHEN `sdlc check --json` or `sdlc validate --json` runs, the CLI SHALL include a `specs` list giving each spec's slug, Feature Key, status and approval date.
- `REQ-009` (AC-010): The shipped spec template SHALL carry `**Status:** draft` on the line after `**Feature Key:**`.

## Design & Contracts

- **Grammar:** `**Status:** draft` · `**Status:** approved` · `**Status:** approved 2026-12-20`. Case-sensitive, lowercase values. Only the first `**Status:**` line counts, and lines inside fenced blocks never count (the same `scan_code_fences` rule as the rest of `parse_spec`).
- **Backward compatibility:** no line means `approved`, so every existing spec, in this repository and in users' projects, behaves exactly as today. No migration.
- **Closing the loophole:** a draft never fails the gate, so "leave it as draft" could hide missing code. REQ-006 closes that. Once any code or test claims a draft spec's key, `--strict` fails until the spec is approved. A draft with no code is harmless; a draft with code is a spec someone forgot to approve.
- **Why INFO, not silence:** `trace-pending` keeps the remaining work visible in every run. `sdlc status` (STATUS:REQ-001) uses it to tell `drafted` from `approved`.
- **Not in scope:** an `implemented` value. It belongs with drift detection (suspect links), later. A `sdlc spec approve` command comes in Phase 3; until then the `sdlc-spec` skill edits the line (companion delta B).

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/traceability/patterns.py` | `STATUS_LINE_PATTERN` | stdlib |
| `src/sdlc/traceability/spec_parse.py` | `status` and `approved_on` in `parse_spec()` | `patterns.py` |
| `src/sdlc/traceability/spec_status.py` | New: `spec-status` and `draft-with-code` checks | `patterns.py` |
| `src/sdlc/traceability/coverage.py` | `trace-pending` in place of trace errors for drafts | `spec_parse.py` |
| `src/sdlc/workflow/implement.py` | Refusing a draft spec | `traceability/` |
| `src/sdlc/cli/formatters.py` | The `specs` list in JSON output | `traceability/` |
| `src/sdlc/assets/templates/spec.md` | The `**Status:** draft` line | — |

## Test Plan

| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | test_status_line_parsed_with_and_without_date | `draft`; `approved`; `approved 2026-12-20` → status and date |
| UT-002 | REQ-001 | test_status_line_inside_fence_ignored | a `**Status:** draft` example in a fenced block → spec stays approved |
| UT-003 | REQ-002 | test_missing_status_means_approved | spec without the line → `trace-code` ERROR as today |
| UT-004 | REQ-003 | test_bad_status_value_is_error | `**Status:** done` and `approved 20-12-2026` → `spec-status` ERROR, exit 2 |
| UT-005 | REQ-004 | test_draft_reports_trace_pending | draft spec, 3 reqs, no code → one `trace-pending` INFO with counts, exit 0 under `--strict` |
| UT-006 | REQ-004 | test_draft_suppresses_plan_test_uncovered | draft with a planned UT-001 and no test → no `plan-test-uncovered` |
| UT-007 | REQ-005 | test_draft_keeps_structural_findings | draft with a non-EARS requirement and an undefined AC → `ears` and `ac-citation` as today |
| UT-008 | REQ-006 | test_draft_with_code_warns | draft whose key appears in one `IMPLEMENTS:` → `draft-with-code` WARNING, exit 1 under `--strict` |
| IT-001 | REQ-007 | test_implement_refuses_draft_spec | `sdlc implement x` on a draft → exit 2, message names `**Status:**`, no runner started |
| IT-002 | REQ-008 | test_check_json_lists_spec_status | `--json` → `specs[]` with slug, key, status, date for each spec |
| UT-009 | REQ-009 | test_template_has_draft_status_line | shipped template: `**Status:** draft` directly after `**Feature Key:**` |

## Companion delta A: `validator` (key `VAL`)

Written as `.sdlc/specs/validator/quickfix-<ts>.md` in the same change.

### MODIFIED
- `REQ-001` — was: "IF an active, non-exempt requirement has no `IMPLEMENTS:` tag in a source file, THEN the validator SHALL report a `trace-code` ERROR."
- `REQ-001` — now: "IF an active, non-exempt requirement of a non-draft spec has no `IMPLEMENTS:` tag in a source file, THEN the validator SHALL report a `trace-code` ERROR."
- `REQ-002` — was: "IF an active, non-exempt requirement has no `COVERS:` tag in a test file, THEN the validator SHALL report a `trace-test` ERROR."
- `REQ-002` — now: "IF an active, non-exempt requirement of a non-draft spec has no `COVERS:` tag in a test file, THEN the validator SHALL report a `trace-test` ERROR."
- `REQ-020` — now: as today, with "a planned test id is covered by no test file" narrowed to "a planned test id of a non-draft spec is covered by no test file".

## Companion delta B: `skill-prompts` (key `SKILL`)

### ADDED
- `REQ-NNN` (AC-005): The `sdlc-spec` skill SHALL write a new spec with `**Status:** draft` and, only after the user's affirmative, change that line to `**Status:** approved <today>`.
- `REQ-NNN` (AC-005): IF the spec named to `sdlc-implement` is a draft, THEN the skill SHALL stop and recommend `/sdlc-spec <slug>` to approve it.

Also in that change: drop the "expect only `trace-code`/`trace-test` errors" sentence from `sdlc-spec` step 5 and its handoff (a draft is clean now), and update any golden eval case in `evals/golden/sdlc-spec/` that grades that sentence.

## Rules compliance

- RULE-001: the parsing is stdlib `re`.
- RULE-003: every row above must be seen failing first. UT-003 also pins today's behaviour for specs without the line.
- RULE-004: the grammar lives once, in `CONVENTIONS.md` § Feature slugs, EARS & IDs, with one added bullet. Skills point to it.
- RULE-006 (no model in the gate): untouched; status is read from the file.

## Decisions (2026-12-20)

1. Two values only, `draft` and `approved`. `implemented` waits for drift detection.
2. A missing line means approved, so there is no migration and no behaviour change for existing specs.
3. The approver is not recorded in the file: `git log -L` on the status line answers "who" without a field that could be filled in wrongly.
