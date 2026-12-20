# Changelog

## 2.0.0 — 2026-12-20

A redesign for people and agents who don't already know the method. `/sdlc` says what to do next, the CLI does the bookkeeping the skills used to do by hand, and specs from other tools can be imported. Major version, because two slash commands are retired.

### Upgrading

Run `pip install -U zrb-sdlc-skill`, then `sdlc install`. Tested from 1.0.3:

- **Removed:** `sdlc-quickfix` and `sdlc-tend`, from every harness home they were installed in.
- **Installed:** the new `/sdlc` router, and fresh copies of the other seven skills.
- **Left untouched:** any skill you wrote yourself, including one named `sdlc` or `sdlc-*`.

| Retired | Use instead |
|---------|-------------|
| `/sdlc-quickfix` | `/sdlc-spec`: a change to an existing spec becomes a delta (ADR-015) |
| `/sdlc-tend` | `/sdlc-map`, whose maintain mode keeps the map in repair |

Existing specs keep working. A spec with no `**Status:**` line counts as approved.

### Added

- **`/sdlc` and `sdlc status`.** `sdlc status` reports the project's state and the one next step, and `--next` prints it as an action block. The new `/sdlc` skill reports the same, and every skill ends its handoff with that block.
- **Draft and approved specs.** A `**Status:** draft` spec reports its missing tags as information instead of failing the gate. Code tagged against a draft spec raises a warning.
- **The CLI does the bookkeeping.**
  - `sdlc spec new | delta | approve` writes and approves specs.
  - `sdlc tag <file> <ID>...` writes or merges a file's trace header in the right comment syntax and place, `.vue`, `.svelte` and `.astro` included.
  - ID ranges (`KEY:REQ-001..005`) are accepted, and the `SPEC:` line is optional.
- **A fix under every finding.** Each `sdlc check` finding says how to clear it, and any `sdlc` command a fix names is checked against the real argument parser.
- **Imports from other spec tools.**
  - `sdlc adopt import kiro | speckit | openspec` writes one draft spec per source spec, which can be approved once its Notes are resolved.
  - `sdlc adopt import legacy` moves the old in-repo layout under `.sdlc/` with `git mv`.
  - `sdlc adopt survey` lists the subsystems to adopt, in order.
- **Smaller surfaces.** `sdlc rules <topic>` prints one section of the conventions. `sdlc check --only trace` and `sdlc init --minimal` are new. Skills follow one five-part shape, at most 60 lines each.

### Changed

- **`sdlc promote` applies a delta whole, or writes nothing.**
  - It reads the shipped quickfix template, adds Test Delta rows to the Test Plan, and places requirements under the exemption heading.
  - It refuses, changing nothing, on a change it cannot place, an ID already in the spec, an already-promoted delta, or a line it cannot read.
- **Brownfield routing.** An approved spec whose code exists but is untagged now leads to `/sdlc-adopt` to tag it, not to `/sdlc-implement`.
- **Legacy layouts** are a warning, not an error. `sdlc init` names any foreign layout it finds next to the project.

### Fixed

- **Reviewer isolation:** a reviewer that edited an untracked file, or rewrote a large file with its size and modification time restored, was not caught.
- **No commits yet:** `sdlc review` and `sdlc check --diff` refused a repository with no commits; HEAD now means the empty tree there.
- **Spec Kit:** `adopt import legacy` no longer moves Spec Kit's `specs/` folder. Only its own folders are skipped, so an old SDLC folder beside them is still found.
- **EARS check:** an apostrophe (`spec's`) could hide a SHALL from the requirement-wording check.
- **Agent-runner tests:** two timing tests failed under load.
- **Gate trust:** several silent traceability misses from #51 are now reported.

## 1.0.3 — 2026-12-07

### Added — an eval case can be judged on its prose, not only measured on its tree

The 27 golden cases — three per skill, 27 in all — were measured with `checks.json`: `file_exists` and `file_absent` against the tree a run left behind. That answers whether a run did the damage it was supposed to avoid. It says nothing about a run that leaves the right tree and explains itself wrongly, which is most of what these skills do.

