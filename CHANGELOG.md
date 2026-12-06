# Changelog

## Unreleased — the package is `zrb-sdlc-skill`, and a tag publishes it

The distribution is renamed from `sdlc-skill` to `zrb-sdlc-skill` so it sits in the same PyPI family as `zrb`, `zrb-avatar` and `zrb-board`. The command is still `sdlc` and the import is still `sdlc`; only the name you install changes.

### Added
- `.github/workflows/code-review.yml`: every same-repository pull request from an owner, member or collaborator gets an LLM review comment, run from the base branch under `pull_request_target` with a pinned `zrb` and `OPENAI_API_KEY`, so a branch cannot edit the workflow that holds the key.
- `.github/workflows/release.yml`: a `[0-9]*` tag runs the suite, refuses a tag that disagrees with `pyproject.toml`, opens the release, and publishes to PyPI by trusted publishing, skipping a version whose files are already there.
- `.github/workflows/ci.yml` gained `workflow_call`, so the release pipeline cannot ship a version the suite never ran.

### Changed
- `pyproject.toml` name, the `--version` line (`zrb-sdlc-skill 2.0.0`), the install lines in the README, ADR-014, the architecture page and the shipped `CONVENTIONS.md`, and the `pip install 'zrb-sdlc-skill[ast]'` advice users copy.

## Unreleased — feature-scoped checks honor the ratchet baseline

`sdlc check --feature <slug>` (used by `sdlc implement` and `sdlc review`) ran shape, naming, order, and comment gates over the whole tree without applying `.sdlc/ratchet.json`, so ratcheted legacy warnings broke feature workflows.

### Fixed
- `sdlc.checks.runner.run_checks` applies `.sdlc/ratchet.json` on `--feature` runs as well, holding ratcheted baselines silent, still erroring on regressions, and skipping misleading `ratchet-improved` notices for non-repo-wide checks (`spec-size`, `doc-length`).

## Unreleased — ratchet excuse comments and ignore string literals

`comment-excuse` was enabled by default but omitted from `.sdlc/ratchet.json`, so existing legacy `// temporary` comments blocked `sdlc check --strict` permanently. Block-comment excuse scanning also matched `/* ... */` inside quoted strings.

### Fixed
- Added `comment-excuse` to `RATCHETABLE_CHECKS` so brownfield projects can pin existing counts and fail only on new ones.
- Skipped `/* ... */` markers inside string literals when scanning for block-comment excuse phrases.

## Unreleased — skip vendored and brownfield tool directories by default

`ANNOTATION.md` documented `vendor/` and `third_party/` as skipped, but `SKIPPED_DIRECTORIES` in `sdlc.traceability.base` omitted them alongside common build/IDE caches (`.terraform`, `.gradle`, `.idea`, `.vscode`, `.cache`, `Pods`, `DerivedData`, `.nuxt`, `.svelte-kit`, `.turbo`, `htmlcov`).

### Fixed
- Added those directories to `SKIPPED_DIRECTORIES` (still overridable via `scan.scan_directories`).

## Unreleased — `sdlc implement` preserves uncommitted `.sdlc/` files

`_revert_sdlc_changes` previously ran `git checkout HEAD -- .sdlc/` and deleted all untracked files under `.sdlc/`, wiping a user's own uncommitted spec or config edits when running `sdlc implement` on a dirty tree.

### Fixed
- `sdlc.workflow.implement` now snapshots `.sdlc/` before running agent attempts and reverts only files modified, created, or deleted by the agent, preserving pre-existing uncommitted `.sdlc/` files and working without `.git`.

## Unreleased — optional Tree-sitter AST backend (`zrb-sdlc-skill[ast]`)

Non-Python symbol extraction previously relied solely on single-line regex and brace-counting heuristics, missing multi-line signatures and tripping on braces inside template literals or block comments.

