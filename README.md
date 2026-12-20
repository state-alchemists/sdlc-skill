# SDLC AI Plugin

A standalone, stdlib-only `sdlc` CLI (`src/sdlc/`) paired with thin chat skills (`src/sdlc/skills/sdlc*/SKILL.md`, shipped inside the package) for spec-driven development and codebase maintenance. Deterministic mechanics run in Python; chat skills handle human interviews and semantic judgement.

- **Works everywhere:** humans, CI, `zrb`, `agy`, Claude Code, Codex, Gemini, Copilot, OpenCode, and ~30 `SKILL.md`-compatible tools all call the same zero-dependency `sdlc` CLI.
- **Project-owned templates:** `.sdlc/templates/` lives in your repo; edit them to change generated shapes without forking.

## Install

```bash
# 1. Install the CLI — the package carries the skills
pipx install zrb-sdlc-skill                       # or: pip install zrb-sdlc-skill
# Optional: Tree-sitter AST parsing for JS/TS, Go, Rust, Java, C#, Kotlin
pip install 'zrb-sdlc-skill[ast]'                 # or: pipx inject zrb-sdlc-skill tree-sitter tree-sitter-language-pack

# 2. Install the chat skills into AI coding harnesses
sdlc install                                  # every harness whose home exists
sdlc install --harness claude,codex           # specific harnesses (repeatable)
sdlc install --harness all                    # every known harness
sdlc install --dir .claude/skills             # project-scoped install
sdlc install --list                           # the ids --harness accepts
sdlc install --uninstall --harness all        # remove only the skills this package owns
```

**From a checkout:** `bin/install.sh` runs the same command against `src/`, so a
machine with no `sdlc` yet can install the skills that will call it.

**Upgrade:** `pipx upgrade zrb-sdlc-skill && sdlc install`, then run `sdlc init` (or `/sdlc-init`) in each project. `sdlc init` only adds missing files: your templates and `config.json` stay yours, and the engine was never copied into the project to begin with.

## Quick start

```bash
# Not sure where to start? Any project, any time
/sdlc                 # reads `sdlc status`, names the one next step; writes nothing

# Once per project
/sdlc-init                 # scaffolding (`sdlc init`) + steering docs + rules.md
/sdlc-plan                 # problem brief + entity dictionary + ADRs + architecture

# Per feature
/sdlc-spec <feature>       # a new EARS spec (`sdlc spec new`), or a delta to an existing one (`sdlc spec delta` + `sdlc promote <delta> --yes`)
sdlc implement <slug>      # bounded coding loop + `.sdlc/` guard + `sdlc check --strict`
sdlc review <slug>         # deterministic gates + fresh isolated review + Python verdict

# Maintenance & brownfield
/sdlc-adopt                # relocate legacy `.sdlc/`, reverse-engineer specs, annotate
/sdlc-map                  # map unfamiliar code + install drift checkers; maintain mode keeps them in repair
```

## Deterministic CLI (`sdlc`)

Every command supports `--json` for outer AI agents (`zrb chat`, `agy`, `claude`) and exits `0` clean, `1` warnings under `--strict`, `2` errors, `3` recursion blocked (`SDLC_DEPTH`):