`evals/judge.py` adds a second layer behind `--judge`. Each case gains a `rubric.json`: criteria with an id, a statement, a severity, and the guidance that says what evidence would satisfy them. The runner sends the case's `input.md`, `rubric.md`, its criteria and the output the skill produced, and reads back a verdict and the evidence for each one.

- **The worst layer decides.** A case the checks pass and the judge fails is a FAIL, never a pass softened to PARTIAL.
- **No verdict is not a pass.** A criterion whose reply omits it, or answers with empty evidence, fails and says which of the two happened.
- **The endpoint is never implied.** `--judge` without `SDLC_EVAL_JUDGE_URL` and `SDLC_EVAL_JUDGE_MODEL` exits 2 and names what is missing; without the flag nothing is sent anywhere.
- **The rubrics are linted before they are used**: bad or duplicate id, a statement under ten characters, a bad severity, a non-list `files`, an unknown key. A case with `rubric.md` and no `rubric.json` is a lint problem, not a silent skip.
- **Its own spec**, `.sdlc/specs/eval-judge/spec.md` (key `EVALJUDGE`, AC-017), rather than an eleventh requirement block pushed into `eval-runner`.
- **Every one of the 27 fails against an empty output directory**, judged layer and all, so a case that passes has something to pass on.

### Fixed — the code review could not run, and never had

This repository has a code review workflow and, until now, not one code review. Four pull requests, four runs, four `startup_failure`, zero jobs, no log, no check run. Two independent faults, either one enough to stop every review:

- **`pull_request_target` is refused at startup on repositories created since.** A nine-line workflow with that trigger ends in `startup_failure` on a fresh repo while the same repo runs `push`, `pull_request` and `workflow_run` normally. `state-alchemists/zrb` predates the cutoff and still runs its own. The workflow now triggers on `workflow_run` after `CI`, which keeps the property the file exists for — the default branch's copy runs, never the pull request's — and starts. The cost, named in the file: the review begins when CI finishes.
- **The command the step calls was never defined here.** The review runs `zrb submit-comment`; that subcommand is defined in zrb's `zrb_init.py` and this repository's copy was never given it. `git-diff`, `review-code` and `submit-comment` are now ported into `zrb_init.py`, behaviour unchanged, and `submit-comment` takes the pull request number from a payload written for it, since a `workflow_run` event does not carry one.

Verified on a throwaway pull request: the run started, the guard admitted it, the head was fetched as objects, the reviewer read the diff and the comment landed on the PR. Nothing a project calls moves.

## 1.0.2 — 2026-12-07

### Fixed — a skill description carrying a colon loads as YAML again

`sdlc-adopt`, `sdlc-plan` and `sdlc-quickfix` declared `description: ... architecture: ...` — an unquoted `: ` inside a plain scalar, which YAML reads as a mapping value. PyYAML raised `ScannerError: mapping values are not allowed here`, so zrb logged a traceback and fell back to "No description" for each of the three.

- **Every description is a double-quoted scalar**, so a colon in prose stays text for any tool that loads `SKILL.md`.
- **The form is a test now:** `tests/test_skill_prompts.py` requires it for all nine skills. Run with the change reverted, it failed on the three old descriptions.

### Changed — `cli/app.py` is a composition root again

`cli/app.py` was a 296-line file that owned every subcommand's flags and handler beside dispatch, one line under the shape gate's 300-line limit, while `install`, `map`, `show` and `weed` already had command modules. Every command now lives under `src/sdlc/cli/commands/`, grouped by responsibility, and `app.py` keeps `main`, parser composition and `--version`.

- **The public surface does not move:** `sdlc.cli.app.main`, every CLI flag, help text, JSON shape and exit code are unchanged.
- The Code Layout tables and the architecture row name the new paths.

## 1.0.1 — 2026-12-06

### Changed — the size and comment gates run by default

A project with no `.sdlc/config.json` used to be reported clean: `ShapeConfig.enabled` and `NamingConfig.enabled` both defaulted to `False`, so `sdlc check` answered `0 errors, 0 warnings` beside a 4,318-line test file. Silence that reads as approval is the worst thing a gate can say, and it said it about two of this tool's own users.

