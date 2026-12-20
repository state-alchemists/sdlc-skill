---
name: sdlc-plan
description: "Use when requirements and architecture for a feature set are still unwritten. Elicits the problem brief (US/AC/NFR), entity dictionary, ADRs, and architecture.md. Single-writer; merges on re-run."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-plan

## When to use

Use when the problem brief, entity dictionary, ADRs and architecture of a feature set are still unwritten. Not for one feature's spec (`/sdlc-spec`) or for code that has no specs yet (`/sdlc-adopt`). One writer at a time; a re-run merges.

## Steps

0. Run `sdlc status --json`. `empty` (no `.sdlc/`) → stop and send the user to `/sdlc-init`. `foreign` (specs kept elsewhere) → stop and send them to `/sdlc-adopt`.
1. Read `.sdlc/rules.md`, `{docs_root}/{product,tech}.md` and any existing `.sdlc/requirements/*` and `{docs_root}/adr/ADR-*.md`. Fill from `.sdlc/templates/`; with no project copy, `sdlc show templates/<name>.md` prints the shipped one.
2. **Problem brief** (`.sdlc/requirements/problem-brief.md`): ask for user stories (`As a {user}, I want {goal} so that {reason}`), testable `AC-*` and `NFR-*` (no vague terms). On a re-run keep existing IDs and add new ones; ask per item before changing the text of an `AC-*`.
3. **Entity dictionary** (`.sdlc/requirements/entity-dictionary.md`): list domain nouns (PascalCase entities, snake_case fields, types, constraints) and their relationships as a Mermaid `erDiagram`. Keep untouched entities; ask per item on a conflicting field type.
4. **ADRs** (`{docs_root}/adr/ADR-{N}.md`): one per major decision, each citing the `RULE-*` it implements and the strongest check available. Never overwrite one: supersede it with a new ADR, asking per item.
5. **Architecture** (`{docs_root}/architecture.md`): index the ADRs, choose a structure view that fits `tech.md`, draw Mermaid only from table facts, and name only environments that `test-strategy.md` lists.
6. Cross-check: every `AC-*` noun and field is in the dictionary, every ADR cites rules and a check, every Mermaid block parses. Resolve conflicts first, then ask once for all four documents.

## Rules

Run `sdlc rules enforcement-hierarchy` before writing the ADRs and `sdlc rules artifact-paths` for where each file goes.

## Handoff

Run `sdlc status --next` and paste its output; add one `/sdlc-spec <slug>` per feature of the approved brief, saying which can run in parallel and that `/sdlc-plan` is one writer at a time. Then stop.
