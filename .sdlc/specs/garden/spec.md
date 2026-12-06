# Feature Spec: Garden weeds

**Feature Key:** GARDEN

A recorded correction becomes a check. A weed is one anti-pattern that a reviewer or agent noticed, with the gate that now prevents it and a count that may only fall. Architecture: [ADR-013](../../docs/adr/ADR-013-deterministic-cli-and-agent-harness.md).

## Requirements

- `REQ-001` (AC-014): WHEN `sdlc weed add` is given a symptom, evidence, and gate, the CLI SHALL append a weed to `.sdlc/weeds.json` with a stable `WEED-NNN` id, `open` status, and the opening date.
- `REQ-002` (AC-014): IF a weed with the same symptom already exists, THEN `sdlc weed add` SHALL name the existing id and write nothing.
- `REQ-003` (AC-014): WHEN `sdlc weed close <id>` runs, the CLI SHALL mark that weed `pruned`, record the closing date, and keep the record.
- `REQ-004` (AC-014): WHEN `sdlc weed list` runs, the CLI SHALL print each weed's id, status, gate, and evidence, filterable by status, as text or `--json`.
- `REQ-005` (AC-014): WHEN `sdlc check` runs over the whole project and `.sdlc/weeds.json` exists, the engine SHALL report `garden-debt` INFO with the number of open weeds.
- `REQ-006` (AC-014): WHERE `shape.check_excuse_comments` is enabled, IF a non-tag comment (line or block) contains an excuse phrase (`for now`, `temporary`, `workaround`, `should be fine`, `probably`, `in theory`), THEN the engine SHALL report `comment-excuse` at the configured severity.

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/garden/` | Weed record, JSON store, open-debt summary | stdlib |
| `src/sdlc/cli/commands/weed.py` | `sdlc weed add/list/close` argument handling | `garden/` |
| `src/sdlc/checks/comments.py` | Restating comments, comment density, and excuse phrases | `config/` |

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| CLI | `sdlc weed add` | `<symptom> --evidence PATH[:LINE] --gate CHECK [--json]` | The stored weed, or the duplicate's id | none |
| CLI | `sdlc weed list` | `[--status open\|pruned] [--json]` | One line per weed, or JSON | none |
| CLI | `sdlc weed close` | `<id> [--json]` | Confirmation, or an unknown-id error | none |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Malformed or unreadable `.sdlc/weeds.json` | exit 2 | The path and the parse error |
| Unknown weed id, or empty symptom/evidence/gate | exit 2 | What was missing |
| Duplicate symptom | exit 0 | The existing id, no write |

## Correctness

- **Validation:** symptom, evidence, and gate are non-empty before any write.
- **Uniqueness:** ids are sequential per file and never reused; a duplicate symptom is refused.
- **Idempotency:** `weed list` and `sdlc check` never mutate the file; `weed close` on a pruned weed changes nothing.

## Entities

See `.sdlc/requirements/entity-dictionary.md` — Weed, Findings, Review Reports.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` using `tests/harness.py`.*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-001 | `case_weed_add_stores_an_open_weed_with_a_stable_id` | add with symptom/evidence/gate | `WEED-001`, status `open`, date written |
| UT-002 | REQ-002 | `case_weed_add_refuses_a_duplicate_symptom` | add the same symptom twice | message names `WEED-001`; file unchanged |
| UT-003 | REQ-003 | `case_weed_close_marks_pruned_and_keeps_the_record` | close `WEED-001` | status `pruned`, close date set, record kept |
| UT-004 | REQ-004 | `case_weed_list_filters_by_status_and_emits_json` | two weeds, one pruned; `--status open`; `--json` | only the open weed; valid JSON |
| UT-005 | REQ-005 | `case_check_reports_open_garden_debt` | project with one open weed, `sdlc check` | `garden-debt` INFO naming 1 open weed |
| UT-006 | REQ-006 | `case_comment_excuse_is_flagged_and_a_constraint_is_not` | `# for now` vs `# why: retry cap` | `comment-excuse` only on the excuse |
| UT-007 | REQ-006 | `case_block_comment_excuse_inside_string_literal_is_ignored` | `const text = "/* temporary workaround */";` | no `comment-excuse` finding |
| UT-008 | REQ-006 | `case_comment_excuse_warnings_are_ratchetable` | legacy `# temporary workaround` pinned via `sdlc ratchet update`, then a second added | baseline stays clean under `--strict`; adding another exits 2 |

### Integration Tests
N/A — the CLI handlers are exercised through the same module as the store.

### End-to-End Tests
N/A — no live agent invocation.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Validation | UT-001, UT-002 | empty fields and duplicates refused |
| Uniqueness | UT-002 | no second weed for one symptom |
| Idempotency | UT-003, UT-004 | close is idempotent; list/check read-only |

### Test Data Strategy
- **Fixtures**: temporary project directories with a written `.sdlc/weeds.json`.
- **Synthetic data**: one or two weeds per case; fixed dates passed to the store.
- **Cleanup**: automatic temp-directory cleanup.
