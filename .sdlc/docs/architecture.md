# Architecture: SDLC AI Plugin

## System Context

```mermaid
flowchart LR
    dev["Developer<br/>gives intent, approves writes"]
    tool["AI coding tool<br/>zrb, Claude Code, Codex, Gemini, Copilot, ~30 more"]
    pkg["sdlc package<br/>src/sdlc + its assets"]
    project["Target project<br/>.sdlc/, AGENTS.md, source, tests"]
    ci["Project CI"]
    dev -->|"slash command, answers, approvals"| tool
    tool -->|"plan, diff, questions"| dev
    pkg -->|"sdlc install ships the skills"| tool
    tool -->|"runs sdlc commands in a shell"| pkg
    pkg -->|"reads and writes files, runs the gates"| project
    ci -->|"pipx install, then sdlc check --strict"| pkg
```
- **Developer** — gives the intent, answers the interview, and approves every write (see `.sdlc/CONVENTIONS.md` § Approval tiers).
- **AI coding tool** — any runtime that loads `SKILL.md` files. It carries out the workflow and calls the CLI for the deterministic half.
- **`sdlc` package** — one stdlib-only engine. It owns both the gates and the asset bundle it scaffolds from, so the code a developer runs and the code CI runs are the same install.
- **Target project** — holds every durable artifact, and no engine copy. Chat history is never state.
- **Project CI** — installs the same package and runs the same gates; it is the enforcement point, not a second implementation ([ADR-014](adr/ADR-014-one-installed-engine.md)).

## Structure — what lives where

Nothing here is a running service, so C4 containers don't apply. What matters is **which copy is authoritative and what refreshes it**. The design has one rule: a copy that can drift is a bug, so the engine is never copied into a project.

```mermaid
flowchart LR
    subgraph repo["This repo (authoritative)"]
        engine["src/sdlc/<br/>CLI, gates, traceability engine"]
        assets["src/sdlc/assets/<br/>templates, CONVENTIONS, ANNOTATION,<br/>config.json, map/"]
        skills["src/sdlc/skills/sdlc-*/SKILL.md"]
    end
    subgraph machine["Developer machine"]
        installed["pipx venv<br/>sdlc + its assets"]
        toolskills["~/.tool/skills/sdlc-*"]
    end
    subgraph project["Target project .sdlc/ (project-owned)"]
        owned["templates/, config.json<br/>CONVENTIONS.md, ANNOTATION.md"]
        artifacts["docs/, requirements/, specs/, reviews/, map/<br/>weeds.json + tags in source and tests"]
    end
    ci["Project CI"]
    repo -->|"pipx install ."| installed
    repo -->|"sdlc install"| toolskills
    toolskills -->|"sdlc init, only if missing"| owned
    installed -->|"sdlc validate / sdlc check"| artifacts
    ci -->|"same install, same command"| installed
```

| Copy | Lives at | Authoritative? | Refreshed by |
|------|----------|----------------|--------------|
| Engine and asset bundle (source) | this repo, `src/sdlc/` | **Yes** — edit here, nowhere else | `git pull`, then `pipx install --force .` |
| Installed CLI | the `pipx` venv | No | `pipx install --force .` |
| Installed skills | `~/.<tool>/skills/sdlc-*`, or a `--dir` target | No | `sdlc install` (also sweeps superseded install paths); `bin/install.sh` runs it from a checkout |
| Templates, `config.json` | project `.sdlc/` | **Yes, for that project** | `sdlc init` only adds a missing file; edit by hand otherwise |
| `CONVENTIONS.md`, `ANNOTATION.md` | project `.sdlc/` | No, unless the project appended to them | `sdlc init` only adds them; a skill may replace one after an approved diff |
| Specs, docs, reviews, code tags | project `.sdlc/` and source tree | **Yes** — the traceability record | the skills, with approval |
| Map and weeds | project `.sdlc/map/`, `.sdlc/weeds.json` | **Yes, for that project** | `sdlc map init`/`check`, `sdlc weed` |
| Per-project engine | *nowhere* | — | removed by [ADR-014](adr/ADR-014-one-installed-engine.md) |

## Components

### Skills

Nine thin routers. They keep the interviews, approvals and judgement calls; every deterministic step is a CLI command.

