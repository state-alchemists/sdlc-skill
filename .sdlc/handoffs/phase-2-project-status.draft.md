# Feature Spec: Project status and next step (DRAFT for approval)

**Feature Key:** STATUS *(proposed; claim with `sdlc key claim STATUS project-status` on approval)*

*Draft, 2026-12-20. Kept here, not under `.sdlc/specs/`, because a spec with no code yet makes `sdlc check --strict` fail with `trace-code` errors. The spec `Status:` feature, which lands before this one, removes that problem. Then: move this file to `.sdlc/specs/project-status/spec.md`, claim the key, and drop this note. AC-018 is already in the brief, unticked.*

## Requirements

- `REQ-001` (AC-018): WHEN `sdlc status` runs, the engine SHALL classify the project into every matching state from the fixed set `foreign`, `empty`, `untraced`, `scaffolded`, `drafted`, `approved`, `partial`, `green`, using the rules in the State table below.
- `REQ-002` (AC-018): WHEN `sdlc status` runs, the engine SHALL report exactly one next step, taken from the highest-precedence matching state, as a skill name, its literal arguments and a one-sentence reason.
- `REQ-003` (AC-018): WHEN `sdlc status` runs, the engine SHALL report each foreign spec location with its kind (`kiro`, `speckit`, `openspec` or `sdlc-legacy`) and path, using the Foreign layouts table below.
- `REQ-004` (AC-018): WHEN `sdlc status` runs, the engine SHALL report as facts the counts of source files, test files, traced source files and specs per spec status, and `tests_run: false`, printing "tests not run" in text output, because status never runs `commands.test`.
- `REQ-005` (AC-016): WHEN `sdlc status --json` runs, the engine SHALL emit one JSON object with the keys `version`, `state`, `facts`, `next`, `then` and `read`, as specified under Design & Contracts.
- `REQ-006` (AC-018): WHEN `sdlc status --next` runs, the engine SHALL print only the next-step action block in the Session handoff format of `CONVENTIONS.md`, with every slug resolved.
- `REQ-007` (AC-018): WHEN `sdlc status --feature <slug>` runs, the engine SHALL report whether a new spec or a delta applies, the next free `REQ-*` ID across `spec.md` and its unpromoted quickfix deltas, and the feature's key.
- `REQ-008` (AC-018): The `sdlc status` command SHALL leave the working tree byte-identical.
- `REQ-009` (AC-018): The `sdlc status` command SHALL exit 0 in every state, so that `sdlc check` stays the only gate.

## Design & Contracts

### State table (precedence order, first match picks `next`)

Skill names are today's. The Phase 4 renames update this table only.

| # | State | Rule | `next` |
|---|-------|------|--------|
| 1 | `foreign` | Any row of the Foreign layouts table matches | `sdlc-init` when `.sdlc/templates/` is absent (scaffolding only), else `sdlc-adopt` |
| 2 | `empty` | No source file and no `.sdlc/config.json` | `sdlc-init` |
| 3 | `untraced` | Source files exist and no spec exists | `sdlc-init` when `.sdlc/config.json` is absent, else `sdlc-adopt` |
| 4 | `scaffolded` | `.sdlc/config.json` exists, no spec exists, no source file | `sdlc-plan` when `problem-brief.md` is absent, else `sdlc-spec` |
| 5 | `drafted` | A spec has `**Status:** draft` | `sdlc-spec <slug>` |
| 6 | `approved` | A spec has no `IMPLEMENTS:` tag for its key anywhere | `sdlc-implement <slug>` |
| 7 | `partial` | A spec has tags for its key and `sdlc check --feature <slug>` reports errors | `sdlc-implement <slug>` |
| 8 | `green` | `sdlc check --strict` (without `--with-tests`) is clean | `sdlc-review` when `git status --porcelain` is non-empty; otherwise none |

- Several specs in one state → the alphabetically first slug wins `next`; the others go to `then` (at most 3 entries).
- Until spec `Status:` exists (a separate Phase 2 feature), state 5 never matches and every spec counts as approved.
- States 7–8 reuse the check engine in-process (`checks/runner.py`). They never shell out and never run `commands.*`.

