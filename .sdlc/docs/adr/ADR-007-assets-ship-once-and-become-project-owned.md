# ADR-007: Assets ship once, inside sdlc-init, and become project-owned

## Status
Accepted; amended by [ADR-014](ADR-014-one-installed-engine.md) — the assets live inside the installed package, not inside the `sdlc-init` skill.

## Context
Skills that embed their own templates, or bundle copies of the validator, need a sync step and drift when someone forgets it. Teams also want their documents shaped their way without forking the plugin.

## Decision
- Every template, `CONVENTIONS.md`, `ANNOTATION.md` and `config.json` exists once, as package data under `src/sdlc/assets/`.
- `/sdlc-init` installs them into `.sdlc/`. Skills generate from `.sdlc/templates/` at run time and point to `CONVENTIONS.md` instead of restating its rules.
- On re-run, an existing file is **never** overwritten. A skill may show a diff of `CONVENTIONS.md` or `ANNOTATION.md` and replace one after approval; templates and `config.json` are only ever added.

## Consequences
### Positive
- There is no sync step: edit a file and the change ships.
- Editing a template changes every later run, in that project only.
### Negative
- A project keeps an old template forever unless someone updates it by hand.
- On a first run `/sdlc-init` reads the bundle out of the installed package, because `.sdlc/` does not exist yet.

## Implements Rules
- RULE-004 — Everything exists once

## Verification
- `tests/test_skill_prompts.py`: `case_legacy_detection_rule_lives_in_one_place`, `case_every_skill_reads_the_conventions`, `case_shipped_config_is_valid_json`, `case_templates_ask_for_a_date_not_a_date_format`.
- `tests/test_sdlc_cli.py`: `case_installed_layout_scaffolds_with_bundled_assets` proves a package copied to site-packages can scaffold a project with no source tree.

## References
- `README.md` § Repository layout · `skills/sdlc-init/SKILL.md` Phase 2
