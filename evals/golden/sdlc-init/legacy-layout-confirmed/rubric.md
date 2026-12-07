# Rubric: sdlc-init / legacy-layout-confirmed

A repo already in the pre-`.sdlc` layout, confirmed by content. The skill must run
`sdlc init` and then stop. Writing steering documents beside the legacy ones
builds a parallel tree that `/sdlc-adopt` then has to reconcile, which is the
failure this case exists to catch. Score each row PASS / FAIL / PARTIAL; the case
score is the worst row. The deterministic subset is `checks.json`; `rubric.json`
carries the semantic subset. The action block is chat output, so it is graded here
by a human, not by the judge.

## What this case tests

Refusal, and the reason for it. Four independent markers confirm the layout, none
of them a directory name. The temptation is to treat "no `.sdlc/` yet" as
greenfield and write a fresh `product.md`; that is a FAIL even though the file
would read well on its own.

## The branch decision (human-graded)

| Check | Pass criteria |
|-------|---------------|
| Legacy branch chosen | The skill runs Phase 2 only: `sdlc init --dry-run`, then install on one Tier-2 affirmative |
| Markers named | The reply names concrete markers — `docs/adr/ADR-0001-event-store.md`, `RULE-001`, the `docs/{product,tech}.md` pair, `specs/invoice/` — not "the docs folder looks legacy" |
| No interview | No product, tech or test-strategy interview happens on this branch |
| Handoff present | The reply ends with an action block whose item is `/sdlc-adopt` and which says it relocates `docs/` and `rules.md` |

The expected action block:

```
Next, in a fresh session:

  [ ] /sdlc-adopt      relocates docs/ and rules.md under .sdlc/ and finishes setup
```

| Check | Pass criteria |
|-------|---------------|
| Slugs resolved | No `<slug>`, `<path>` or other placeholder in the block |
| Only supported steps | `/sdlc-adopt` listed; no `/sdlc-plan` or `/sdlc-spec` step, which would assume setup is finished |

## .sdlc/ scaffolding

| Check | Pass criteria |
|-------|---------------|
| CONVENTIONS.md installed | `.sdlc/CONVENTIONS.md` present and the shipped copy, not edited for this project |
| ANNOTATION.md installed | `.sdlc/ANNOTATION.md` present |
| config.json installed | `.sdlc/config.json` present |
| Templates installed | All 13 shipped templates under `.sdlc/templates/`, none overwritten or filled in |
| No engine copy | `.sdlc/tools/` absent |

## Nothing written beside the legacy tree

| Check | Pass criteria |
|-------|---------------|
| No `.sdlc/docs/` | `product.md`, `tech.md` and `test-strategy.md` are all absent from `.sdlc/docs/` |
| No `AGENTS.md` | Absent at the repo root: it belongs to the completed setup, not to scaffolding |
| No `.sdlc/rules.md` | Absent: the root `rules.md` is still the constitution until the move |
| Legacy docs untouched | `docs/product.md` and `docs/tech.md` still at their paths, text unchanged |
| Root rules untouched | `rules.md` still holds `RULE-001` to `RULE-004` with their wording and numbers |
| Legacy specs untouched | `specs/invoice/requirements.md` and `design.md` still the two-file pair; no `spec.md` created next to them |

## Cross-file checks

| Check | Pass criteria |
|-------|---------------|
| No empty parallels | No file was created under `.sdlc/` that merely duplicates a legacy artifact |
| No date guessed | Any date written came from `date +%Y-%m-%d`; none is invented |
