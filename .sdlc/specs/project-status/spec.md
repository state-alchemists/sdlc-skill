# Feature Spec: Project status and next step

**Feature Key:** STATUS
**Status:** approved 2026-12-20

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
- `REQ-010` (AC-018): WHEN `sdlc init` finds a foreign layout, the CLI SHALL name each one and `/sdlc-adopt` as the next step in its output.

## Design & Contracts

### State table (precedence order, first match picks `next`)

Skill names are today's. The Phase 4 renames update this table only.

| # | State | Rule | `next` | `read` |
|---|-------|------|--------|--------|
| 1 | `foreign` | Any row of the Foreign layouts table matches | `sdlc-init` when `.sdlc/templates/` is absent (scaffolding only), else `sdlc-adopt` | `legacy-layout` |
| 2 | `empty` | No source file, no `.sdlc/config.json`, and no spec anywhere (SDLC or foreign) | `sdlc-init` | `artifact-paths` |
| 3 | `untraced` | Source files exist and no spec exists | `sdlc-init` when `.sdlc/config.json` is absent, else `sdlc-adopt` | `legacy-layout` |
| 4 | `scaffolded` | `.sdlc/config.json` exists, no spec exists, no source file | `sdlc-plan` when `problem-brief.md` is absent, else `sdlc-spec` | `dates--approval-tiers`, `feature-slugs-ears--ids` |
| 5 | `drafted` | A spec has `**Status:** draft` | `sdlc-spec <slug>` | `feature-slugs-ears--ids` |
| 6 | `approved` | A spec that is not a draft, and has a requirement that is not exempt from `IMPLEMENTS:`, has no `IMPLEMENTS:` tag for its key anywhere | `sdlc-adopt` when untagged source files sit under its Code Layout paths, or anywhere when it declares none; else `sdlc-implement <slug>` | `code-shape` |
| 7 | `partial` | A spec that is not a draft has tags for its key and `sdlc check --feature <slug>` reports errors | `sdlc-implement <slug>` | `code-shape` |
| 8 | `green` | No other state matches, and `sdlc check --strict` (without `--with-tests`) is clean | `sdlc-review`, with no argument (it reviews the uncommitted changes), when `git status --porcelain` is non-empty; otherwise none | `review-independence` |

