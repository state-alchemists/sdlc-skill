# Feature Spec: External tooling advice

**Feature Key:** TOOL

What `sdlc check` says when a project's configured tool is missing, or when the stack it detects has no lint command wired at all. The gate already runs `commands.test`, `commands.lint` and `commands.runtime_verify`; this spec covers the sentence a reader gets when one of them cannot run.

## Requirements

- `REQ-001`: WHEN a configured `commands` program is not on `PATH`, or a detected stack has no `commands.lint`, the engine SHALL name the program to install and the install line for it.
- `REQ-002`: WHEN `sdlc check` runs over a whole project, the lint recommendation SHALL be reported whether or not `--with-tests` is given.
- `REQ-003`: WHEN `sdlc check --with-tests` runs and `commands.test` is empty, the engine SHALL report a `tests-missing` WARNING saying that no tests ran.

## Non-Functional Requirements

| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-001 | Advice is deterministic and offline | no network call, no install attempt | unit tests |

## Code Layout

| Path | Owns | Depends on |
|------|------|------------|
| `src/sdlc/config/tooling.py` | Stack detection table, program lookup, install hints, and the sentences the gate and `init` print | stdlib |
| `src/sdlc/checks/runner.py` | Emits the `tool-missing` error and calls the lint advice from `run_checks` | `config/tooling.py` |

The advice is emitted by `src/sdlc/checks/runner.py` (the gate) and `src/sdlc/cli/commands/artifacts.py` (init), which call into the table rather than holding a second copy of it.

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| Function | `sdlc.config.tooling` | `find_missing_program`, `get_install_hint`, `get_tooling_recommendations` | program name, hint string, per-language records | none |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Configured program absent from `PATH` | exit 2 (error) | `tool-missing` quoting the program and its install line |
| Stack detected, `commands.lint` empty | exit 0 (info) | `tooling` naming the recommended linter and its install line |
| `--with-tests` with no `commands.test` | exit 1 under `--strict` | `tests-missing` saying no tests ran |

## Correctness

- **Single source:** every language-to-linter pair lives in `LANGUAGE_TOOLING`; both the gate and `sdlc init` read it.
- **Coverage:** every language the gates parse (Python, JS/TS, Go, Rust, Java, C#, Kotlin) has a row, so a detected stack never ends up with no advice. Kotlin suppresses Java when a `.kt` file is present, because `build.gradle.kts` is a build language, not a source language.
- **Offline:** the hint is a string; nothing is installed or fetched.

## Entities

None — programs, hints and languages are strings, not domain entities.

## Test Plan

*Test naming convention: `case_<behaviour_stated_as_a_sentence>` using `tests/harness.py`.*

### Unit Tests
| ID | Req | Test Name | Input | Expected |
|----|-----|-----------|-------|----------|
| UT-001 | REQ-001 | `case_a_missing_tool_is_named_with_its_install_line` | `commands.lint` naming a program that is not installed | one `tool-missing` error names the program and the install line |
| UT-002 | REQ-001, REQ-002 | `case_a_detected_stack_without_a_lint_command_is_told_what_to_wire` | `go.mod`, `Cargo.toml`, `App.csproj`, `src/Main.kt`, then `pom.xml`; no `commands.lint`; no `--with-tests` | exactly one INFO per project, naming that stack's linter and install line |
| UT-003 | REQ-001 | `case_a_kotlin_project_is_not_also_told_to_wire_a_java_linter` | `build.gradle.kts` plus `src/Main.kt` | kotlin advice only; no java advice |
| UT-004 | REQ-003 | `case_with_tests_without_a_test_command_says_so` | project with no `commands.test`, with and without `--with-tests` | `tests-missing` WARNING only when asked to run tests |

### Integration Tests
N/A — the CLI surface is covered by `tests/test_sdlc_cli.py`.

### End-to-End Tests
N/A — no live tool install is attempted by design.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Single source | UT-001, UT-002 | both paths read `LANGUAGE_TOOLING` |
| Offline | UT-001 | the hint is a string; nothing runs `which` on install |

### Test Data Strategy
- **Fixtures**: `_seed_minimal_project` from `tests/test_sdlc_checks.py`.
- **Synthetic data**: a program name that cannot exist (`definitely-not-a-real-linter`) and a one-line `go.mod`.
- **Cleanup**: `tempfile.TemporaryDirectory()` per case.
