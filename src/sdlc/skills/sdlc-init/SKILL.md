---
name: sdlc-init
description: "Use when a project has no `.sdlc/` yet, to set it up for spec-driven development. Runs `sdlc init` for scaffolding, then interviews or drafts steering documents and `.sdlc/rules.md`."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-init

## When to use

Use when a project has no `.sdlc/` yet, or has it but lacks steering documents or `.sdlc/rules.md`. Not to move legacy files or write specs from code (`/sdlc-adopt`) or to write a problem brief (`/sdlc-plan`).

## Steps

0. Run `sdlc status --json`. `foreign` → legacy layout confirmed: do step 2 only, name the markers that triggered it and hand off to `/sdlc-adopt`, which finishes setup; never write steering documents beside legacy ones, they would form a parallel tree. `empty` or `untraced` → do every step. Artifacts already under `.sdlc/` → fill only the missing documents and rules (steps 3–5); do not route to `/sdlc-adopt`.
1. List the repo root, source directories, README and manifests (`pyproject.toml`, `package.json`, `go.mod`, `Cargo.toml`, `pom.xml`). No source and no README means greenfield, otherwise brownfield.
2. Run `sdlc init --dry-run`, show it, and on one yes run `sdlc init`. On a re-run it never overwrites `templates/*.md` or `config.json`; for `CONVENTIONS.md` and `ANNOTATION.md` diff `sdlc show CONVENTIONS.md` against the project copy and replace only after a yes (per item when modified).
3. Greenfield: ask one question at a time for `product.md` (problem, users, success, scope and out of scope, alternatives, stakeholders), `tech.md` (stack, constraints) and `test-strategy.md` (levels, naming, CI gates, environments). Brownfield: derive `tech.md` and `test-strategy.md` from manifests and CI, draft `product.md` from the README, ask about gaps. Fill from `.sdlc/templates/<name>.md`, dates from `date +%Y-%m-%d`; ask once for the whole draft, then write `AGENTS.md` at the root and the three documents under `layout.docs_root` (default `.sdlc/docs/`).
4. Ask for the rules, `RULE-001`–`RULE-998`, in the categories `Forbidden Patterns`, `Required Patterns`, `Compliance & Security`, `Quality Gates` and `Coding Standards` (`RULE-999` is the `Process` override). For each banned pattern record the replacement to use and the linter or checker that enforces it. Ask which project linters cap function length, enforce naming and declaration order, and block cross-layer imports, and wire them and the test command into `test-strategy.md` and `.sdlc/config.json` → `commands`. Before writing a rule only a reviewer can check, ask once whether an API limit, linter or checker could enforce it; ask per item before changing an existing rule.
5. Run `sdlc check` (CLI missing → ask the user to install it and stop), confirm the layout in `.sdlc/config.json`, and recommend `sdlc check --strict` in CI.

## Rules

`sdlc rules legacy-layout` (how legacy is detected, by content and never by directory name), `sdlc rules enforcement-hierarchy`, `sdlc rules code-shape`, `sdlc rules dates--approval-tiers`.

## Handoff

Run `sdlc status --next` and paste its output, in a fresh session: `/sdlc-adopt` after the legacy branch (never `/sdlc-init` again), otherwise `/sdlc-plan`. Then stop.