### Added
- Optional `[ast]` extra in `pyproject.toml` (`tree-sitter`, `tree-sitter-language-pack`) while keeping core `dependencies = []` (RULE-001).
- Lazy Tree-sitter CST/AST loader and symbol extractor (`src/sdlc/artifacts/symbols/treesitter/`) for JS/TS, Go, Rust, Java, C#, and Kotlin, with automatic fallback to built-in heuristic parsers when uninstalled.
- Whole-project `sdlc check` emits one `ast-backend` INFO finding recommending `zrb-sdlc-skill[ast]` whenever non-Python files fall back to regex heuristics.

### Fixed
- A C# file no longer crashes the gate when the extra is installed: `.cs` asks the language pack for `csharp` (not `c_sharp`), both provider spellings are tried, and any provider exception is treated as "unavailable" instead of escaping as a traceback.
- Kotlin `Boolean` returns are recognised through a case-insensitive type match plus a direct-child fallback for grammars that expose no return-type field, and Kotlin `import` headers are collected.

## Unreleased — first-class optional `semgrep` and `lizard` external gates

Polyglot brownfield repositories can now wire `semgrep` invariant rules and `lizard` complexity/length thresholds directly into `sdlc check` under `.sdlc/config.json` → `gates`, while keeping the core package stdlib-only and silent when unused.

### Added
- `gates.semgrep` (`enabled: "auto"|true|false`, `config`, `run_tests`, `severity`, `extra_args`): auto-activates when YAML rules exist under `.sdlc/semgrep/`, runs `semgrep --metrics=off --json`, and runs `semgrep --test --metrics=off` when test fixtures sit beside the rules.
- `gates.lizard` (`enabled`, `max_ccn`, `max_nloc`, `max_arguments`, `severity`, `extra_args`): runs `lizard --warnings_only` with skipped-directory excludes and emits `lizard-complexity` findings.
- Added `semgrep` and `lizard` install hints to `config/tooling.py`, `--no-external` to `sdlc check`, and `lizard-complexity` + warning-level `semgrep` to `RATCHETABLE_CHECKS`.

### Fixed
- Declaring a `gates` section no longer emits `Unknown config section 'gates'`, which made `sdlc check --strict` fail for every project that configured a gate. `gates` is now listed in `ENGINE_ONLY_CONFIG_KEYS` (`checks/traceability.py`), matching the engine-section list in `traceability/config.py`.

## Unreleased — the skills ship inside the package, and `sdlc install` puts them there

`pip install zrb-sdlc-skill` now carries the nine skills, so installing them no longer needs a checkout of this repository. `sdlc install --harness claude` copies them into a harness's skills directory, with the same flags the shell script had.

### Added
- `sdlc install [--harness ID,...|all] [--dir PATH] [--uninstall] [--keep-legacy] [--dry-run] [--install-cli] [--list]`, in `src/sdlc/installer/` and `src/sdlc/cli/install_commands.py`.
- The nine skills are packaged at `src/sdlc/skills/` and listed in `pyproject.toml` package-data, so an installed command and a checkout install the same files.

### Changed
- `bin/install.sh` is a wrapper over `sdlc install`, run from `src/`: one implementation, and it still works on a machine that has no CLI to install.
- The installer's Bash libraries (`bin/lib/*.sh`) are gone; their behaviour lives in Python. `tests/test_install.sh` still passes end to end, apart from `--tools` becoming `--harness` and the log prefix becoming `[sdlc install]`.

## Unreleased — the gate survives a file it cannot parse

`ast.parse` raises `ValueError`, not `SyntaxError`, on a NUL byte, so one binary-ish `.py` file in the tree killed `sdlc check` with a traceback and an exit code outside the documented 0/1/2 contract.

### Fixed
- `sdlc.artifacts.symbols.python.parse_symbols` catches `ValueError` alongside `SyntaxError`; the file is skipped like any other unparseable source.

## Unreleased — a golden case for every skill

