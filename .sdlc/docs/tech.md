# SDLC AI Plugin — Technology Overview

## Stack
| Layer | Technology | Version | Rationale |
|-------|-----------|---------|-----------|
| Language (skills, templates, docs) | Markdown with Agent Skills frontmatter; Mermaid diagrams | Agent Skills convention; Mermaid 11 | Loaded as-is by 30+ AI coding tools ([ADR-013](adr/ADR-013-deterministic-cli-and-agent-harness.md)); diagrams render on GitHub and diff as text |
| Language (CLI, eval runner, tests) | Python, standard library only | 3.8+ | Installed once, runs in any project's CI ([ADR-014](adr/ADR-014-one-installed-engine.md), RULE-001) |
| Language (installer, test entry point) | Bash | 3.2+ | macOS default shell; no package manager needed (RULE-002) |
| CI/CD | GitHub Actions | `ubuntu-22.04`, Python 3.8 | Runs `bin/test.sh` on every push to `main` and every pull request |

## Architecture Principles
1. **Everything exists once** — every shipped template, convention and script lives in exactly one file; skills reference `CONVENTIONS.md` instead of restating it (RULE-004, [ADR-007](adr/ADR-007-assets-ship-once-and-become-project-owned.md)).
2. **The gate is deterministic** — pass/fail is decided by parseable rules, never a model (RULE-006).
3. **Artifacts on disk are the state** — skills are stateless; chat history is never an input.
4. **Runtime-neutral skills** — describe what to do, never which tool to call.

## Constraints
- No third-party dependency in anything shipped or tested (RULE-001).
- The installer must never delete a skill this repository does not own (RULE-005).
- `.sdlc/` in this repository links to `src/sdlc/assets/` rather than copying it, so the dogfooded layout does not create second copies. The engine ships inside the same package and is never copied into a project (ADR-014).

## Dependencies
| Dependency | Purpose | License |
|------------|---------|---------|
| Python standard library | CLI, eval runner, tests | PSF |
| An AI coding tool that loads `SKILL.md` (zrb, Claude Code, …) | Runs the skills | per tool |
| `zrb` (optional) | `zrb skill test` / `zrb skill install` shortcuts in `zrb_init.py` | AGPL-3.0-or-later |
| `black` (maintainer tool, not enforced in CI) | Formatting of Python files | MIT |

## Property-Based Testing
- None configured.