### Foreign layouts

| Kind | Detected by (content, never by directory name alone) |
|------|------------------------------------------------------|
| `kiro` | `.kiro/specs/<name>/requirements.md` |
| `speckit` | A `.specify/` directory at the root; its specs are the `specs/<name>/spec.md` files beside it |
| `openspec` | `openspec/specs/<capability>/spec.md` |
| `sdlc-legacy` | Everything `get_legacy_artifacts()` (`traceability/config.py`) already reports, minus the paths claimed by `speckit` |

Without `.specify/`, a plain `specs/<name>/spec.md` stays `sdlc-legacy`, as it is today: sibling `plan.md`/`tasks.md` files alone are not proof. Detection only. Importers are Phase 4.

### JSON (`--json`)

```json
{
  "version": 1,
  "state": ["foreign", "untraced"],
  "facts": {"source": 9, "tests": 4, "traced": 0,
            "specs": {"draft": 0, "approved": 0}, "tests_run": false,
            "foreign": [{"kind": "kiro", "path": ".kiro/specs/payments"}]},
  "next": {"skill": "sdlc-init", "args": [], "why": "1 spec lives outside .sdlc/ and nothing is scaffolded"},
  "then": ["sdlc-adopt"],
  "read": ["CONVENTIONS.md#legacy-layout"]
}
```

`next` is `null` when nothing is due. `read` names the `CONVENTIONS.md` sections the next skill needs. It becomes `sdlc rules <topic>` once that command exists (Phase 3).

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/status/facts.py` | Counting source, test, traced files and specs | `config/`, `traceability/` |
| `src/sdlc/status/foreign.py` | The Foreign layouts table | `traceability/` |
| `src/sdlc/status/route.py` | The State table: classification, precedence, `next`/`then`/`read` | `checks/`, `status/facts.py`, `status/foreign.py` |
| `src/sdlc/cli/commands/status.py` | Parser, text and JSON output, `--next`, `--feature` | `status/` |

## Test Plan

| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | test_status_classifies_each_state | one fixture per state → exactly the expected state list |
| UT-002 | REQ-002 | test_status_next_follows_precedence | fixture matching `foreign` and `untraced` → `next` from `foreign`, `untraced` in `then` |
| UT-003 | REQ-003 | test_status_detects_foreign_kinds | kiro, speckit, openspec, legacy fixtures → kind and path each |
| UT-004 | REQ-003 | test_status_speckit_needs_specify_dir | `specs/x/spec.md` with `plan.md` → `sdlc-legacy`; add `.specify/` → `speckit` |
| UT-005 | REQ-004 | test_status_counts_facts | known tree → exact counts and `tests_run` false |
| IT-001 | REQ-005 | test_status_json_schema | `--json` output has exactly the six keys and types |
| IT-002 | REQ-006 | test_status_next_block_resolves_slugs | `--next` output contains no `<slug>` placeholder |
| UT-006 | REQ-007 | test_status_feature_next_free_id | spec with REQ-001..003 plus a delta adding REQ-004 → next free is REQ-005 |
| IT-003 | REQ-008 | test_status_is_read_only | tree fingerprint (as `workflow/isolation.py`) identical before and after |
| IT-004 | REQ-009 | test_status_exit_zero_everywhere | every state fixture → exit 0 |

## Not in this spec

- The `/sdlc` router skill and switching every skill's handoff to `sdlc status --next`. That is a `skill-prompts` change, specced after this one lands.
- Spec `**Status:**` (draft / approved / implemented) and treating draft trace errors as status rather than errors. Separate Phase 2 spec.
- `fix:` hints on findings. Separate Phase 2 spec.

## Decisions (2026-12-20)

1. **Foreign formats:** detect only unambiguous markers (above). Test fixtures come from real public repositories, such as each tool's own example specs, never written from memory.
2. **Drift:** `partial` covers it for now. Real drift detection needs suspect links (brief open question 2) and is a later feature.
3. **Tests:** status never runs `commands.test`, and says so in `facts.tests_run` and in its text output.