- **Measured without a config:** 300 file lines, 50 function lines, 10 requirements per file and per spec, 10 files per directory, 250 document lines, comment density 0.25, restating and excuse comments.
- **Left opt-in:** naming, declaration order, layout dependencies and import cycles. They are a house style, not a law: measured on a 121,000-line project they produced 81,000 findings and minutes of parsing, which is a migration, not a gate. `sdlc init` still writes them into a project's config.
- **Severity stays `warning`**, so nothing goes red on an upgrade. A project ratifies the rules with `"severity": "error"` and runs `sdlc check --strict`; `sdlc ratchet update` still records a baseline over warnings, which is how an existing repo adopts them without fixing everything first.
- **`no-config` (INFO)** names the situation on every run, with the defaults applied: a repo is now told it is unexamined rather than left to read `exit 0` as a verdict.
- **Not code, never measured:** `.vrma`, `.glb`, `.gltf`, `.webm` and `.wav` join the skipped extensions, and `.zrb` joins the skipped directories, since a 1,000-line animation is an asset and a nested agent worktree is a copy of the tree.

The traceability engine already worked this way (`load_config`: "Absent config is normal: the defaults cover conventional layouts"). The size and comment gates now agree with it.

## 1.0.0 — 2026-12-06

The first release, and the first one on PyPI. `zrb-sdlc-skill` is one installable package carrying the engine, the nine skills and the assets they install. The command is `sdlc`, the import is `sdlc`, and nothing is imported out of the project being checked.

### Breaking — the traceability gate enforces what it claimed

Projects that passed `sdlc-validate.py` before may fail now. A project with one source file carrying both headers and zero test files used to validate clean and exit 0 — as did coverage satisfied by a string literal, a line of unfenced README prose, or a commented-out implementation that kept its header.

- **A tag must sit inside a real comment and open it.** String literals, prose and `# This file does NOT IMPLEMENTS: X` no longer count; a header inside a Python docstring does not either, since `ANNOTATION.md` puts it after the docstring.
- **`IMPLEMENTS:` counts only from a source file, `COVERS:` only from a test file**, classified by path component and filename stem, never substring: Python, Go (`*_test.go`), Maven (`src/test/java`, Failsafe `*IT`), Jest, RSpec, .NET, Gradle (`src/integrationTest/`), Cypress/Playwright (`e2e/`, `cypress/`, `*.cy`, `*.e2e`) and monorepos. `features/` is deliberately not a default: `src/features/` is a component directory more often than a Cucumber suite.
- **Never scanned:** `.md`, `.rst`, `.adoc`, `.txt`, `.log`, `.csv`, `.tsv`, `.json`. `.jsonc`, `.json5` and `.yaml` carry real comments and still count.
- **An unknown `--feature` slug is an ERROR.** It exited 0, so a mistyped slug bought a review an APPROVE.
- **A `REQ-*` under `## NFRs Validated Outside Code` is a WARNING** naming the heading to use instead.
- **The migration ramp is `--relax-tag-roles` / `gate.enforce_tag_roles: false`:** a tag counts wherever it sits, the placement is a WARNING that still says where it belongs, and every relaxed run reports `gate-relaxed`, so it fails `--strict`. A non-boolean `gate` value is an ERROR.

### Added

**The gate**

