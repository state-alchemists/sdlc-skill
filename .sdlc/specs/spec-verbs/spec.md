# Feature Spec: Spec verbs

**Feature Key:** SPECV
**Status:** approved 2026-12-20

## Why

A new spec today is a skeleton a model writes by hand: it claims a key with one command, copies the template with another, and forgets the `**Status:**` line or leaves placeholders in. A quickfix delta needs a timestamp from `date`, the slug, the key and the next free ID, each worked out by hand. Approval is a hand edit of one line with a date the model has to guess. Each of these is deterministic, so each becomes one verb that is right by construction.

## Requirements

- `REQ-001` (AC-010): WHEN `sdlc spec new <slug> --key <KEY>` runs for a slug with no spec, the CLI SHALL write `.sdlc/specs/<slug>/spec.md` from the spec template with the title, the key and today filled in, `**Status:** draft` on the line after `**Feature Key:**`, and every other placeholder left for the author.
- `REQ-002` (AC-002): WHEN `sdlc spec new` writes a spec, the CLI SHALL claim the Feature Key for the slug, counting a key already claimed for that slug as claimed.
- `REQ-003` (AC-002): IF a spec for the slug exists, or the key is claimed for another slug, THEN `sdlc spec new` SHALL exit 2 and write nothing, naming `sdlc spec delta <slug>` for an existing spec and the owning slug for a claimed key.
- `REQ-004` (AC-010): WHEN `sdlc spec delta <slug>` runs for a slug with a spec, the CLI SHALL write `quickfix-<UTC timestamp>.md` beside the spec from the quickfix template with the date, slug and key filled in and `**Promoted**: no — kept standalone`, printing the next free `REQ-*` ID.
- `REQ-005` (AC-010): IF no spec exists for the slug, THEN `sdlc spec delta` SHALL exit 2 and write nothing, naming `sdlc spec new`.
- `REQ-006` (AC-005): WHEN `sdlc spec approve <slug>` runs, the CLI SHALL set the status line to `**Status:** approved <today>`, adding the line under the Feature Key line when the spec has none.
- `REQ-007` (AC-005): IF a spec still holds a `{{` placeholder outside code, a row of its `## Imported IDs` table with a Note, or the validator reports an ERROR located in that spec that is not a `trace-code` or `trace-test` finding, THEN `sdlc spec approve` SHALL exit 2 and write nothing, naming each problem.
- `REQ-008` (AC-005): WHEN `sdlc spec approve` runs on a spec that is already approved, the CLI SHALL leave the file unchanged and exit 0.
- `REQ-009` (AC-016): WHEN `--dry-run` is given to `sdlc spec new` or `sdlc spec delta`, the CLI SHALL print each file it would write and claim, writing and claiming nothing.
- `REQ-010` (AC-016): WHEN `--json` is given to a `sdlc spec` verb, the CLI SHALL print one JSON object with `ok` and `message`, plus the path, slug and key the verb worked on.

## Design & Contracts

### CLI

| Verb | Request | Writes | Exit |
|------|---------|--------|------|
| `sdlc spec new` | `<slug> --key KEY [--name "Title"] [--dry-run] [--json] [--root DIR]` | `.sdlc/keys/<KEY>`, `.sdlc/specs/<slug>/spec.md` | `0`, or `2` when the spec exists or the key belongs to another slug |
| `sdlc spec delta` | `<slug> [--dry-run] [--json] [--root DIR]` | `.sdlc/specs/<slug>/quickfix-<UTC timestamp>.md` | `0`, or `2` when no spec exists |
| `sdlc spec approve` | `<slug> [--json] [--root DIR]` | the `**Status:**` line of `spec.md` | `0`, or `2` with the problems named |

