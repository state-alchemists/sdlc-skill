# SDLC AI Plugin

A standalone, stdlib-only `sdlc` CLI (`src/sdlc/`) paired with thin chat skills (`skills/sdlc-*/SKILL.md`) for spec-driven development and codebase maintenance. Deterministic mechanics run in Python; chat skills handle human interviews and semantic judgement.

- **Works everywhere:** humans, CI, `zrb`, `agy`, Claude Code, Codex, Gemini, Copilot, OpenCode, and ~30 `SKILL.md`-compatible tools all call the same zero-dependency `sdlc` CLI.
- **Project-owned templates:** `.sdlc/templates/` lives in your repo; edit them to change generated shapes without forking.

## Install

```bash
# 1. Install the standalone CLI (Python 3.8+, stdlib only)
pipx install -e .                             # or: pip install -e .

# 2. Install chat skills into detected AI coding tools
bin/install.sh                                # auto-detect installed tools
bin/install.sh --tools claude,codex,gemini    # specific tools (or --tools all)
bin/install.sh --dir .claude/skills           # project-scoped install
bin/install.sh --uninstall --tools all        # remove only skills this repo owns
```

**Upgrade:** `git pull && bin/install.sh`, then run `sdlc init` (or `/sdlc-init`) in each project to refresh `.sdlc/tools/sdlc-validate.py` without touching your templates or `config.json`.

## Quick start

```bash
# Once per project
/sdlc-init                 # scaffolding (`sdlc init`) + steering docs + rules.md
/sdlc-plan                 # problem brief + entity dictionary + ADRs + architecture

# Per feature
/sdlc-spec <feature>       # EARS spec + Code Layout + test plan (`sdlc key claim`)
sdlc implement <slug>      # bounded coding loop + `.sdlc/` guard + `sdlc check --strict`
sdlc review <slug>         # deterministic gates + fresh isolated review + Python verdict

# Maintenance & brownfield
/sdlc-quickfix <slug>      # 1–3 REQ delta + `sdlc promote <delta> --yes`
/sdlc-adopt                # relocate legacy `.sdlc/`, reverse-engineer specs, annotate
/sdlc-map                  # map unfamiliar code + install drift checkers
/sdlc-tend                 # re-run checkers, triage drift, write at most 1 PLANT checker
```

## Deterministic CLI (`sdlc`)

Every command supports `--json` for outer AI agents (`zrb chat`, `agy`, `claude`) and exits `0` clean, `1` warnings under `--strict`, `2` errors, `3` recursion blocked (`SDLC_DEPTH`):

| Command | What it enforces |
|---|---|
| `sdlc --version` | Prints the package version, or says the tree is an uninstalled checkout. |
| `sdlc init [--dry-run] [--json]` | Copies missing `.sdlc/` scaffolding, refreshes validator, never overwrites `templates/` or `config.json`, detects stack/linters. |
| `sdlc key claim <KEY> <slug>` | Atomically creates `.sdlc/keys/<KEY>` and rejects collisions. |
| `sdlc check [--feature <slug>] [--strict] [--with-tests] [--json]` | Traceability, EARS, AC citations, configurable multi-language code-shape (`file-length`, `function-length`, `dir-fanout`, `doc-length`), S-I-D + A/HC/LC naming (`naming-*`), declaration order (`decl-order`), `Code Layout` + `Depends on` layering, import cycles, over-commenting, `.sdlc/ratchet.json`, and map/project gates. |
| `sdlc ratchet update` | Pins brownfield shape warning counts in `.sdlc/ratchet.json` so violations may only decrease. |
| `sdlc promote <delta> --yes` | Rewrites `ADDED`/`MODIFIED`/`REMOVED` requirements into `spec.md` without renumbering IDs and archives the delta. |
| `sdlc implement <slug> [--runner auto\|zrb\|claude\|codex\|agy] [--plan-only]` | Runs headless coder with `.sdlc/` auto-revert guard, `sdlc check --strict` retry loop (cap 2), and `SDLC_DEPTH` recursion limit. |
| `sdlc review <slug> [--runner auto\|...] [--deterministic-only]` | Runs `sdlc check --strict` + tests/lint first, invokes an isolated fresh-context reviewer, maps `APPROVE`/`COMMENT`/`REQUEST CHANGES` in Python, and writes `report-<ts>.md` with `## Verification Evidence` and `Gate candidate`. |

## Traceability & code shape

Specs declare `**Feature Key:** <KEY>`, and code carries one-line comment headers (see [CONVENTIONS.md](skills/sdlc-init/assets/CONVENTIONS.md) and [ANNOTATION.md](skills/sdlc-init/assets/ANNOTATION.md)):

```python
# SPEC: .sdlc/specs/user-auth/spec.md
# IMPLEMENTS: AUTH:REQ-001, AUTH:NFR-002     # source file header
# COVERS: AUTH:REQ-001, AUTH:UT-001          # test file header
# @sdlc AUTH:REQ-001                         # inline above the implementing unit
```

Wire CI with one blocking step: `sdlc check --strict` (or zero-install `python3 .sdlc/tools/sdlc-validate.py --strict`, or a stdlib zipapp built from `src/sdlc`).

## Repository layout & verification

| Path | Role |
|---|---|
| `src/sdlc/` | Modular stdlib Python CLI (`config/`, `artifacts/`, `checks/`, `agents/`, `workflow/`, `cli/`) |
| `skills/sdlc-*/SKILL.md` | Thin chat skills (interviews, synthesis, CLI routing) |
| `skills/sdlc-init/assets/` | Single copy of templates, `CONVENTIONS.md`, `ANNOTATION.md`, `config.json`, `sdlc-validate.py` |
| `skills/sdlc-map/assets/` | Map contract (`MAP.md`), `map.json`, templates, and 4 checkers + `run_checkers.py` |
| `tests/`, `evals/`, `bin/test.sh` | Regression suites, deterministic golden evals, and full CI gate (including dogfood `sdlc check --strict`) |

```bash
bin/test.sh
```

## Limitations

- **Interactive approvals stay prompt-level** when invoked via chat skills; CLI mutations require explicit `--yes`.
- **Semantic edge cases remain review-level:** configurable `naming.*` and `shape.*` gates catch structural/lexical S-I-D, A/HC/LC, declaration order, restating comments, layering, and cycles across Python, Go, JS/TS, Rust, and Java/C#/Kotlin; nuanced domain naming and subtle comment accuracy stay in `sdlc review`.
- **Specs are snapshots** updated explicitly via `/sdlc-quickfix` or `/sdlc-adopt`.
