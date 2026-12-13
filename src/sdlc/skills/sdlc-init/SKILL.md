---
name: sdlc-init
description: "Use when a project has no `.sdlc/` yet, to set it up for spec-driven development. Runs `sdlc init` for scaffolding, then interviews or drafts steering documents and `.sdlc/rules.md`."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-init

Read `.sdlc/CONVENTIONS.md`; on a first run, `sdlc show CONVENTIONS.md` prints the installed copy. Fill every document from `.sdlc/templates/<name>.md`; obtain dates from `date +%Y-%m-%d`.

## Phase 1: Discover & Branch

List the repo root, source directories, README, and manifests (`pyproject.toml`, `package.json`, `go.mod`, `Cargo.toml`, `pom.xml`). Apply `sdlc show CONVENTIONS.md` § Legacy layout (by content, never by directory name):

- **Legacy layout confirmed** → run Phase 2 only (never write steering docs beside legacy ones — they would form a parallel tree), name the triggering markers, and hand off to `/sdlc-adopt` (which completes setup).
- **Artifacts already under `.sdlc/`** → brownfield path (fill missing docs / `.sdlc/rules.md`; do not route to `/sdlc-adopt`).
- **Greenfield** (no source/README) → Phase 2, then Phase 3a. **Brownfield** → Phase 2, then Phase 3b.

## Phase 2: Scaffolding (`sdlc init`)

Run `sdlc init --dry-run` and install on one Tier-2 affirmative. Upgrade rules:

| File | On re-run |
|---|---|
| `templates/*.md` | **Never overwrite.** Install only missing templates. |
| `config.json` | **Never overwrite.** Records project layout and shape limits. |
| `CONVENTIONS.md`, `ANNOTATION.md` | Diff `sdlc show CONVENTIONS.md` against the project copy; replace only after approval (Tier-1 if modified). |

On the legacy branch, stop after Phase 2 with an action block (CONVENTIONS.md § Session handoff):

```
Next, in a fresh session:

  [ ] /sdlc-adopt      relocates <legacy paths> under .sdlc/ and finishes setup
```

## Phase 3–4: Steering Documents (Tier-2 batch)

- **3a Greenfield:** interview one question at a time for `product.md` (problem, users, success, scope/out-of-scope, alternatives, stakeholders), `tech.md` (stack, constraints), and `test-strategy.md` (levels, naming, CI gates, environments).
- **3b Brownfield:** derive `tech.md` and `test-strategy.md` from manifests/CI, draft `product.md` from README, interview gaps, and present the full draft for approval.
- Write `AGENTS.md` at repo root and `{product,tech,test-strategy}.md` under `layout.docs_root` (default `.sdlc/docs/`).

## Phase 5: Constitution (`.sdlc/rules.md`)

Elicit `RULE-001`–`RULE-998` (categories: `Forbidden Patterns`, `Required Patterns`, `Compliance & Security`, `Quality Gates`, `Coding Standards`; `RULE-999` is `Process` Override sentinel).

- For every banned pattern, record the **paved-road replacement** and enforcing linter/checker (`.sdlc/CONVENTIONS.md` § Enforcement hierarchy).
- Ask which project linters cap function length, enforce naming/declaration order (`.sdlc/CONVENTIONS.md` § Code shape), and block cross-layer imports; wire the test command and those linters into `test-strategy.md` and `.sdlc/config.json` → `commands` (`--with-tests` warns when `commands.test` is empty).
- Before writing a review-only rule, ask once if an API constraint, linter, or checker can enforce it instead. Modifying an existing rule is Tier-1.

## Phase 6: Verify & Handoff

Run `sdlc check`. If `sdlc` is missing, stop and ask the user to install it. Confirm layout overrides in `.sdlc/config.json` (never assume a fixed layout), recommend adding `sdlc check --strict` to CI, then end with a Session handoff action block:

```
Next, in a fresh session:

  [ ] /sdlc-plan       elicit the problem brief, entities, ADRs and architecture
```