| Component | Responsibility | Dependencies |
|-----------|---------------|-------------|
| `sdlc-init` | Installs `.sdlc/` scaffolding; writes steering docs, `AGENTS.md`, `rules.md` | `sdlc init`, asset bundle |
| `sdlc-plan` | Problem brief (`US-*`/`AC-*`/`NFR-*`), entity dictionary, ADRs, architecture | Steering docs, `rules.md` |
| `sdlc-spec` | A new `spec.md` per feature (EARS requirements, design, test plan; claims a Feature Key), or an `ADDED/MODIFIED/REMOVED` delta to an existing one, implemented and promoted into `spec.md` | Problem brief, entity dictionary, `sdlc status --feature`, `sdlc promote` |
| `sdlc-implement` | Runs the bounded coding loop; verifies tests, lint and gates ([ADR-011](adr/ADR-011-single-delegation-that-cannot-edit-the-spec.md)) | `spec.md`, `ANNOTATION.md`, `sdlc check` |
| `sdlc-review` | Deterministic pass, then an isolated reviewer; verdict mapped in Python ([ADR-008](adr/ADR-008-rule-mapped-verdicts-and-review-independence.md)) | `spec.md`, rules, ADRs, `sdlc review` |
| `sdlc-adopt` | Relocates legacy artifacts, reverse-engineers specs, annotates code ([ADR-010](adr/ADR-010-legacy-detection-by-content.md)) | Asset bundle, `sdlc-init` phases |
| `sdlc-map` | Maps unfamiliar code, one page per system; installs drift checkers. Maintain mode re-runs them, triages drift and writes at most one `PLANT`-tested checker | `sdlc map init`, `sdlc map check`, `.sdlc/map/` |

### Package

| Part | Module | Responsibility |
|------|--------|----------------|
| Entry point | `cli/app.py` | Parser composition, dispatch, exit codes |
| Commands | `cli/commands/` | Per-subcommand flags and handlers; `--json` on every command |
| Gates | `checks/` | Shape, naming, glossary, declaration order, layering, comments, rules audit, ratchet, unified report |
| Traceability | `traceability/` | Specs, EARS, IDs, tag roles and coverage, split by concern; behind `sdlc validate` and inside `sdlc check` |
| Config | `config/` | Typed `.sdlc/config.json`, defaults, stack/linter discovery |
| Artifacts | `artifacts/` | Spec layout, Feature Key claims, rules parsing, quickfix promotion, symbol parsing |
| Workflows | `workflow/` | Deterministic `init`, `implement` and `review` orchestrators |
| Adopt | `adopt/` | `sdlc adopt survey` and `sdlc adopt import`: the subsystem survey and the Kiro, Spec Kit, OpenSpec and legacy importers |
| Garden | `garden/` | Weed register, open-debt summary, and the `sdlc weed` store |
| Map | `map/` | Installing the map bundle under `.sdlc/map/` |
| Glossary | `checks/glossary.py` | Vocabulary parsing and the dictionary-backed naming gate |
| Agents | `agents/` | `AnyAgentRunner` contract and the headless subprocess runner |
| Assets | `assets/` | The one copy of templates, `CONVENTIONS.md`, `ANNOTATION.md`, `config.json`, and the map bundle |

### Repository

| Part | Technology | Responsibility |
|------|-----------|----------------|
| Installer | `src/sdlc/installer/`, with `bin/install.sh` as a thin wrapper | Copies the packaged skills into each harness's skills directory, sweeps superseded paths, never touches skills it doesn't own |
| Eval runner | `evals/run.py` + `evals/golden/` | Lints golden cases; grades a skill's output against deterministic checks ([ADR-012](adr/ADR-012-deterministic-evals.md)) |
| Test suite | `tests/`, `bin/test.sh` | Traceability, CLI, workflow, installer, prompt invariants, and the `--strict` gate over this repo |

## Key Decisions

