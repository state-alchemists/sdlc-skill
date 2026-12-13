---
name: sdlc-review
description: "Use when a change is ready for a verdict and the session that wrote it cannot approve it. Runs deterministic verification (`sdlc check --strict`, tests, lint, map checkers) and a fresh-context reviewer, with the verdict computed in Python."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-review

Read `.sdlc/CONVENTIONS.md` (§ Review independence, § Code shape) and `.sdlc/templates/review-report.md`. Reviews are Tier-3 (no approval needed to write the report).

**CLI first:** `sdlc --version`. Missing? Stop and ask the user to install it — every step below needs it, so find out before step 1 rather than after.

## Choosing the slug

Both paths need a `<slug>`. Use the one the user named. When the command was run bare, pick the spec whose `## Code Layout` covers the changed files (`git diff --name-only HEAD`), state which you chose and why, and ask instead of guessing when two specs fit.

## Primary Path (Deterministic CLI)

```bash
sdlc review <slug>
```

`sdlc review` runs `sdlc check --feature <slug> --strict --with-tests` (tests, lint, traceability, EARS, shape, declaration order and naming across languages, map checkers), spawns an isolated fresh-context reviewer, computes the verdict deterministically in Python, and writes `.sdlc/reviews/<slug>/report-<ts>.md` with `## Verification Evidence` and `Gate candidate`.

The reviewer is stopped once it has printed nothing for `SDLC_AGENT_IDLE_TIMEOUT` (300s by default), and a stopped reviewer records `provenance: timeout`, which caps the verdict at COMMENT. A long review that keeps printing is never cut; a wedged one is. Which agent answers is `agent.runner` from `.sdlc/config.json`; `auto` takes the first of `zrb`, `claude`, `codex`, `agy` on PATH, and `zrb` runs as `zrb chat --interactive false --sandbox true`. Pass `--runner <name>` to choose deliberately, and if the run went quiet, re-run with a runner that answers before trusting the verdict.

## Interactive Fallback (when reviewing in chat without `sdlc review`)

1. **Independence gate (before reading code):** ask whether this session wrote or resumed the implementation (`/sdlc-implement`, `/sdlc-quickfix`, `/sdlc-adopt` Mode C). Read the conversation first; put the question to the user only when the conversation does not settle it. If the answer is yes or uncertain, record in-session context and **cap the verdict at COMMENT**.
2. **Deterministic pass:** run the tests and linter named in `.sdlc/config.json` → `commands`, then `sdlc check --feature <slug> --strict`, and `sdlc map check` if `.sdlc/map/map.json` exists. A `commands` entry that is empty is not a pass — say so.
3. **Judgement pass:** check Correctness, Entity Fidelity, ADR Compliance, Rules Compliance, Test Coverage (verified against step 2 output), and Code Shape (`.sdlc/CONVENTIONS.md § Code shape`) with `file:line` evidence. For every finding state: *If you merge this*, *How you would find out*, and *Gate candidate* (linter rule, `/sdlc-tend` checker, or `none`).
4. **Verdict, first rule that matches:**
   - **REQUEST CHANGES:** any failing test, lint or checker; a validator ERROR; a FAIL check; an unlogged rule violation; or any edit the reviewer made to the tree outside its own report.
   - **COMMENT:** warnings, PARTIAL checks, or an in-session review (capped).
   - **APPROVE:** fresh session, clean deterministic pass, all six checks PASS.
5. **Write the report** (Tier-3): `.sdlc/reviews/<slug>/report-<TIMESTAMP>.md` (UTC `date -u +%Y-%m-%dT%H-%M-%SZ`).

**"Read-only" is a scope, not a mode.** The reviewer writes nothing but its report — no source, no test, no spec, no `weeds.json`, and no edit made "to help". Everything else it wants to change is named in the handoff below, never written here.

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff) matching the verdict (PR on APPROVE, fix + re-review on REQUEST CHANGES). Put the `sdlc weed add "<symptom>" --evidence <file:line> --gate <check>` line for each nominated Gate candidate in that block as a next action rather than running it: the review leaves the tree exactly as it found it. Then stop.