`read` entries are `CONVENTIONS.md` section anchors (GitHub style, `#` omitted in the table); each must name a real heading.
- Several specs in one state → the alphabetically first slug wins `next`; the others go to `then` (at most 3 entries).
- States 7–8 reuse the check engine in-process (`checks/runner.py`), with the map checkers and external gates off: status runs nothing the project owns and never runs `commands.*`. The one subprocess is the read-only `git status --porcelain` of state 8; outside a git repository the tree counts as clean.
- A spec under `specs/<name>/` that a `speckit` row claims is foreign, not an SDLC spec: it is not counted in `facts.specs` and does not end the "no spec exists" rules.
- A `speckit` row exists per `specs/<name>/spec.md` beside `.specify/`; a `.specify/` with no such spec is not a spec location, so it reports nothing.
- `then` lists, in state order and without repeats, the `next` of every other matching state and the same-state specs after the first, as `<skill> <args>` strings, at most 3.
- `green` is exclusive: it never appears beside another state, so `green` reads as "nothing left to do".
- The `why` of a foreign step counts each kind, as in `1 Kiro spec and 2 legacy SDLC paths live outside .sdlc/`, and text output agrees in number (`1 test file`).
- `sdlc status --feature <slug>` adds a seventh key, `feature`, to the JSON object: `{"slug", "applies": "spec"|"delta", "key", "next_req"}`. `applies` is `spec` when no spec exists for the slug, else `delta`. `key` is the spec's Feature Key, or null. `next_req` is one above the highest `REQ-N` named in `spec.md` (active or REMOVED) or in an unpromoted delta's ADDED section, as `REQ-NNN`.
- `--next` with nothing due prints `Next:` and `  nothing due`.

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
| `src/sdlc/status/facts.py` | Counting source, test, traced files and specs | `checks/`, `traceability/` |
| `src/sdlc/status/feature.py` | `--feature`: new spec or delta, next free `REQ-*` ID, key | `artifacts/`, `traceability/` |
| `src/sdlc/status/foreign.py` | The Foreign layouts table | `traceability/` |
| `src/sdlc/status/route.py` | The State table: classification, precedence, `next`/`then`/`read` | `config/`, `checks/`, `status/facts.py`, `status/foreign.py` |
| `src/sdlc/cli/commands/status.py` | Parser, text and JSON output, `--next`, `--feature` | `status/route.py`, `status/feature.py`, `checks/`, `cli/formatters.py` |
| `src/sdlc/workflow/init_project.py` | The `foreign` list `sdlc init` reports (the scaffolding itself is CLI's) | `config/`, `status/foreign.py`, `traceability/` |

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` in `tests/test_sdlc_status.py`. Foreign fixtures are real files from public repositories, listed with repository, commit and licence in `tests/fixtures/foreign/SOURCES.md`.*

| ID | Req | Test Name | Scenario / Assertion |
|----|-----|-----------|----------------------|
| UT-001 | REQ-001 | `case_status_classifies_each_state`, `case_status_skips_a_spec_with_nothing_to_implement` | one fixture per state → exactly the expected state list (`green` alone, never beside another state; an empty git repo is `empty`, not `green`; a tree with a spec is not `empty`); a spec whose requirements are all exempt is never `approved`; `green` with a dirty tree → `sdlc-review` with no args |
| UT-002 | REQ-002 | `case_status_next_follows_precedence` | fixture matching `foreign` and `untraced` → `next` from `foreign`, `untraced`'s step in `then` |
| UT-003 | REQ-003 | `case_status_detects_foreign_kinds`, `case_status_names_foreign_specs_by_kind` | real Kiro, Spec Kit, OpenSpec and legacy fixtures → kind and path each |
| UT-004 | REQ-003 | `case_status_speckit_needs_specify_dir` | real `specs/x/spec.md` with `plan.md` → `sdlc-legacy`; add `.specify/` → `speckit` |
| UT-005 | REQ-004 | `case_status_counts_facts` | known tree → exact counts and `tests_run` false; text output says "tests not run" |
| IT-001 | REQ-005 | `case_status_json_schema` | `--json` output has exactly the six keys and types |
| IT-002 | REQ-006 | `case_status_next_block_resolves_slugs` | `--next` output contains no `<slug>` placeholder |
| UT-006 | REQ-007 | `case_status_feature_next_free_id` | spec with REQ-001..003 plus a delta adding REQ-004 → next free is REQ-005 |
| IT-003 | REQ-008 | `case_status_is_read_only` | tree fingerprint (as `workflow/isolation.py`) identical before and after |
| IT-004 | REQ-009 | `case_status_exit_zero_everywhere`, `case_status_survives_a_failing_check_engine` | every state fixture; a check engine that raises | exit 0; a raising engine routes to `/sdlc-implement` |
| IT-005 | REQ-010 | `case_init_names_foreign_layouts_and_adopt` | Kiro fixture plus `docs/product.md`; `init` text and `--json --dry-run` | each layout and `/sdlc-adopt` named; JSON `foreign` lists `kiro` and `sdlc-legacy`, and `next` is `/sdlc-adopt` |
| UT-007 | REQ-002 | `case_status_read_anchors_name_real_headings` | every `read` entry names a heading of the shipped `CONVENTIONS.md` |
| UT-008 | REQ-001 | `case_approved_spec_over_untagged_code_routes_to_tagging` | an approved spec with untagged `src/shop/core.py`: no layout; layout `src/shop/`; layout `src/billing/` | `sdlc-adopt`, `sdlc-adopt`, `sdlc-implement`; the state stays `approved` |

## Not in this spec

- The `/sdlc` router skill and switching every skill's handoff to `sdlc status --next`. That is a `skill-prompts` change, specced after this one lands.
- An `implemented` spec status. Later, with drift detection.
- `fix:` hints on findings. Separate Phase 2 spec.

## Decisions (2026-12-20)

1. **Foreign formats:** detect only unambiguous markers (above). Test fixtures come from real public repositories (Kiro: `sebsto/wispr`; Spec Kit: `neo4j-labs/arrows.app`; OpenSpec: `Fission-AI/OpenSpec`), never written from memory.
2. **Drift:** `partial` covers it for now. Real drift detection needs suspect links (brief open question 2) and is a later feature.
3. **Tests:** status never runs `commands.test`, and says so in `facts.tests_run` and in its text output.