- **Templates:** a verb renders the project copy under `.sdlc/templates/` and, when the project has none, the copy shipped in the package, so a project that edited its template keeps it.
- **Placeholders:** the title (`{{FEATURE_NAME}}`), the key (`{{KEY}}`) and `{{TODAY}}` are filled; in a delta, `{{TODAY}}`, `{{slug}}`, `{{KEY}}` and the `Promoted` choice. Every other `{{…}}` is the author's. Inline code spans and fenced blocks are not placeholders, so a spec may quote `{{` when it talks about templates. The exception is the first cell of a `## Code Layout` row, where the backticked path is the thing to fill in: `` `{{path/to/module/}}` `` blocks approval.
- **Why approve ignores `trace-code` and `trace-test`:** approving a spec before code exists is the point of the draft-then-approve flow. Every other ERROR located in the spec (a duplicate ID, an unknown AC, a malformed status line) means the spec is not ready to approve.
- **The next free ID** comes from `status/feature.py:get_feature_status`, which already counts the unpromoted deltas. No second count.
- **Timestamps:** the delta name uses UTC (`%Y-%m-%dT%H-%M-%SZ`); the date in documents is the local date, the one `date` prints.
- **Not in scope:** `sdlc tag` and ID ranges (later tracks of this phase).

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/artifacts/spec_verbs.py` | The three verbs: render, write, approve; the placeholder scan | stdlib, `keys.py`, `config/`, `spec_status.py` |
| `src/sdlc/cli/commands/artifacts.py` | The `sdlc spec` parsers and handlers | `artifacts/`, `spec_verbs.py`, `checks/`, `config/`, `status/`, `traceability/` |

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` in `tests/test_sdlc_spec_verbs.py`.*

| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | `case_new_writes_a_draft_from_the_template` | title, key and date filled; `**Status:** draft` directly after the key line; `{{trigger}}` and the other placeholders still there |
| UT-002 | REQ-002 | `case_new_claims_the_key` | `.sdlc/keys/<KEY>` holds the slug; a key already claimed for this slug, with no spec yet, is accepted |
| UT-003 | REQ-003 | `case_new_refuses_an_existing_spec_or_a_claimed_key` | exit 2 both times, nothing written, the message names `sdlc spec delta` / the owning slug |
| UT-004 | REQ-001, REQ-004 | `case_project_template_wins_over_the_shipped_one` | a project `.sdlc/templates/spec.md` and `quickfix.md` with a marker line → the marker is in the new spec and the new delta; without them the shipped templates are used |
| UT-005 | REQ-004 | `case_delta_writes_a_stamped_quickfix_and_prints_the_next_id` | file `quickfix-<UTC>.md` beside the spec, `**Promoted**: no — kept standalone`, key and slug filled, next ID printed and counting an unpromoted delta |
| UT-006 | REQ-005 | `case_delta_without_a_spec_names_spec_new` | exit 2, nothing written, message names `sdlc spec new` |
| UT-007 | REQ-006 | `case_approve_sets_the_status_adding_the_line` | draft → `approved <today>`; a spec with no status line gets one under the key line |
| UT-008 | REQ-007 | `case_approve_refuses_placeholders_and_non_trace_errors`, `case_approve_refuses_an_imported_requirement_with_a_note` | a `{{x}}` in prose → exit 2 naming its line; a duplicate ID → exit 2 naming `dup-id`; a `{{path}}` in a Code Layout path cell → exit 2; an `## Imported IDs` row with a Note → exit 2 naming the row, an empty Note approves; trace errors alone, and `{{` in a code span in prose, do not block |
| UT-009 | REQ-008 | `case_approving_an_approved_spec_changes_nothing`, `case_an_indented_approved_line_is_left_alone` | file bytes identical, exit 0, also for an indented status line |
| UT-010 | REQ-009 | `case_dry_run_writes_and_claims_nothing` | `new` and `delta` with `--dry-run` → output lists the paths, the tree and `.sdlc/keys/` unchanged |
| UT-011 | REQ-010 | `case_json_output_carries_ok_and_the_path`, `case_approve_json_names_the_spec` | each verb with `--json` → `ok`, `message`, and `path`, `slug`, `key` |

## Rules compliance

- RULE-001: stdlib only (`re`, `datetime`, `pathlib`).
- RULE-003: every row above is to be seen failing against the parent source.
- RULE-004: the templates are read from the package assets; nothing is copied.
- RULE-006 (no model in the gate): untouched; every verb is deterministic.
