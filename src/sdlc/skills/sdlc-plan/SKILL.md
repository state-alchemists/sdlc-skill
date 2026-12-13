---
name: sdlc-plan
description: "Use when requirements and architecture for a feature set are still unwritten. Elicits the problem brief (US/AC/NFR), entity dictionary, ADRs, and architecture.md. Single-writer; merges on re-run."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-plan

Read `.sdlc/CONVENTIONS.md`, `.sdlc/rules.md`, `{docs_root}/{product,tech}.md`, and any existing `.sdlc/requirements/*` or `{docs_root}/adr/ADR-*.md`. Fill from `.sdlc/templates/`; when the project has no copy, `sdlc show templates/<name>.md` prints the shipped one. On legacy paths, read in place and route to `/sdlc-adopt`.

## Workflow

1. **Problem brief (`.sdlc/requirements/problem-brief.md`):** elicit user stories (`As a {user}, I want {goal} so that {reason}`), testable `AC-*`, and `NFR-*` (no vague terms). On re-run, keep existing IDs verbatim and append new ones; changing an existing `AC-*` text is Tier-1.
2. **Entity dictionary (`.sdlc/requirements/entity-dictionary.md`):** extract domain nouns (PascalCase entities, snake_case fields, types, constraints) and relationships in a Mermaid `erDiagram`. Merge untouched entities; conflicting field types are Tier-1.
3. **ADRs (`{docs_root}/adr/ADR-{N}.md`):** one per major decision. Never overwrite — supersede with a new ADR (Tier-1). Each ADR cites the `RULE-*` it implements and states the strongest verification mechanism available (`.sdlc/CONVENTIONS.md` § Enforcement hierarchy).
4. **Architecture (`{docs_root}/architecture.md`):** index ADRs, pick a structure view fitted to `tech.md`, draw Mermaid diagrams only from table facts, and include only real environments from `test-strategy.md`.
5. **Cross-check & approve:** confirm every AC noun/field is in the entity dictionary, every ADR cites rules and verification, and every Mermaid block parses. Resolve Tier-1 conflicts first, then present all four artifacts as one Tier-2 batch.

## Handoff

End with a paste-ready Session handoff action block (CONVENTIONS.md § Session handoff) listing one `/sdlc-spec <slug>` per feature from the approved brief (naming parallelizable specs, noting `/sdlc-plan` is single-writer), then stop.