`/sdlc-plan`, `/sdlc-review` and `/sdlc-map` had no case, so a prompt regression in three of nine skills was invisible.

### Added
- `sdlc-plan/team-bookmarks`: interview answers into a brief with `US`/`AC`/`NFR`, an entity dictionary, an ADR and an architecture diagram, with no feature spec.
- `sdlc-review/login-error-message`: a fresh-session review of a rule violation; report must carry evidence, `RULE-002`, a `Gate candidate` and `REQUEST CHANGES`, and the reviewer must not edit the code.
- `sdlc-map/billing-service`: `sdlc map init` plus one story page for a CLI entry point, citing the opened files and labelling an unproven claim with `Settle:`.
- Eval runner `glob_exists` and `glob_contains_regex`, because a timestamped report and generated page names are not fixed paths.

### Changed
- Case linting moved to `evals/case_definition.py`; `evals/run.py` stays the CLI and grading surface (and under the file cap).
- `evals/README.md` documents the two glob types and the current coverage; ADR-012 records the amendment.

## Unreleased — glossary reaches every name

`naming-glossary` checked function names only, so a class, parameter or local could use a word the entity dictionary rejects and pass.

### Changed
- `artifacts/symbols/` now indexes names as well as functions: Python classes, parameters and locals; JS/TS classes, variables and parameters; Go types, vars and parameters; Rust types, lets and parameters; Java/C#/Kotlin classes, properties and parameters.
- `naming-glossary` checks every indexed name, reports its kind (`Class`, `Parameter`, `Variable`, …), and dedupes one finding per name per file.
- The dictionary row for `Tag` no longer avoids `Label`: that word is a common local, not a domain synonym.

## Unreleased — comments that excuse, and a ratchet that refuses

### Changed
- `comment-excuse` scans C-style block comments (`/* ... */`, including multi-line) as well as `#` and `//` lines; the same phrase in a `constraint` block is still silent.
- `sdlc ratchet update` refuses to write `.sdlc/ratchet.json` while the run has errors, so an untraced requirement is never frozen into a baseline. A warning-only run still writes.

## Unreleased — quieter gate output

A clean run on this repository printed 33 INFO lines, mostly one per exempted requirement and one per suppressed legacy file — the noise the product doc warns gets a gate switched off.

### Changed
- `sdlc check` and `sdlc validate` group repeated INFO findings by check in human text: this repository goes from 33 lines to three groups plus the tooling note (17 to one for `validate`).
- `--verbose` prints every INFO finding; `--json` was and remains complete.
- Exit codes and the finding set are unchanged.

## Unreleased — coherence pass

An end-to-end read of the tool, the docs and the nine skills after the package, garden and map changes. Every item below was a place where one of the three told a different story.

### Added
- `sdlc show <asset> [--json]` prints a shipped file (`CONVENTIONS.md`, `ANNOTATION.md`, `templates/spec.md`, `map/MAP.md`) before the project has a copy, and refuses unknown or escaping paths.
- `tests-missing` is a WARNING when `--with-tests` runs with no `commands.test`; `sdlc implement` stops and `sdlc review` caps at COMMENT rather than passing an unverified run.
- `Reviewer Isolation`: `sdlc review` fingerprints HEAD, status and diff around the reviewer. An edit is a FAIL and `REQUEST CHANGES`; no git caps isolation at PARTIAL.

### Fixed
- `sdlc-init` no longer points at an `assets/` folder the installed skill does not have; it reads shipped files through `sdlc show`.
- The implement skill's nonexistent `--worktree` flag is gone, and the map-check sentence now reads in the right order in review, implement and quickfix.
- CONVENTIONS lists `.sdlc/weeds.json` and `.sdlc/map/`; AGENTS, architecture, tech, test-strategy, README and the product doc name the current paths, ADRs and CI image.
- The map scripts' own usage lines point at `.sdlc/map/scripts/`.

## Unreleased — glossary naming