| Command | What it enforces |
|---|---|
| `sdlc --version` | Prints the package version, or says the tree is an uninstalled checkout. |
| `sdlc init [--dry-run] [--no-baseline] [--minimal] [--json]` | Copies missing `.sdlc/` scaffolding from the package, never overwrites an existing file, and detects stack/linters. In a project that already has source files and no `.sdlc/ratchet.json` it also records the shape baseline (what `sdlc ratchet update` writes), so existing lint debt does not fail `sdlc implement`; `--no-baseline` skips that, and `--minimal` writes only `.sdlc/config.json` (the older `--config-only` still works). `--dry-run` prints `would create:` and the paths. |
| `sdlc key claim <KEY> <slug>` | Atomically creates `.sdlc/keys/<KEY>` and rejects collisions. |
| `sdlc validate [--feature <slug>] [--strict] [--json] [--verbose] [--relax-tag-roles]` | Traceability, EARS, ID hygiene, and AC citations only — the fast, dependency-free gate. |
| `sdlc check [--feature <slug>] [--only trace] [--strict] [--with-tests] [--no-external] [--json] [--verbose]` | Traceability, EARS, AC citations, configurable multi-language code-shape (`file-length`, `function-length`, `dir-fanout`, `doc-length`), verb-first, specific, no-abbreviation naming (`naming-*`), declaration order (`decl-order`), `Code Layout` + `Depends on` layering, import cycles, over-commenting, optional `semgrep` (`.sdlc/semgrep/` + `--test`) and `lizard` complexity gates, `.sdlc/ratchet.json`, and map/project gates. `--only trace` runs just the traceability checks, like `sdlc validate`. |
| `sdlc weed add <symptom> --evidence <file:line> --gate <check>` | Records one correction and the gate that prevents it in `.sdlc/weeds.json`. |
| `sdlc weed list [--status open\|pruned] [--json]` | Shows the recorded corrections; `sdlc weed close <id>` marks one closed. |
| `sdlc map init [--dry-run] [--json]` | Installs the map bundle under `.sdlc/map/`, never overwriting a file. |
| `sdlc map check [--json]` | Runs the map checker suite and its `--self-test` pass. |
| `sdlc show <asset> [--json]` | Prints a shipped asset (`CONVENTIONS.md`, `ANNOTATION.md`, `templates/spec.md`, `map/MAP.md`) before the project has a copy. |
| `sdlc status [--next] [--feature <slug>] [--json]` | Read-only. Names the project's state (`foreign`, `empty`, `untraced`, `scaffolded`, `drafted`, `approved`, `partial`, `green`), the one skill to run next, and the facts behind it. Never runs your tests, always exits 0. |
| `sdlc adopt survey [--json]` / `adopt import <kiro\|speckit\|openspec\|legacy> [path] [--dry-run] [--json]` | `survey` is read-only: each subsystem's files, lines, tagged files and the files elsewhere that import it, most depended-on first, then the next `/sdlc-adopt` step. `import` writes one draft spec per Kiro, Spec Kit or OpenSpec spec (original IDs kept in an `## Imported IDs` table, requirements it could not map cleanly noted, the source left alone), or `git mv`s the legacy layout. `spec approve` refuses a draft until its Notes are cleared. |
| `sdlc ratchet update [--json]` | Pins an existing project's shape warning counts as a baseline in `.sdlc/ratchet.json` so violations may only decrease; refuses while errors remain. |
| `sdlc spec new <slug> --key KEY` / `delta <slug>` / `approve <slug>` | Claims the key and writes a draft spec; writes a stamped quickfix delta and prints the next free `REQ-*`; sets `**Status:** approved <today>` unless a placeholder or a non-trace error is left. `--dry-run` previews. |
| `sdlc tag <file> <ID>...` | Writes or merges the file's `IMPLEMENTS:` (source) or `COVERS:` (test) header in its comment syntax, after the shebang/docstring, sorted with ranges, wrapped after a comma. Refuses undefined IDs. `--role`, `--dry-run`. |
| `sdlc promote <delta> --yes` | Rewrites `ADDED`/`MODIFIED`/`REMOVED` requirements into `spec.md` without renumbering IDs and archives the delta. |
| `sdlc implement <slug> [--runner auto\|zrb\|claude\|codex\|agy] [--plan-only]` | Runs headless coder with `.sdlc/` auto-revert guard, `sdlc check --strict` retry loop (cap 2), and `SDLC_DEPTH` recursion limit. |
| `sdlc review <slug> [--runner auto\|...] [--deterministic-only]` | Runs `sdlc check --strict` + tests/lint first, invokes an isolated fresh-context reviewer, maps `APPROVE`/`COMMENT`/`REQUEST CHANGES` in Python, and writes `report-<ts>.md` with `## Verification Evidence` and `Gate candidate`. |

## Traceability & code shape

Specs declare `**Feature Key:** <KEY>`, and code carries one-line comment headers (see [CONVENTIONS.md](src/sdlc/assets/CONVENTIONS.md) and [ANNOTATION.md](src/sdlc/assets/ANNOTATION.md)):

```python
# SPEC: .sdlc/specs/user-auth/spec.md
# IMPLEMENTS: AUTH:REQ-001, AUTH:NFR-002     # source file header
# COVERS: AUTH:REQ-001, AUTH:UT-001          # test file header
# @sdlc AUTH:REQ-001                         # inline above the implementing unit
```

A correction becomes state, not a note: record it with `sdlc weed add`, let `sdlc check` report the open debt, and close it only when its gate is green. Comments that excuse the code (`for now`, `temporary`, `workaround`) are flagged as `comment-excuse`, and a name that uses a word the entity dictionary avoids is `naming-glossary`.

Wire CI with one blocking step: `sdlc check --strict` (add `--with-tests` once `commands.test` is wired; or `sdlc validate --strict` for traceability alone). The gate lives in the installed package; the project keeps only its own artifacts.

## Repository layout & verification

| Path | Role |
|---|---|
| `src/sdlc/` | Modular stdlib Python CLI and the one copy of its assets (`assets/`, `traceability/`, `config/`, `artifacts/`, `checks/`, `garden/`, `map/`, `agents/`, `workflow/`, `cli/`) |
| `src/sdlc/skills/sdlc*/SKILL.md` | Thin chat skills (interviews, synthesis, CLI routing), shipped inside the package |
| `src/sdlc/assets/` | The one copy of templates, `CONVENTIONS.md`, `ANNOTATION.md`, `config.json`; installed by `sdlc init` |
| `src/sdlc/assets/map/` | Map contract (`MAP.md`), `map.json`, templates, and the four checkers + `run_checkers.py` |
| `tests/`, `evals/`, `bin/test.sh` | Regression suites, deterministic golden evals, and full CI gate (including dogfood `sdlc check --strict`) |

```bash
bin/test.sh
```

## Limitations

- **Interactive approvals stay prompt-level** when invoked via chat skills; CLI mutations require explicit `--yes`.
- **`--with-tests` needs a test command.** A project with no `commands.test` gets a `tests-missing` warning, `sdlc implement` stops, and `sdlc review` can reach only `COMMENT`.
- **Reviewer isolation is proven, not assumed.** `sdlc review` fingerprints the worktree before and after the reviewer; an edit is a `Reviewer Isolation` FAIL and `REQUEST CHANGES`, and a project without git caps the verdict at `COMMENT`.
- **Semantic edge cases remain review-level:** configurable `naming.*` and `shape.*` gates catch structural and lexical naming rules, the entity dictionary's avoided words (`naming-glossary`), declaration order, restating comments, layering, and cycles across Python, Go, JS/TS, Rust, and Java/C#/Kotlin; nuanced domain naming and subtle comment accuracy stay in `sdlc review`.
- **Specs are snapshots** updated explicitly via `/sdlc-spec` (a delta) or `/sdlc-adopt`.