- `sdlc validate [--root] [--feature] [--strict] [--json] [--exclude] [--relax-tag-roles]` — traceability, EARS and ID hygiene alone.
- `.sdlc/config.json` — optional overrides for source/test classification, comment syntax per extension, headings (renamed or translated), `generated_globs`/`vendored_globs` and scan limits. Lists extend the defaults; a malformed config is an ERROR naming the key.
- `.sdlc/ANNOTATION.md` — per-language comment syntax and header placement, shared by implement, quickfix and adopt. The old "top of every generated source file" guidance produced files that do not run: a `#` above a shebang, two lines above a PEP 263 encoding line, or `<!-- -->` above an XML prolog.
- `## Requirements With No In-Code Verification` exempts `REQ-*`, separately from the NFR heading: exempting what the code is *for* is a bigger claim. Every exempted requirement is reported as `outside-code` on every run, and the two heading patterns are disjoint by construction.
- `ac-uncited` (INFO) closes the upstream half of the chain — a brief AC no active requirement cites.
- Findings no longer vanish silently: an oversized, binary or unreadable file is `skipped-file`, an unclosed code fence is a WARNING naming the line, a misplaced tag is named inside the coverage error it causes, and a test-plan row citing a REMOVED requirement is an ERROR.
- IaC and SQL as implementation: `.tf`, `.tfvars`, `.hcl`, `.yaml` and `.sql` are source, `*.tftest.hcl` is a test stem, and a policy file that gates the merge is a test.
- `comment-excuse` findings for comments saying `for now`, `temporary`, `workaround`, `should be fine`, `probably` or `in theory`; a phrase inside a `constraint` block is silent.
- `naming-glossary`, driven entirely by the project's `## Vocabulary` table (`Use` / `Not`), over every indexed name — Python classes, parameters and locals; JS/TS classes, variables and parameters; Go types, vars and parameters; Rust types, lets and parameters; Java/C#/Kotlin classes, properties and parameters. One finding per name per file, reporting its kind.
- Optional external gates under `.sdlc/config.json` → `gates`: `semgrep` auto-activates when rules exist under `.sdlc/semgrep/`, runs `--metrics=off`, and runs its test fixtures when they sit beside the rules; `lizard` runs `--warnings_only` with a CCN, NLOC and argument threshold. `--no-external` turns both off, and `lizard-complexity` is ratchetable.
- `sdlc show <asset> [--json]` prints a shipped file (`CONVENTIONS.md`, `ANNOTATION.md`, `templates/spec.md`, `map/MAP.md`) before a project has a copy, and refuses unknown or escaping paths.
- `tests-missing` is a WARNING when `--with-tests` runs with no `commands.test`; `sdlc implement` stops and `sdlc review` caps at COMMENT rather than passing an unverified run.
- `Reviewer Isolation`: `sdlc review` fingerprints HEAD, status and diff around the reviewer. An edit is a FAIL and `REQUEST CHANGES`; no git caps the run at PARTIAL.
- Parallel-session protocol: single-writer files are listed, and `.sdlc/keys/<KEY>` turns a Feature Key collision on separate branches into a visible merge conflict.

**The garden**

- `sdlc weed add "<symptom>" --evidence <file:line> --gate <check>`, `sdlc weed list [--status]` and `sdlc weed close <id>`, backed by `.sdlc/weeds.json`. Ids are sequential and never reused; a duplicate symptom is refused. `garden-debt` (INFO) names the number of open weeds.
- `sdlc ratchet update` refuses to write while the run has errors, so an untraced requirement is never frozen into a baseline. A warning-only run still writes.

**The map and the maintain lane**

- `/sdlc-map` writes one page per system and one story per entry point, each carrying the same six sections, plus four checkers so a drifting page fails a build instead of misleading a reader. It needs no `.sdlc/` and no spec: it reads the source. `/sdlc-tend` is the loop that re-runs the checkers and fixes only what the code proves.
- `map.json` declares where pages live, where the register goes, which sections a page carries, which repositories a claim may resolve inside, and which pages are exempt. Every setting has a default; an unknown key stops the run.
- `sdlc map init [--root] [--dry-run] [--json]` installs `.sdlc/map/{MAP.md,map.json,templates/,scripts/}` from the package and never overwrites; `sdlc map check [--json]` runs the checkers and their `--self-test`, returning the worst exit.
- Findings carry their consequence: `review-report.md` gains `If you merge this` and `How you would find out`, and a finding without them is audited as PARTIAL.

**Packaging, extras and pipelines**