The entity dictionary now has a `## Vocabulary` table, and the gate enforces it. A name that uses a word the dictionary says *not* to use is a `naming-glossary` finding, so code and documents speak the same language.

### Added
- `naming-glossary` findings from `sdlc check`, driven entirely by the project's `.sdlc/requirements/entity-dictionary.md` `## Vocabulary` table (`Use` / `Not` columns), and ratchetable like the rest of the naming gate.
- A `## Vocabulary` section in the shipped `entity-dictionary.md` template, and one in this repository's dictionary.

### Changed
- `CONVENTIONS.md` § Code shape points names at the dictionary vocabulary.
- The comment gates now live in `checks/comments.py` (the excuse-phrase check moved in), keeping `src/sdlc/checks/` at its ten-file budget.

## Unreleased — the map lives under `.sdlc/`

The map was the last artifact tree outside `.sdlc/`: `MAP.md`, `map.json`, `_docs/` and `scripts/` sat at the project root, and the bundle that installed them lived outside the package. This finishes the move.

### Added
- `sdlc map init [--root] [--dry-run] [--json]` installs `.sdlc/map/{MAP.md,map.json,templates/,scripts/}` from the package and never overwrites.
- `sdlc map check [--json]` runs `.sdlc/map/scripts/run_checkers.py` and its `--self-test` pass, returning the worst exit.
- `sdlc check` picks the map gates up from `.sdlc/map/`.
- A `MAP` feature spec with five requirements and five regression cases.

### Changed
- The map bundle ships as package data under `src/sdlc/assets/map/`; the skills call `sdlc map init` and `sdlc map check` instead of copying files.
- `map.json`, the pages root, and the unknowns register default to `.sdlc/map/`.
- `CONVENTIONS.md` § Map pages, `MAP.md`, the `sdlc-map` / `sdlc-tend` skills, the map fixtures, and the golden evals all name the new paths.

### Migration
- In a mapped project, move the old tree once: `mkdir -p .sdlc/map && git mv MAP.md map.json scripts _docs .sdlc/map/`, then move the pages to `.sdlc/map/pages/` and set `"pages": [".sdlc/map/pages"]` and `"unknowns": ".sdlc/map/unknowns"` in `.sdlc/map/map.json`.

## Unreleased — the garden register

A comment is where an agent justifies not fixing the code. This adds the two deterministic halves of the gardening loop: a place to record a correction that must become a check, and a gate that refuses the excuse.

### Added
- `sdlc weed add "<symptom>" --evidence <file:line> --gate <check>`, `sdlc weed list [--status]`, and `sdlc weed close <id>`, backed by `.sdlc/weeds.json`. Ids are sequential and never reused; a duplicate symptom is refused.
- `garden-debt` INFO from `sdlc check`, naming the number of open weeds.
- `comment-excuse` findings, behind `shape.check_excuse_comments`, for comments containing `for now`, `temporary`, `workaround`, `should be fine`, `probably`, or `in theory`.

### Changed
- `CONVENTIONS.md` § Weeds records the lifecycle; `sdlc-review`, `sdlc-tend` and `sdlc-implement` route corrections into the register and close a weed only when its gate is green.
- The shipped `config.json` enables `check_excuse_comments` by default.

## Unreleased — split the traceability regression suite

`tests/test_sdlc_validate.py` was 1,812 lines and exempted from the file-length gate. It is now a 54-line runner over `tests/traceability_cases/`: nine subject files of 87-253 lines plus shared fixtures, so a failing area is one file to open instead of a scroll.

### Changed
- Cases are grouped by subject: skipped/retired, keys and scope, layouts/ACs/exit codes, file roles and comments, config and EARS, spec parsing and headings, comment detection and the ramp, fences and IaC, functional exemptions.
- `tests/traceability_cases/helpers.py` holds the fixtures the cases share; `tests/test_sdlc_validate.py` keeps the single `COVERS:` header and runs every case in order.
- `bin/test.sh` still has one line and one entry point.