| ADR | Title | Status |
|-----|-------|--------|
| [ADR-001](adr/ADR-001-chat-skills-not-a-cli.md) | Chat skills are the interface, not a CLI | Superseded by ADR-013 |
| [ADR-002](adr/ADR-002-traceability-lives-in-the-code.md) | Traceability tags live in source and test comments | Accepted |
| [ADR-003](adr/ADR-003-one-stdlib-validator-file.md) | The validator is one stdlib-only Python file | Superseded by ADR-014 |
| [ADR-004](adr/ADR-004-tags-count-only-in-real-comments-in-the-right-file.md) | A tag counts only in a real comment, in the right kind of file | Accepted |
| [ADR-005](adr/ADR-005-feature-keys-and-immutable-ids.md) | Feature Keys namespace per-feature IDs; IDs are immutable | Accepted |
| [ADR-006](adr/ADR-006-one-spec-per-feature-in-canonical-ears.md) | One `spec.md` per feature, in canonical uppercase EARS | Accepted |
| [ADR-007](adr/ADR-007-assets-ship-once-and-become-project-owned.md) | Assets ship once and become project-owned | Accepted, amended by ADR-014 |
| [ADR-008](adr/ADR-008-rule-mapped-verdicts-and-review-independence.md) | Review verdicts are mapped by rule and capped without independence | Accepted |
| [ADR-009](adr/ADR-009-exemptions-only-by-explicit-heading.md) | Coverage exemptions only by explicit, separate headings | Accepted |
| [ADR-010](adr/ADR-010-legacy-detection-by-content.md) | Legacy layouts are detected by content | Accepted |
| [ADR-011](adr/ADR-011-single-delegation-that-cannot-edit-the-spec.md) | Implementation is one delegation that may not edit the spec | Accepted |
| [ADR-012](adr/ADR-012-deterministic-evals.md) | Evals are deterministic checks, with no LLM judge | Accepted |
| [ADR-013](adr/ADR-013-deterministic-cli-and-agent-harness.md) | A deterministic CLI and agent harness beside thin skills | Accepted |
| [ADR-014](adr/ADR-014-one-installed-engine.md) | One installed engine; nothing is copied into a project | Accepted |
| [ADR-015](adr/ADR-015-merge-quickfix-into-spec-and-tend-into-map.md) | `sdlc-quickfix` merges into `sdlc-spec`, `sdlc-tend` into `sdlc-map` | Accepted |

## Key Flows

The artifacts involved, and how IDs link them, are in [`entity-dictionary.md`](../requirements/entity-dictionary.md).

### Feature loop — spec to verdict

The two things readers get wrong are marked: the sub-agent never writes `.sdlc/`, and review independence depends on the session, not the spec.

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant S as Skill (AI tool)
    participant A as Coding sub-agent
    participant P as Project files
    participant V as sdlc package
    participant R as Review sub-agent
    Dev->>S: /sdlc-spec user-auth
    S->>P: read brief, entity dictionary, rules
    S-->>Dev: draft spec.md
    Dev->>S: approve
    S->>P: write specs/user-auth/spec.md and keys/AUTH
    Dev->>S: /sdlc-implement user-auth
    S->>A: spec path and inlined rules.md
    A->>P: code and tests with IMPLEMENTS / COVERS / @sdlc tags
    Note over A,P: never writes under .sdlc/ (checked by git diff)
    S->>V: sdlc check --feature user-auth --strict
    V->>P: parse every spec, scan comments for tags
    V-->>S: findings and exit code
    Note over S,A: on failure, re-delegate to fix code, max 2 retries
    Dev->>S: /sdlc-review user-auth (fresh session)
    S-->>Dev: did this session write the code?
    Dev->>S: no
    S->>V: sdlc review user-auth
    V-->>S: deterministic evidence
    S->>R: spec, changed files, validator output
    R-->>S: PASS / FAIL / PARTIAL per check, with file:line
    S->>P: write reviews/user-auth/report-ts.md
    S-->>Dev: verdict mapped by rule, capped at COMMENT if in-session
```

### Install and upgrade

There is one install and one refresh point. A project never holds a copy of the engine, so there is nothing to re-sync inside it.

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant I as install.sh
    participant T as ~/.tool/skills
    participant C as pipx venv
    participant S as sdlc-init
    participant P as Project .sdlc/
    Dev->>C: pipx install --force .
    Dev->>I: sdlc install
    I->>T: remove retired and superseded sdlc-* skills (ours only)
    I->>T: copy src/sdlc/skills/sdlc-* (SKILL.md only)
    Dev->>S: /sdlc-init in each project
    S->>P: add missing templates, CONVENTIONS.md, ANNOTATION.md, config.json
    Note over S,P: existing files are never overwritten
    alt legacy layout detected
        S-->>Dev: scaffolding only, run /sdlc-adopt
        Dev->>S: /sdlc-adopt
        S->>P: git mv artifacts under .sdlc/, then run init Phases 3b-5
    end
```

## Deployment

No servers. Nothing runs outside the developer's machine and their CI.

| Environment | Infrastructure | Strategy |
|-------------|---------------|----------|
| Developer machine | `pipx install zrb-sdlc-skill` for the engine, `sdlc install` for the skills | Upgrade = `pipx upgrade zrb-sdlc-skill && sdlc install`, then `sdlc init` in each project to add any new template |
| This repo's CI | GitHub Actions, `ubuntu-22.04`, Python 3.8 (the supported floor) | `bin/test.sh` on every push to `main` and every pull request |
| Target project's CI | Whatever the project uses | `pipx install zrb-sdlc-skill` (or the repo), then `sdlc check --strict` as a blocking step |