- The nine skills are packaged at `src/sdlc/skills/` and listed in `pyproject.toml` package-data, so an installed command and a checkout install the same files.
- `sdlc install [--harness ID,...|all] [--dir PATH] [--uninstall] [--keep-legacy] [--dry-run] [--install-cli] [--list]`. Every run sweeps superseded harness directories, so an upgrade does not leave two copies.
- Optional `[ast]` extra (`tree-sitter`, `tree-sitter-language-pack`) while core `dependencies = []` stays empty: a lazy loader and symbol extractor for JS/TS, Go, Rust, Java, C# and Kotlin, with automatic fallback to the heuristic parsers and one `ast-backend` INFO naming the extra.
- `.github/workflows/code-review.yml`: a same-repository pull request from an owner, member or collaborator gets an LLM review comment, run from the base branch under `pull_request_target` with a pinned `zrb`, so a branch cannot edit the workflow that holds the key.
- `.github/workflows/release.yml`: a `[0-9]*` tag runs the suite, refuses a tag that disagrees with `pyproject.toml`, opens the release, and publishes by trusted publishing, skipping a version whose files are already there. `ci.yml` gained `workflow_call` so the release cannot ship a version the suite never ran.
- A golden eval case for every skill, including `/sdlc-plan`, `/sdlc-review` and `/sdlc-map`, plus `glob_exists` and `glob_contains_regex`, because a timestamped report and generated page names are not fixed paths.

### Changed

- **One installable product.** Assets ship as package data under `src/sdlc/assets/`; `sdlc init` reads them from the installed package, copies only project-owned files, and reports `copied` and `skipped` only. There is no `.sdlc/tools/`, no refresh step, and no second copy to drift ([ADR-014](.sdlc/docs/adr/ADR-014-one-installed-engine.md)). [ADR-001](.sdlc/docs/adr/ADR-001-chat-skills-not-a-cli.md) and [ADR-003](.sdlc/docs/adr/ADR-003-one-stdlib-validator-file.md) are superseded.
- The distribution is `zrb-sdlc-skill`, in the same PyPI family as `zrb`, `zrb-avatar` and `zrb-board`. The command stays `sdlc`.
- The traceability engine is a package of ten modules under `src/sdlc/traceability/`, each under 300 lines, after `validate.py` reached 1,929 lines. Six long functions were split; output and exit codes are unchanged.
- The regression suite is a 54-line runner over `tests/traceability_cases/` — nine subject files of 87 to 253 lines — instead of one 1,812-line file.
- `sdlc check` and `sdlc validate` group repeated INFO findings by check: this repository went from 33 lines to three groups plus the tooling note, and `validate` from 17 to one. `--verbose` prints every finding; `--json` was and remains complete.
- `sdlc check --feature` applies `.sdlc/ratchet.json`, so ratcheted legacy warnings no longer break feature workflows. `comment-excuse` is ratchetable, so existing legacy comments can be pinned and only new ones fail.
- Skills: no hardcoded `src/` and `tests/` (13 sites across 5 files); `/sdlc-implement` forbids the sub-agent editing the spec and verifies it with `git diff`; a fresh session is required only for `/sdlc-review`; `product.md` has an Alternatives & Positioning section; legacy detection, the EARS table, ID and slug rules are stated once in `CONVENTIONS.md`.
- Diagrams are Mermaid with the view picked from the project's shape — containers only for separately running programs, modules, public API, commands, pipeline, deployment topology or artifact lifecycle otherwise. `SPEC:` is the header token everywhere, and dates come from `date`.
- Installer destinations: GitHub Copilot `~/.copilot/skills`, OpenCode `~/.config/opencode/skills`, new `agents` → `~/.agents/skills`, and Cursor removed as machine-wide because it is project-scoped — use `--dir .cursor/skills`.
- Coherence pass after the package, garden and map changes: `sdlc-init` reads shipped files through `sdlc show` instead of an `assets/` folder the installed skill does not have; the implement skill's nonexistent `--worktree` flag is gone; CONVENTIONS, AGENTS, architecture, tech, test-strategy, README and the product doc name the current paths, ADRs and CI image.

### Fixed