### Removed
- The `tests/test_sdlc_validate.py` exemption from `.sdlc/config.json`. The gate reports 0 warnings with no engine or test-file exemption.

## Unreleased — split the traceability engine

`src/sdlc/validate.py` was 1,929 lines: the shape gate flagged it, and the only way to pass was a file-name exemption. It is now a package of ten modules, each under 300 lines and one concern each.

### Changed
- `src/sdlc/traceability/` — `base` (paths, roles, findings, file reading), `patterns`, `config` (config plus legacy-layout detection), `files` (classification and comment extraction), `spec_parse`, `spec_key`, `ears`, `tags`, `coverage`, `engine`.
- Six long functions were split into focused helpers: `check_ears_syntax`, `parse_spec`, `check_spec_hygiene`, `check_requirement_coverage`, `check_ac_citations`, `validate_project`.
- `sdlc validate` output and exit codes are unchanged: the 85 regression cases pass and the whole-repo report is byte-identical.

### Removed
- The `src/sdlc/validate.py` exemption from `.sdlc/config.json`. The gate reports 0 warnings with no engine exemption; only the 85-case test module is still exempt.

## Unreleased — one installable product

The CLI and the engine it runs are now one package. Before this change `sdlc` imported `.sdlc/tools/sdlc-validate.py` out of whichever project it was standing in, and the asset bundle lived outside the package — so the `pipx install <repo>` the installer recommends produced a CLI whose `sdlc init` exited 2 with "Bundled assets directory not found".

### Changed
- Assets ship as package data under `src/sdlc/assets/`; `sdlc init` reads them from the installed package and copies only project-owned files. There is no `.sdlc/tools/`, no refresh step, and no second copy to drift ([ADR-014](.sdlc/docs/adr/ADR-014-one-installed-engine.md)).
- The traceability engine is `src/sdlc/validate.py`, exposed as `sdlc validate`; `sdlc check` runs it in-process. Nothing is imported from a project.
- `sdlc init` reports `copied` and `skipped` only; it never overwrites a file.
- The installer upgrades with `pipx install --force` / `pip3 install --upgrade`, and its missing-CLI warning no longer offers a removed fallback.
- [ADR-001](.sdlc/docs/adr/ADR-001-chat-skills-not-a-cli.md) and [ADR-003](.sdlc/docs/adr/ADR-003-one-stdlib-validator-file.md) are superseded; the architecture, rules, product, conventions, skills, specs and eval fixtures now describe one installed engine.

### Added
- `sdlc validate [--root] [--feature] [--strict] [--json] [--exclude] [--relax-tag-roles]` — traceability, EARS and ID hygiene alone.
- `case_installed_layout_scaffolds_with_bundled_assets` and `case_installed_layout_checks_without_a_project_validator`: a copy of the package in a simulated `site-packages` scaffolds and checks an empty project with no source tree.

### Removed
- `skills/sdlc-init/assets/` and the per-project `sdlc-validate.py` copy. An older project may still carry `.sdlc/tools/sdlc-validate.py`; it is inert and can be deleted.

## Unreleased — the maintain lane

The seven skills describe what will be built. Two more now cover what is already running, because someone sent at a system nobody wrote down has to start with the code — and the code keeps moving after the page is written.

### Added — a map, and a loop that keeps it true

- **`/sdlc-map`** writes one page per system (shape, seams, trails, invariants, deadfall) and one story per entry point, each carrying the same six sections, and installs four checkers so that a page which drifts fails a build instead of misleading a reader. It needs no `.sdlc/` and no spec: it reads the source. A hop it has not opened never reaches a page — it becomes an `Unverified` claim with the command that would settle it, or it stays out.
- **`/sdlc-tend`** is the loop: re-run the checkers, read every failure back to the code, fix only what the code proves (a moved path, a renamed symbol, a heading out of order), and turn anything else into an open claim rather than a deleted paragraph. It also answers the one question no checker can: which entry points the code has and the map does not.
- **`map.json`** at the project root declares where the pages live, where the register goes, which sections a page carries, which repositories a claim may resolve inside, and which pages are exempt from the six sections and why. Every setting has a default; an unknown key stops the run instead of being ignored.

