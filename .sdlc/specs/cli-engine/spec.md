# Feature Spec: Deterministic CLI engine and agent harness

**Feature Key:** CLI

Modular stdlib Python CLI (`src/sdlc/`) and pluggable headless agent harness with zero third-party or framework dependencies. Architecture: [ADR-013](../../docs/adr/ADR-013-deterministic-cli-and-agent-harness.md).

## Requirements

- `REQ-001` (AC-014): WHEN `sdlc check` runs, the engine SHALL execute traceability validation, shape checks, Python declaration-order checks, `Code Layout` checks, prose-rule audit, and any configured map checkers (`.sdlc/map/scripts/run_checkers.py`) over the project's own files only — skipping every directory below the root that holds a `.git` entry, whether a directory or a file — treating every tracked and untracked file as changed when `--diff` names `HEAD` in a repository with no commit yet, returning exit code 0 when clean, 1 on warnings under `--strict`, and 2 on errors.
- `REQ-002` (AC-014): The engine SHALL apply the shipped shape limits when `.sdlc/config.json` declares none — 300 file lines, 50 function lines, 10 requirements per file and per spec, 10 files per directory, 250 lines per steering document and 450 lines per spec (`max_spec_lines`) — report `no-config` whenever no config exists, and report the matching shape warning for anything over a limit unless matched by `shape.allow` with a non-empty reason.
- `REQ-003` (AC-014): WHERE `.sdlc/config.json` enables naming or declaration-order rules — as `sdlc init` writes them — IF a Python, Go, JS/TS, Rust, or Java/C# source file violates one, THEN the engine SHALL report the matching `decl-order` or `naming-*` finding at the configured severity (`error`, `warning` or `info`; an `info` finding is reported and never fails `--strict`; the `standard` preset and the shipped default config set naming to `info` and `strict` keeps `error`), accepting `generate`, `persist`, `flush`, `setup`, `coerce`, `wait` and `import` as action verbs.
- `REQ-004` (AC-014): WHERE a spec declares a `## Code Layout` table, IF a declared path is missing or a tagged source file for that feature sits outside every declared path, THEN the engine SHALL report a `layout-missing` or `layout-undeclared` warning.
- `REQ-005` (AC-014): WHEN `sdlc check` runs over the whole project and `.sdlc/rules.md` exists, IF a non-sentinel `RULE-*` specifies review-only enforcement without an automated tool or command, THEN the engine SHALL report a `rule-prose-only` info finding.
- `REQ-006` (AC-014): WHERE `.sdlc/ratchet.json` exists, the engine SHALL suppress shape or declaration-order warnings at or below baseline while reporting a `ratchet-regression` error on any increase; `sdlc ratchet update` refuses to write a baseline while the run has errors.
- `REQ-007` (AC-014): WHEN `sdlc key claim` or `sdlc promote` runs, the engine SHALL atomically claim unique Feature Keys and deterministically promote a quickfix delta in the shipped template's form or the short form — its `ADDED`/`MODIFIED`/`REMOVED` requirements, whose IDs are `REQ-` followed by an optional capital letter and digits, with those under a `#### Requirements With No In-Code Verification` sub-heading placed in that section, and its `ADDED` Test Delta rows — into `spec.md` without renumbering IDs, writing neither the spec nor the delta when the delta is already promoted, a line is in no form it reads, an ID it adds is already in the spec, or a change has no place in the spec.
- `REQ-008` (AC-015): WHEN `sdlc implement` executes an agent runner, the engine SHALL enforce `.sdlc/` immutability via tool permission policy or post-turn git-diff revert, retry failing checks up to 2 times, and guard against recursive nested agent calls via `SDLC_DEPTH`.
- `REQ-009` (AC-015): WHEN `sdlc review` executes, the engine SHALL run deterministic verification first (in a repository with no commit yet every file counts as new, for the checks, the reviewer's diff and the fingerprint), invoke an isolated fresh-context agent runner, fingerprint the worktree, the content of untracked files included, so a reviewer that edits it fails as `Reviewer Isolation`, compute the verdict (`APPROVE`, `COMMENT`, or `REQUEST CHANGES`) deterministically in Python, and write a review report carrying `## Verification Evidence`, every ERROR and WARNING gate finding and every failed command gate as a `## Findings` row (INFO findings grouped by check), and the name of each rule that set the verdict.
- `REQ-010` (AC-016): The CLI SHALL emit human text or `--json` output for every command, group repeated INFO findings in human text unless `--verbose` is given, answer `--version` with the package name and version, and run with zero runtime framework dependencies.

## Non-Functional Requirements

| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-001 | Core engine runs on Python 3.8+ with stdlib only | zero third-party imports in core | unit tests & `compileall` |

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/__init__.py` | Package facade and version | stdlib |
| `src/sdlc/__main__.py` | `python -m sdlc` entry point | `cli/` |
| `src/sdlc/assets/` | The one copy of everything `sdlc init` and `sdlc map init` install: templates, `CONVENTIONS.md`, `ANNOTATION.md`, `config.json`, and the map bundle | stdlib |
| `src/sdlc/scan_scope.py` | The one rule for which directories belong to the scanned project: skip any directory below the root holding a `.git` entry | stdlib |
| `src/sdlc/spec_status.py` | The one reading of a spec's `**Status:**` line (`draft` or `approved`) and the `specs` summary list (SPECSTATUS) | stdlib |
| `src/sdlc/plan_table.py` | Adding rows to a spec's `## Test Plan` table, each after the last row of its kind | stdlib |
| `src/sdlc/traceability/` | Traceability, EARS, ID-hygiene and coverage engine behind `sdlc validate` | stdlib, `scan_scope.py`, `spec_status.py`, `src/sdlc/artifacts/` |
| `src/sdlc/config/` | Config schema, defaults, stack/linter discovery | stdlib, `scan_scope.py` |
| `src/sdlc/artifacts/` | Spec layout, Feature Key claims, rules parsing, delta promotion | `config/`, `plan_table.py`, `spec_status.py` |
| `src/sdlc/checks/` | Deterministic gates: shape, multi-language declaration order and naming, rules audit, ratchet, traceability adapter, unified runner | `config/`, `artifacts/`, `traceability/`, `scan_scope.py` |
| `src/sdlc/agents/` | `AnyAgentRunner` contract and headless CLI subprocess runner (`zrb`, `claude`, `codex`, `agy`) | `config/` |
| `src/sdlc/workflow/` | Deterministic `init`, `implement`, and `review` orchestrators | `config/`, `checks/`, `artifacts/`, `agents/`, `traceability/`, `spec_status.py` |
| `src/sdlc/cli/` | Argument parsing, per-command parsers and handlers, text/JSON formatting, exit-code dispatch | `config/`, `checks/`, `artifacts/`, `workflow/`, `traceability/`, `garden/`, `map/` |

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| CLI | `sdlc check` | `[--root DIR] [--feature SLUG] [--strict] [--json] [--with-tests]` | Findings text or JSON; exit `0`/`1`/`2` | none |
| CLI | `sdlc init` / `sdlc key claim` / `sdlc promote` / `sdlc ratchet update` | subcommand flags + `[--json]` | Text or JSON summary; exit `0`/`2` | explicit `--yes` for mutating promote |
| CLI | `sdlc implement` / `sdlc review` | `<slug> [--runner auto\|zrb\|claude\|codex\|agy] [--json]` | Execution / review report; exit `0`/`1`/`2`/`3` | `SDLC_DEPTH` recursion guard |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Validation or gate error | exit 2 | Structured findings (text or JSON) |
| Warnings under `--strict` | exit 1 | Structured findings |
| Nested agent recursion blocked | exit 3 | Plan-only context and guidance |

## Correctness

- **Validation:** Every config option, key claim, delta promotion, and ratchet baseline is validated before mutating files.
- **Uniqueness:** Feature Key claims fail when a key already exists for a different slug.
- **Idempotency:** `sdlc check` and `sdlc init` never mutate project-owned templates or existing config files.

## Entities

See `.sdlc/requirements/entity-dictionary.md` — Specs, Requirements, Findings, Rules, and Review Reports.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` using `tests/harness.py`.*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-001 | `case_check_combines_traceability_shape_order_and_map_checkers` | synthetic repo with spec, code, and map | exit code and combined findings match worst severity |
| UT-002 | REQ-002 | `case_shape_checks_flag_length_fanout_requirements_and_honor_allow` | synthetic oversized files and flat dir | warnings fire; `shape.allow` suppresses with INFO |
| UT-003 | REQ-003 | `case_python_ast_order_flags_public_after_private_in_module_and_class` | Python module & class with public after `_helper` | `decl-order` warning with exact line; clean code passes |
| UT-004 | REQ-004 | `case_layout_check_flags_missing_and_undeclared_paths` | spec with `## Code Layout` and tagged files | `layout-missing` and `layout-undeclared` fire |
| UT-005 | REQ-005 | `case_rules_audit_flags_review_only_rules_and_skips_sentinel` | `.sdlc/rules.md` with automated, review-only, and RULE-999 | `rule-prose-only` INFO only on review-only rule |
| UT-006 | REQ-006 | `case_ratchet_suppresses_baseline_and_errors_on_regression` | `.sdlc/ratchet.json` + violations at/above baseline | baseline suppressed; +1 triggers `ratchet-regression` ERROR |
| UT-007 | REQ-007 | `case_key_claim_and_quickfix_promotion_are_deterministic` | duplicate key claim; ADDED/MODIFIED/REMOVED delta | collision errors; promotion updates spec and archives delta |
| UT-008 | REQ-008 | `case_implement_workflow_reverts_sdlc_edits_retries_and_guards_depth`, `case_implement_preserves_uncommitted_sdlc_files_while_reverting_agent_edits` | mock runner that mutates `.sdlc/` alongside pre-existing uncommitted `.sdlc/` files | only agent mutations are reverted, uncommitted user `.sdlc/` files survive, retry succeeds, `SDLC_DEPTH` blocks recursion |
| UT-009 | REQ-009 | `case_review_workflow_runs_checks_isolates_runner_and_maps_verdict` | mock fresh runner + failing/passing checks | verdict mapped deterministically in Python; report has `## Verification Evidence` |
| UT-010 | REQ-010 | `case_cli_json_output_runs_with_stdlib_only` | `sdlc check --json` | valid JSON output with zero third-party or framework imports |
| UT-011 | REQ-010 | `case_cli_reports_its_version` | `sdlc --version`, run from the source tree | exit 0 and a line starting `zrb-sdlc-skill ` |
| UT-012 | REQ-001 | `case_a_file_with_a_nul_byte_is_skipped_not_fatal` | Python source holding a NUL byte with shape checks on | the gate returns its documented exit code instead of a traceback |
| UT-013 | REQ-006 | `case_feature_check_honors_ratchet_baseline_and_catches_regression` | ratcheted legacy file-length warning + `--feature demo --strict` | baseline stays clean under `--feature`; adding a second oversized file exits 2 |
| UT-014 | REQ-002 | `case_shape_limits_apply_with_no_config_and_say_so` | project with no `.sdlc/config.json` and one oversized source file | `file-length` warning, `no-config` INFO, exit 1 under `--strict` and 0 without it |
| UT-015 | REQ-003 | `case_house_style_rules_stay_opt_in` | project with no `.sdlc/config.json` | shape measured; `naming` and `decl-order` silent until a config enables them |
| UT-016 | REQ-002 | `case_animation_and_model_files_are_not_measured` | `.vrma` and `.glb` files over the limit | no `file-length` finding for either |
| UT-017 | REQ-009 | `case_an_agent_that_stays_silent_is_stopped_at_its_idle_budget`, `case_a_stopped_agent_takes_its_children_with_it` | stub `agy` that sleeps silently; one that spawns a grandchild | exit 124 with `provenance: timeout` at the budget; the grandchild cannot write after the kill |
| UT-018 | REQ-009 | `case_an_agent_that_keeps_printing_outlives_its_idle_budget`, `case_the_idle_budget_is_read_from_the_environment` | stub `agy` printing every 0.3s against a 1s budget; `SDLC_AGENT_IDLE_TIMEOUT` set, unset, and unusable | the slow run finishes with exit 0 and its full output; the budget honours the variable and falls back to the default |
| UT-019 | REQ-007 | `case_promote_applies_the_shipped_template_form` | a delta in the template's form: `— now:`, `— reason:`, an exempt ADDED REQ, UT and IT Test Delta rows, a modified test; then one naming a missing REQ | the spec changes as listed, each row lands after its kind, the modified test is named to edit by hand; the missing REQ refuses and writes nothing |
| UT-020 | REQ-007 | `case_a_change_promote_cannot_place_writes_nothing`, `case_requirements_as_the_last_section_still_gets_added_ids`, `case_a_keyed_id_in_a_dash_line_is_read` | an ADDED REQ with no `## Requirements`; an ADDED ID already present; a delta already promoted; a dash line under ADDED; a keyed REMOVED line; `## Requirements` last; `X:REQ-001 — now:` | each refusal names its reason and leaves spec and delta byte-identical; the last-section ADDED lands; the keyed line changes REQ-001 |
| UT-021 | REQ-001, REQ-009 | `case_diff_check_with_no_commit_counts_every_file_as_changed`, `case_review_with_no_commit_reads_the_working_tree` | `git init` with a staged and an untracked file, no commit | no `diff-scope`; both files measured; the reviewer's prompt shows both; a reviewer that edits a tracked file is `-mutated` |
| UT-022 | REQ-009 | `case_a_reviewer_that_changes_an_untracked_file_fails_isolation`, `case_a_cache_in_a_skipped_directory_does_not_fail_isolation`, `case_a_large_file_rewritten_with_its_size_and_time_kept_fails_isolation` | a committed project with an untracked source file and one under `node_modules/` | a reviewer rewriting the source file or creating one is `-mutated` and REQUEST CHANGES; touching `node_modules/` is not; a same-size rewrite with its mtime restored, read in chunks, is `-mutated` |

### Integration Tests
| ID | Req | Test Name | Setup | Assertion |
|----|-----|-----------|-------|-----------|
| IT-001 | NFR-001 | `case_zipapp_bundle_runs_standalone_checks` | zipapp built from `src/sdlc` | runs clean in subprocess with stdlib only |

### End-to-End Tests
N/A — live LLM invocation is graded manually via `evals/run.py`.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Validation | UT-002, UT-004, UT-006 | invalid config/layout/ratchet caught |
| Uniqueness | UT-007 | duplicate key claim rejected |
| Idempotency | UT-001, UT-010 | read-only checks leave tree unchanged |

### Test Data Strategy
- **Fixtures**: synthetic temporary directories via `tempfile.TemporaryDirectory()`.
- **Synthetic data**: minimal specs, source files, and mock `AnyAgentRunner` stubs.
- **Cleanup**: automatic temp-directory cleanup.
