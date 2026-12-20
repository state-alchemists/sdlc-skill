# Feature Spec: Code map under `.sdlc/`

**Feature Key:** MAP

The map's artifacts live with every other project artifact, and the bundle that installs them ships inside the `sdlc` package. Architecture: [ADR-014](../../docs/adr/ADR-014-one-installed-engine.md).

## Requirements

- `REQ-001` (AC-014): WHEN `sdlc map init` runs, the CLI SHALL copy every missing map asset into `.sdlc/map/`, fulfilling `--dry-run` and `--json`, and never overwrite an existing file.
- `REQ-002` (AC-014): WHEN `sdlc map check` runs, the CLI SHALL run `.sdlc/map/scripts/run_checkers.py` and its `--self-test` pass, returning the worst exit code, or exit `2` when no map is installed.
- `REQ-003` (AC-014): WHEN `sdlc check` runs over the whole project and `.sdlc/map/map.json` and `.sdlc/map/scripts/run_checkers.py` exist, the engine SHALL add the map gates to its report.
- `REQ-004` (AC-014): WHEN the map bundle is installed, the scripts SHALL resolve their page and register defaults under `.sdlc/map/`.
- `REQ-005` (AC-014): The map bundle SHALL ship as package data, so `sdlc map init` works from a non-editable install.

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/map/` | Map asset installation and installed paths | `config/`, `scan_scope.py` |
| `src/sdlc/assets/map/` | The one map bundle: contract, config, templates, scripts | stdlib |
| `src/sdlc/checks/runner.py` | Discovering and running the installed map checkers | stdlib |
| `src/sdlc/cli/commands/map.py` | `sdlc map init/check` argument handling | `map/`, `checks/runner.py` |

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| CLI | `sdlc map init` | `[--root DIR] [--dry-run] [--json]` | Copied/skipped counts or JSON; exit `0`/`2` | none |
| CLI | `sdlc map check` | `[--root DIR] [--json]` | Each gate's output; exit `0`/`1`/`2` | none |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Bundle missing from the installed package | exit 2 | The asset path and the reinstall line |
| `map check` with no installed map | exit 2 | The `sdlc map init` instruction |
| A checker reports a problem | exit 1 | The checker's own output |

## Correctness

- **Validation:** `map init` never writes outside `.sdlc/map/`.
- **Uniqueness:** the bundle exists once, inside the package; the project holds only its installed copy.
- **Idempotency:** a second `map init` skips every installed file; `map check` is read-only.

## Entities

See `.sdlc/requirements/entity-dictionary.md` — Findings and Code Map.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` using `tests/harness.py`.*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-001 | `case_map_init_copies_the_bundle_and_never_overwrites` | empty project, then a second run, then `--dry-run` | files copied once; edits kept; dry-run writes nothing |
| UT-002 | REQ-002 | `case_map_check_runs_both_gates_and_reports_the_worst_exit` | a runner that exits 2 on `--self-test` | JSON gates and exit 2; no map exits 2 with guidance |
| UT-003 | REQ-003 | `case_check_includes_the_map_gates_when_a_map_is_installed` | project with `.sdlc/map/map.json` and a passing runner | `map-checkers` command gate in `sdlc check --json` |
| UT-004 | REQ-004 | `case_installed_scripts_write_the_register_under_sdlc_map` | installed bundle plus one page | `.sdlc/map/unknowns/README.md` written |
| UT-005 | REQ-005 | `case_map_bundle_is_declared_as_package_data` | `pyproject.toml` and the asset root | map patterns declared; bundle present |

### Integration Tests
N/A — the installed scripts are exercised by `tests/test_map_checkers.py`.

### End-to-End Tests
N/A — no live agent invocation.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Validation | UT-001 | nothing is overwritten |
| Uniqueness | UT-005 | one bundle, inside the package |
| Idempotency | UT-001, UT-003 | second init skips; check is read-only |

### Test Data Strategy
- **Fixtures**: temporary projects; the real bundle is installed into them.
- **Synthetic data**: a runner stub for exit-code cases; one page for the register case.
- **Cleanup**: automatic temp-directory cleanup.