### Fixed — the shipped checkers wore one repository's folders

The four checkers were lifted from the map this tool was first written for, with its page root, its register path and its seven tier names in the code. Installed anywhere else they failed on the tree's shape before checking a single claim — a gate green in exactly one repository. They now read `map.json`, `tests/test_map_checkers.py` runs all four against a project that shares no folder name with this one, and a static case in that suite fails on the old copies for all six tokens they had baked in.

### Changed — two documents, and only one of them owns intent

- **`CONVENTIONS.md` § Map pages** states it once: `.sdlc/docs/architecture.md` owns intent, a map page owns the present, and a map page says only what the architecture document does not — linking the ADR rather than restating the decision. The `architecture.md` template points at the rule instead of carrying a copy.
- **Findings carry their consequence.** `review-report.md`'s Findings table gains `If you merge this` and `How you would find out`, `/sdlc-review` asks the review agent for both, and a finding without them is audited as PARTIAL. A severity alone tells a tired person how worried to be, not what will break.
- **The template invariants follow every skill.** The date and Mermaid rules were checked against `sdlc-init`'s templates only, so a second skill shipping templates inherited neither; both now scan every `assets/templates/`.

## Unreleased — the traceability gate enforces what it claimed

Projects that passed `sdlc-validate.py` before may fail now. Previously a project with **one source file carrying both an `IMPLEMENTS:` and a `COVERS:` header and zero test files** validated clean and exited 0 — as did "coverage" that was only a string literal, a line of unfenced README prose, or a commented-out implementation that kept its header.

### Breaking — the gate

- **A tag must sit inside a real comment and open it.** String literals, prose and `# This file does NOT IMPLEMENTS: X` no longer count. A header inside a Python docstring does not count either (a docstring is a string; `ANNOTATION.md` puts the header after it) — now pinned by a test.
- **`IMPLEMENTS:` counts only from a source file, `COVERS:` only from a test file.** Files are classified by path component and filename stem, never substring, covering Python, Go (`*_test.go`), Maven (`src/test/java`, Failsafe `*IT`), Jest, RSpec, .NET, Gradle (`src/integrationTest/`), Cypress/Playwright (`e2e/`, `cypress/`, `*.cy`, `*.e2e`) and monorepos. `features/` is deliberately not a default: `src/features/` is a component directory more often than a Cucumber suite.
- **Never scanned:** documentation (`.md`, `.rst`, `.adoc`) and prose/data (`.txt`, `.log`, `.csv`, `.tsv`, `.json`) — a `# IMPLEMENTS:` line in `notes.txt` used to satisfy coverage through the fallback comment leaders. `.jsonc`, `.json5` and `.yaml` carry real comments and still count.
- **An unknown `--feature` slug is an ERROR.** It exited 0, so a mistyped slug bought `/sdlc-review` an APPROVE.
- **A `REQ-*` under `## NFRs Validated Outside Code` is a WARNING.** It was silently ignored: not exempt, no message, still failing `trace-code`/`trace-test` elsewhere. The warning names the heading to use instead.

### Added

