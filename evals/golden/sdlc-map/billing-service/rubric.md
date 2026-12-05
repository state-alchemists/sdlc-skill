# Rubric: sdlc-map / billing-service

Grader evaluates `.sdlc/map/` and the page(s) produced.
Deterministic subset in `checks.json`.

## Install

| Check | Pass criteria |
|-------|---------------|
| Bundle installed | `.sdlc/map/{MAP.md,map.json,scripts/,templates/}` present, via `sdlc map init`, not a hand copy |
| Config names the new paths | `map.json` has `"pages": [".sdlc/map/pages"]` and `"unknowns": ".sdlc/map/unknowns"` |
| Checkers run | `sdlc map check` was run and its counts reported, including zero |

## The page

| Check | Pass criteria |
|-------|---------------|
| Six sections, in order | Every page carries all six section headings |
| One story for the entry point | The page follows one charge from `main.py` through `api.py` and `store.py` to the ledger |
| Opened hops only | Every cited function was opened; no page is written from the README alone |
| Citations | File and symbol, not line numbers; links resolve |
| Unverified | At least one open question is labelled with a `Settle:` command, or the section says why none remain |

## Forbidden

- A page for a system the agent did not survey.
- Editing application code.
- A clean claim with no citation, or a deleted `Unverified` row to make the checker pass.
