# Feature Spec: Install Command

**Feature Key:** INSTALL

`sdlc install` — the command that puts this package's skills into a harness's
skills directory. `bin/install.sh` is a wrapper that runs it from a checkout.

## Requirements

- `REQ-001` (AC-013): WHEN `--harness <id>` names a harness, `sdlc install` SHALL copy every shipped `sdlc` and `sdlc-*` skill into that harness's skills directory.
- `REQ-002` (AC-013): WHEN `--harness all` is given, `sdlc install` SHALL name every harness the package knows.
- `REQ-003` (AC-013): IF a harness id is not one this package knows, THEN `sdlc install` SHALL exit 2 without creating or removing anything.
- `REQ-004` (AC-013): WHEN `--list` is given, `sdlc install` SHALL print every known harness id and change nothing.
- `REQ-005` (AC-013): the package SHALL ship its skills inside the package (`src/sdlc/skills/`), so an installed command and a checkout install the same files.
- `REQ-006` (AC-013): WHEN a harness is named more than once, `sdlc install` SHALL install into it once.
- `REQ-007` (AC-013): IF a skills directory already holds an `sdlc` skill without the `.zrb-sdlc-skill` marker file, THEN `sdlc install` SHALL leave it untouched and name it in its output.
- `REQ-008` (AC-013): WHEN `sdlc install` copies the `sdlc` skill, it SHALL write the `.zrb-sdlc-skill` marker file into the copy.
- `REQ-009` (AC-013): WHEN `sdlc install` upgrades a skills directory that holds `sdlc-quickfix` or `sdlc-tend`, it SHALL remove both, install `sdlc-spec` and `sdlc-map`, and leave every skill the package never shipped.

## Non-Functional Requirements

| ID | Requirement | Target | Validated By |
|----|-------------|--------|--------------|
| NFR-001 | The command runs with no third-party import | the package declares no dependencies | code review against `pyproject.toml` |

## API Surface

| Method | Path | Request | Response | Auth |
|--------|------|---------|----------|------|
| CLI | `sdlc install` | `[--harness ID[,ID,...]\|all]... [--dir PATH]... [--install-cli] [--uninstall] [--keep-legacy] [--dry-run] [--list] [--root PATH]` | `[sdlc install] Target: <dir>` then one line per skill installed, removed or kept | none |

## Error Handling

| Condition | Status | Body |
|-----------|--------|------|
| Unknown harness id | exit 2 | `[sdlc install] Unknown harness: <id>`, nothing written |
| No harness home detected, nothing named | exit 1 | hint to pass `--harness` |

## Correctness

- **Idempotency:** a second run replaces the same nine skill directories and leaves every other directory untouched.

## Entities

None — the command handles directories, not domain entities.

## Test Plan

*Test naming convention: one `case_<behaviour>` function per case in `tests/test_sdlc_install.py`, each against a throwaway `HOME`.*

### Unit Tests
N/A — the command is tested as a whole, below.

### Integration Tests
| ID | Req | Test Name | Setup | Assertion |
|----|-----|-----------|-------|-----------|
| IT-001 | REQ-001, REQ-005 | installs every shipped skill from the package | `sdlc install --harness claude` under a temp `HOME` | every shipped skill lands with a `SKILL.md`, and the source is inside the package |
| IT-002 | REQ-002, REQ-006 | `--harness all` names every known harness once | `--dry-run --harness all,all` | one `Target:` line per harness id |
| IT-003 | REQ-003 | an unknown harness exits 2 and writes nothing | `--harness claude,nosuch` | exit 2, the message names the id, no skills directory is created |
| IT-004 | REQ-004 | `--list` prints every id and writes nothing | `--list` under a temp `HOME` | every id appears, no directory is created |
| IT-005 | REQ-001 | `--dry-run` prints the work and changes nothing | `--dry-run --harness windsurf` | `[dry-run] mkdir` and `[dry-run] cp -R` are printed, the directory stays absent |
| IT-006 | REQ-001 | uninstall removes only this package's skills | a user's own `sdlc-deploy` beside the shipped ones | the shipped ones go, the user's stays |
| IT-007 | REQ-007 | keeps a user's own `sdlc` skill through install and uninstall | an unmarked `sdlc` folder | its file is unchanged, no marker is written, the output names it, uninstall keeps it |
| IT-008 | REQ-001, REQ-008 | marks the router it installs, then replaces and removes only that copy | `--harness claude` into an empty home | the marker exists; a stale copy is replaced; uninstall removes it |
| IT-009 | REQ-009 | an upgrade removes the merged quickfix and tend skills | a home holding `sdlc-quickfix`, `sdlc-tend` and a user's `sdlc-deploy` | the first two are removed and named, `sdlc-spec` and `sdlc-map` are installed, `sdlc-deploy` stays |

### End-to-End Tests
N/A — a real install is the integration test above.

### Property-Based Tests
N/A — no property-testing framework configured.

### Design Property Coverage
| Property | Covered By | Notes |
|----------|------------|-------|
| Idempotency | IT-001 | the case installs twice and asserts the same tree |

### Test Data Strategy
- **Fixtures**: a throwaway `HOME` per case, with only the harness home a case names.
- **Synthetic data**: a user-owned `sdlc-deploy` directory that must survive.
- **Cleanup**: `tempfile.TemporaryDirectory` per case.