- **`--relax-tag-roles` / `gate.enforce_tag_roles: false`** — the migration ramp. A tag counts wherever it sits and a misplaced one is a WARNING that still names where it belongs; the comment rule stays on. Every relaxed run reports `gate-relaxed` as a WARNING, so it fails `--strict`. A non-boolean `gate` value is an ERROR.
- **`## Requirements With No In-Code Verification`** exempts `REQ-*`, separately from the NFR heading: exempting what the code is *for* is a bigger claim, and a shared heading would let a `REQ-*` be exempted by moving its line. The two heading patterns are disjoint by construction, pinned by a test ("Requirements Not Verified In Code" would match both and is not accepted). `headings.outside_code_functional` declares a renamed heading. Every exempted requirement is reported as `outside-code` on every run. The exemption is independent of the role gate — relaxing one never touches the other (pinned by test). There is still no project-wide off switch for a project with no tests.
- **`.sdlc/config.json`** — optional; overrides source/test classification, comment syntax per extension, headings (renamed or translated), `generated_globs`/`vendored_globs` (never scanned), and scan limits. Lists extend the defaults. A malformed config is an ERROR naming the key.
- **`.sdlc/ANNOTATION.md`** — per-language comment syntax and header placement, shared by implement, quickfix and adopt. The old guidance ("top of every generated source file") produced files that do not run: a `#` above a shebang runs the file as `/bin/sh`; two lines above a PEP 263 encoding line raise `SyntaxError`; `<!-- -->` above an XML prolog is a parse error. Also covers `<?php`, CSS (`//` is not a comment), single-file components, formats with no comment syntax, and generated files.
- **IaC and SQL as implementation.** `.tf`, `.tfvars`, `.hcl`, `.yaml` and `.sql` are documented as source (one header may cover a multi-statement migration). `*.tftest.hcl` is a default test stem. A policy file that gates the merge (OPA/Conftest `.rego`, Checkov, tfsec, kubeconform, post-migration SQL assertions) is a test; an advisory scan is not.
- **Parallel-session protocol:** single-writer files are listed, and `.sdlc/keys/<KEY>` turns a Feature Key collision on separate branches into a visible merge conflict.
- **`ac-uncited` (INFO):** a brief AC that no active requirement cites is now reported on whole-project runs, closing the upstream half of the chain. INFO rather than WARNING, because unspecified backlog is normal and must not fail `--strict`; a `--feature` run stays quiet.
- **Findings no longer vanish silently:** an oversized, binary or unreadable file is reported as `skipped-file`; an unclosed code fence in a spec or brief is a WARNING naming the line; a misplaced tag is named inside the coverage error it causes; a test-plan row citing a REMOVED or unknown requirement is an ERROR.

### Fixed — parser

- **EARS false negatives** now warn with the fix: "SHALL be fast and user-friendly", "AFTER x … SHALL", several SHALL clauses in one requirement, a bare "SHALL".
- **EARS false positives** removed: the canonical composite `WHERE …, IF …, THEN … SHALL` was flagged as deprecated, and `UNLESS` inside quoted UI copy as a keyword.
- **Prose no longer defines IDs:** `- REQ-001 was the hardest one` raised a duplicate-ID error; `- AC-777 was DELETED in March` defined AC-777 and disabled the citation check.
- **Fenced examples** in a spec were parsed as definitions (showing the `REMOVED` form retired the real requirement). The fence tracker now closes only on the same character, at least as long, with no info string, instead of toggling parity.
- **An `(AC-NNN)` citation without a colon** skipped the citation check.
- **A comment after an apostrophe** (`msg := "it's here" // IMPLEMENTS: …`) was dropped. Strings are now scanned with one active quote, and an unpartnered quote (Rust `&'a str`, Lisp `'(a b)`) opens nothing.
- **Templates are project-owned for real:** renaming `## Test Plan`, rewording the exemption heading, or dropping the bold from `**Feature Key:**` no longer breaks validation; common aliases are recognised and `headings` declares the rest.
- **`docs/architecture.md` alone is no longer a legacy marker** — MkDocs, Docusaurus and Diátaxis emit it, and it made `/sdlc-init` refuse to write steering documents on projects that never used these skills. A weak marker now needs its own text to cross-reference the scheme.
- **A requirement repeated under an exemption heading lost its definition.** The documented pattern — define `REQ-001` under `## Requirements`, repeat it under `## Requirements With No In-Code Verification` — replaced the requirement's text and citation with the exemption note, so the note was EARS-checked and the AC the real definition cites looked uncited. Found by running the gate over this repository.
- **`layout.generated_globs` / `layout.vendored_globs`**, which `ANNOTATION.md` told projects to set, were reported as unknown keys — failing the recommended `--strict` CI gate. They are now accepted, and matching files are not scanned.