- **The gate survives a file it cannot parse:** `ast.parse` raises `ValueError`, not `SyntaxError`, on a NUL byte, so one binary-ish `.py` file killed the run. It is now skipped like any other unparseable source.
- **Declaring `gates` no longer fails `--strict`** with `Unknown config section 'gates'`; it is listed in `ENGINE_ONLY_CONFIG_KEYS`. `layout.generated_globs` and `layout.vendored_globs`, which `ANNOTATION.md` told projects to set, are accepted too.
- **`sdlc implement` preserves uncommitted `.sdlc/` files:** it snapshots the tree and reverts only what the agent modified, created or deleted, and works without `.git`.
- **Vendored and brownfield directories are skipped by default** — `vendor/`, `third_party/`, `.terraform`, `.gradle`, `.idea`, `.vscode`, `.cache`, `Pods`, `DerivedData`, `.nuxt`, `.svelte-kit`, `.turbo`, `htmlcov` — still overridable through `scan.scan_directories`.
- **Block-comment markers inside string literals** no longer count as excuses.
- **C# and Kotlin under `[ast]`:** `.cs` asks the language pack for `csharp` (not `c_sharp`) and both spellings are tried; any provider exception means "unavailable" instead of a traceback. Kotlin `Boolean` returns are recognised through a case-insensitive match plus a direct-child fallback, and Kotlin `import` headers are collected.
- **EARS false negatives now warn with the fix:** "SHALL be fast and user-friendly", "AFTER x … SHALL", several SHALL clauses in one requirement, a bare "SHALL". **False positives removed:** the canonical `WHERE …, IF …, THEN … SHALL` and `UNLESS` inside quoted UI copy.
- **Prose no longer defines IDs:** `- REQ-001 was the hardest one` raised a duplicate-ID error, and `- AC-777 was DELETED in March` disabled the citation check.
- **Fenced examples** in a spec were parsed as definitions; the fence tracker now closes only on the same character, at least as long, with no info string.
- **An `(AC-NNN)` citation without a colon** skipped the citation check.
- **A comment after an apostrophe** (`msg := "it's here" // IMPLEMENTS: …`) was dropped; strings are now scanned with one active quote, and an unpartnered quote opens nothing.
- **Templates are project-owned for real:** renaming `## Test Plan`, rewording the exemption heading or dropping the bold from `**Feature Key:**` no longer breaks validation.
- **`docs/architecture.md` alone is no longer a legacy marker** — MkDocs, Docusaurus and Diátaxis emit it. It made `/sdlc-init` refuse to write steering documents on projects that never used these skills.
- **A requirement repeated under an exemption heading keeps its definition**, so the note is no longer EARS-checked in place of the requirement.
- **The shipped map checkers no longer wear one repository's folders:** they read `map.json` instead of a baked-in page root, register path and seven tier names.

### Removed

- The `tests/test_sdlc_validate.py` and `src/sdlc/validate.py` shape exemptions — the gate reports 0 warnings with no engine or test-file exemption.
- `.sdlc/tools/` and the per-project `sdlc-validate.py` copy. An older project may still carry `.sdlc/tools/sdlc-validate.py`; it is inert and can be deleted.
- `skills/sdlc-init/assets/`, the Bash libraries in `bin/lib/`, and Cursor's machine-wide destination.

### Migration

- **A mapped project moves its tree once:** `mkdir -p .sdlc/map && git mv MAP.md map.json scripts _docs .sdlc/map/`, then move the pages to `.sdlc/map/pages/` and set `"pages": [".sdlc/map/pages"]` and `"unknowns": ".sdlc/map/unknowns"` in `.sdlc/map/map.json`.
- **A brownfield project pins its legacy comments** with `sdlc ratchet update` before running `--strict`, and relaxes tag roles with `--relax-tag-roles` until the headers are where they belong.
- **`bin/install.sh` is a wrapper over `sdlc install`.** `--tools` became `--harness`, and the log prefix is `[sdlc install]`.

### Tests and CI

- Validator regression suite: 24 → 81 cases, each verified to fail with its fix reverted; `tests/test_skill_prompts.py` pins 16 static prompt invariants; new `tests/test_eval_runner.py` and `tests/test_install.sh`.
- `evals/run.py`: `absent_regex` no longer passes when the target file is missing; adds `file_absent` and `max_matches`; rejects unknown keys and bad severities; compiles every pattern at lint time. Case linting lives in `evals/case_definition.py` (ADR-012).
- `bin/test.sh` runs every check, and CI calls it instead of keeping a twin command list.

### This repository follows its own method

`.sdlc/` holds this repo's product, tech and test-strategy docs, `rules.md`, problem brief, entity dictionary, architecture, ADRs and its specs — `VAL`, `INST`, `EVAL`, `SKILL`, `MAP` — with `IMPLEMENTS:`/`COVERS:` headers in the code and tests, and `bin/test.sh` running the validator over the repo with `--strict`.
