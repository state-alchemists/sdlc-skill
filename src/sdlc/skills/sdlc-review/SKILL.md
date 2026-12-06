---
name: sdlc-review
description: "Run deterministic verification (`sdlc check --strict`, tests, lint, map checkers) and an isolated fresh-context review with a Python-computed verdict."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-review

Read `.sdlc/CONVENTIONS.md` (§ Review independence, § Code shape) and `.sdlc/templates/review-report.md`. Reviews are Tier-3 (no approval needed to write the report).

## Primary Path (Deterministic CLI)

```bash
sdlc review <slug>
```

`sdlc review` runs `sdlc check --feature <slug> --strict --with-tests` (tests, lint, traceability, EARS, shape, declaration order and naming across languages, map checkers), spawns an isolated fresh-context reviewer, computes the verdict deterministically in Python, and writes `.sdlc/reviews/<slug>/report-<ts>.md` with `## Verification Evidence` and `Gate candidate`.

## Interactive Fallback (when reviewing in chat without `sdlc review`)

1. **Independence gate (before reading code):** ask whether this session wrote or resumed the implementation (`/sdlc-implement`, `/sdlc-quickfix`, `/sdlc-adopt` Mode C). If yes or uncertain, record in-session context and **cap the verdict at COMMENT**.
2. **Deterministic pass:** run tests, linter, `sdlc check --feature <slug> --strict`. and `sdlc map check` if `.sdlc/map/map.json` exists. If `sdlc` is missing, stop and ask the user to install it.
3. **Judgement pass:** check Correctness, Entity Fidelity, ADR Compliance, Rules Compliance, Test Coverage (verified against step 2 output), and Code Shape (`.sdlc/CONVENTIONS.md § Code shape`) with `file:line` evidence. For every finding state: *If you merge this*, *How you would find out*, and *Gate candidate* (linter rule, `/sdlc-tend` checker, or `none`). Before the session ends, record a durable candidate with `sdlc weed add "<symptom>" --evidence <file:line> --gate <check>`.
4. **Rule-mapped verdict:**
   - **REQUEST CHANGES:** any failing test/lint/checker, validator ERROR, FAIL check, or unlogged rule violation.
   - **COMMENT:** warnings, PARTIAL checks, or in-session review (capped).
   - **REQUEST CHANGES:** add any reviewer edit to the tree: a review must be read-only.
   - **APPROVE:** fresh session, clean deterministic pass, all six checks PASS.
5. Write `.sdlc/reviews/<slug>/report-<TIMESTAMP>.md` (UTC `date -u +%Y-%m-%dT%H-%M-%SZ`).

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff) matching the verdict (PR on APPROVE, fix + re-review on REQUEST CHANGES, plus the `sdlc weed add` line for any nominated Gate candidate), then stop.