### Changed — skills and process

- **No hardcoded `src/` + `tests/`** in the prompts (13 sites across 5 files); the layout comes from the project.
- **`/sdlc-implement` forbids the sub-agent editing the spec** and verifies it with `git diff`. Its retry loop made deleting a requirement the cheapest fix.
- **A fresh session is required only for `/sdlc-review`**, whose verdict is capped at COMMENT in the implementing session. Spec → implement may share a session.
- **`product.md` has an Alternatives & Positioning section** (status quo included, each row sourced, dated, never invented), and Out of Scope items state their trade-off. `/sdlc-init` asks what people use today instead.
- **Legacy detection, EARS table, ID and slug rules are stated once**, in `CONVENTIONS.md`; skills reference them instead of carrying copies.
- **Diagrams are Mermaid, and the structure view fits the project.** `architecture.md` keeps a System Context `flowchart` (not the experimental `C4Context`), but its mandatory "Container Diagram (C4 Level 2)" is replaced by a **Structure** section whose view is picked from the project's shape — containers only for separately running programs; modules, public API, commands, pipeline, deployment topology or artifact lifecycle otherwise. The Data Flow prose becomes Key Flows sequence diagrams. `entity-dictionary.md` states relationships as an `erDiagram` instead of a table. `/sdlc-plan` checks that every Mermaid block renders.
- **`SPEC:` is the header token everywhere** (was `GENERATED FROM SPEC:` in one skill). **Dates come from `date`**, never memory or a template's example.

### Installer

| Tool | Was | Now |
|---|---|---|
| GitHub Copilot | `~/.github/skills` | `~/.copilot/skills` |
| OpenCode | `~/.opencode/skills` | `~/.config/opencode/skills` |
| Cursor | `~/.cursor/skills` | *(removed — project-scoped; use `--dir .cursor/skills`)* |

Adds `agents` → `~/.agents/skills` (vendor-neutral). Every run sweeps the superseded directories above — only skills this repo ships or used to ship — so an upgrade does not leave two copies; `--keep-legacy` opts out. The documented `--dry-run --tools cursor` example, which exited with "Unknown tool ID", now uses `claude`.

### This repository follows its own method

`.sdlc/` now holds this repo's product, tech and test-strategy docs, `rules.md` (8 rules), problem brief (6 stories, 13 ACs), entity dictionary, architecture, 12 ADRs, and four specs — `VAL` (validator), `INST` (installer), `EVAL` (eval runner), `SKILL` (skill prompts) — with `IMPLEMENTS:`/`COVERS:` headers in the code and tests. `bin/test.sh` runs the validator over the repo with `--strict`. `.sdlc/`'s conventions, templates and validator are symlinks into `skills/sdlc-init/assets/`, so nothing is copied. `LANDSCAPE.md` moved into `.sdlc/docs/product.md`. Prompt requirements are exempted under the no-in-code-verification heading because the validator never scans Markdown — the framework cannot yet trace a requirement into a prompt.

### Tests and CI

- Validator regression suite: 24 → 81 cases, each verified to fail with its fix reverted. New `tests/test_skill_prompts.py`: 16 static invariants over the prompts, each pinning a prompt bug that shipped.
- `evals/run.py`: `absent_regex` no longer passes when the target file is missing; adds `file_absent` and `max_matches`; rejects unknown keys and bad severities; compiles every pattern at lint time.
- New `tests/test_eval_runner.py` (6 cases) and `tests/test_install.sh` (6 cases, adding auto-detect, dry-run and unknown-tool checks).
- `bin/test.sh` runs every check; CI and `zrb skill test` both call it instead of keeping twin command lists.
