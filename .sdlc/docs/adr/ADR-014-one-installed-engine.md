# ADR-014: One installed engine; nothing is copied into a project

## Status
Accepted (supersedes [ADR-003](ADR-003-one-stdlib-validator-file.md); amends [ADR-007](ADR-007-assets-ship-once-and-become-project-owned.md))

## Context
The CLI shipped beside a project-owned copy of the validator at `.sdlc/tools/sdlc-validate.py`. `sdlc check` preferred that copy and imported it by path, so the engine a project ran depended on when `/sdlc-init` last ran there. A stale copy could change behaviour or crash the CLI with an `AttributeError`. The asset bundle also lived outside the Python package (`skills/sdlc-init/assets/`), so a non-editable install — the one `bin/install.sh --install-cli` recommends — could not find it: `sdlc init` exited `2` with "Bundled assets directory not found".

## Decision
1. **One engine.** `src/sdlc/` is the only implementation. Traceability, EARS and ID hygiene live in `src/sdlc/traceability/`; shape, naming, declaration order and layering live in `src/sdlc/checks/`. Nothing imports code from a project.
2. **The asset bundle is package data.** Templates, `CONVENTIONS.md`, `ANNOTATION.md` and `config.json` ship under `src/sdlc/assets/` and are loaded relative to the installed package. `SDLC_ASSETS_DIR` remains an override for tests.
3. **Nothing is copied that can drift.** `sdlc init` installs only the project-owned files; it never writes the engine. There is no `.sdlc/tools/`. A project that upgrades deletes any old copy once.
4. **Install is the supported distribution.** `pipx install <repo>` (non-editable) works; a test copies the package to a simulated `site-packages`, scaffolds an empty project, and runs `check` and `validate` with no source tree present.
5. **Two entry points, one engine.** `sdlc validate` is the traceability-only gate; `sdlc check` runs it with every other gate. CI installs the package and calls `sdlc check --strict`.

## Consequences
### Positive
- One source of truth: a bug fixed in `src/sdlc/` is fixed for every project on the next `pipx install --force`.
- The wheel is self-contained, so a plain `pip install` is a supported path rather than a broken one.
- A project's `.sdlc/` holds only its own artifacts; there is no second gate to read beside the installed one.

### Negative
- CI needs one install step (`pipx install zrb-sdlc-skill`) where a committed copy needed none. `sdlc validate` alone remains cheap to install and run.
- The engine is a `traceability/` package of ten modules, each under 300 lines; the file-name exemption for the old `validate.py` is gone. The 85-case regression suite is still one file and stays exempt until it is split by submodule.
- An older project may still carry `.sdlc/tools/sdlc-validate.py`; it is inert and should be deleted once.

## Implements Rules
- RULE-001 — Standard library only
- RULE-004 — Everything exists once
- RULE-008 — The repository passes its own gate

## Verification
- `tests/test_sdlc_cli.py`: `case_installed_layout_scaffolds_with_bundled_assets`, `case_installed_layout_checks_without_a_project_validator`.
- `bin/test.sh`: `sdlc validate --strict` and `sdlc check --strict` over this repository.

## References
- [ADR-001](ADR-001-chat-skills-not-a-cli.md) · [ADR-003](ADR-003-one-stdlib-validator-file.md) · [ADR-007](ADR-007-assets-ship-once-and-become-project-owned.md) · [ADR-013](ADR-013-deterministic-cli-and-agent-harness.md)
