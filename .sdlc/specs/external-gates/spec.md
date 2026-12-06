# Feature Spec: First-class optional external gates (Semgrep and Lizard)

**Feature Key:** EXTGATE

First-class optional integration for `semgrep` (custom `.sdlc/semgrep/` invariant rules plus `semgrep --test` self-tests) and `lizard` (polyglot cyclomatic complexity, NLOC, and parameter count warnings) inside `sdlc check`, keeping the core CLI stdlib-only and silent when inactive.

## Requirements

- `REQ-001` (AC-014): WHERE `.sdlc/config.json` declares `gates.semgrep` or `gates.lizard`, the config parser SHALL validate every field and report invalid values as `config` errors.
- `REQ-002` (AC-014): WHEN `gates.semgrep` is active (`enabled: true`, or `enabled: "auto"` with YAML rules present under the configured path), the engine SHALL run `semgrep --metrics=off --json` and convert each result into a `semgrep` finding with `path:line` location and rule id.
- `REQ-003` (AC-014): WHERE `gates.semgrep.run_tests` is enabled and test fixtures exist under the rule directory, the engine SHALL run `semgrep --test --metrics=off` and report a `semgrep-test` ERROR if any rule test fails.
- `REQ-004` (AC-014): WHEN `gates.lizard` is enabled, the engine SHALL run `lizard --warnings_only` with the configured CCN, NLOC, and argument limits plus skipped-directory excludes, converting each warning into a `lizard-complexity` finding.
- `REQ-005` (AC-014): IF an active `semgrep` or `lizard` gate cannot find its program on `PATH`, THEN the engine SHALL report a `tool-missing` finding naming the install command (ERROR when explicitly enabled, WARNING when `semgrep` auto-activated).
- `REQ-006` (AC-014): WHERE `.sdlc/ratchet.json` exists, `lizard-complexity` and warning-level `semgrep` findings SHALL be ratchetable alongside built-in shape warnings.

## Non-Functional Requirements

| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-001 | External gate orchestration runs with Python 3.8+ standard library only and emits nothing when inactive | zero third-party imports; zero findings when disabled and `.sdlc/semgrep/` is absent | unit tests |

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/config/schema/gates.py` | Typed `SemgrepGateConfig`, `LizardGateConfig`, `ExternalGatesConfig`, and config parser | `config/schema/coerce.py` |
| `src/sdlc/config/tooling.py` | Install hints for `semgrep` and `lizard` | stdlib |
| `src/sdlc/checks/external/` | Subprocess adapters and parsers for `semgrep` and `lizard` gates | `config/schema/gates.py`, `config/tooling.py`, `checks/finding.py`, `traceability/` |
| `src/sdlc/checks/ratchet.py` | Ratchet support for `lizard-complexity` and warning-level `semgrep` findings | `checks/finding.py` |
| `src/sdlc/checks/runner.py` | Runs external gates from `run_checks` unless skipped | `checks/external/`, `checks/ratchet.py`, `config/tooling.py` |
| `src/sdlc/cli/commands/checks.py` | `--no-external` flag on `sdlc check` | `checks/runner.py`, `checks/ratchet.py`, `config/tooling.py` |

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| CLI | `sdlc check` | `[--no-external]` | Runs configured/auto-detected `semgrep` and `lizard` gates alongside built-in checks | none |
| Config | `.sdlc/config.json` → `gates` | `semgrep` (`enabled`, `config`, `run_tests`, `severity`, `extra_args`), `lizard` (`enabled`, `max_ccn`, `max_nloc`, `max_arguments`, `severity`, `extra_args`) | Parsed into `EngineConfig.gates` | none |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Binary missing on `PATH` (explicit `enabled: true`) | exit 2 (error) | `tool-missing` naming install command |
| Binary missing on `PATH` (`semgrep` `enabled: "auto"` with rules present) | exit 1 under `--strict` (warning) | `tool-missing` naming install command |
| `semgrep --test` fails | exit 2 (error) | `semgrep-test` with failing output |
| Malformed `gates` config | exit 2 (error) | `config` naming the invalid key |

## Correctness

- **Offline / zero telemetry:** `semgrep` is always invoked with `--metrics=off`.
- **Silent when unused:** projects without `.sdlc/semgrep/` and without `gates.lizard.enabled: true` incur zero subprocesses and zero findings.
- **Ratchetable brownfield debt:** warning-level `lizard-complexity` and `semgrep` findings participate in `.sdlc/ratchet.json` so legacy counts may only shrink.

## Entities

None — gate configs and parsed findings reuse existing `Finding` and `CommandGateResult` records.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` using `tests/harness.py`.*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-001, NFR-001 | `case_gates_config_parses_defaults_overrides_and_rejects_bad_values` | absent `gates`, valid `semgrep`/`lizard` settings, invalid types | defaults stay silent; valid settings parse; invalid keys emit `config` errors |
| UT-002 | REQ-002 | `case_semgrep_gate_auto_activates_and_parses_json_findings` | `.sdlc/semgrep/no-eval.yml` + mocked `semgrep --json` output | runs with `--metrics=off --json` and emits `semgrep` findings with `path:line` and rule id |
| UT-003 | REQ-003 | `case_semgrep_gate_runs_rule_tests_when_fixtures_exist` | `.sdlc/semgrep/` with rule + test fixture and failing/passing `--test` output | `semgrep-test` ERROR on failure; clean on pass |
| UT-004 | REQ-004 | `case_lizard_gate_parses_complexity_warnings_with_excludes` | `gates.lizard.enabled: true` + mocked `lizard --warnings_only` output | passes thresholds and `-x` excludes; emits `lizard-complexity` findings |
| UT-005 | REQ-005 | `case_missing_semgrep_or_lizard_reports_install_hint` | absent binary under explicit `enabled: true` vs `semgrep` `enabled: "auto"` | `tool-missing` ERROR for explicit, WARNING for auto, both naming install command |
| UT-006 | REQ-006 | `case_lizard_and_semgrep_warnings_are_ratchetable` | ratcheted `lizard-complexity` and warning `semgrep` counts | held at baseline; +1 triggers `ratchet-regression` ERROR |
| UT-007 | REQ-001 | `case_a_configured_gate_is_not_an_unknown_config_section` | `.sdlc/config.json` declaring `gates.lizard` | no `Unknown config section` warning; `--strict` stays clean |

### Integration Tests
N/A — `semgrep` and `lizard` binaries are optional and not installed in the stdlib-only CI environment.

### End-to-End Tests
N/A — exercised through injected subprocess runners in `tests/test_sdlc_external_gates.py`.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Offline / zero telemetry | UT-002, UT-003 | asserts `--metrics=off` in invoked command |
| Silent when unused | UT-001 | absent `.sdlc/semgrep/` and `lizard.enabled=false` invoke nothing |
| Ratchetable brownfield debt | UT-006 | baseline held and regression caught |

### Test Data Strategy
- **Fixtures**: `tempfile.TemporaryDirectory()` with synthetic `.sdlc/semgrep/` rules and mocked subprocess runner functions.
- **Cleanup**: automatic temp-directory cleanup.
