---
name: sdlc-implement
description: "Use after a spec is approved, to build it under the project's gates. Runs `sdlc implement <slug>` (`.sdlc/` write guard, `sdlc check --strict`, retry cap 2) or codes directly under the same rules."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-implement

Read `.sdlc/CONVENTIONS.md` (§ Code shape, § Review independence), `.sdlc/ANNOTATION.md`, `.sdlc/config.json`, `.sdlc/rules.md`, and `.sdlc/specs/<slug>/spec.md`. Missing spec or `## Test Plan`, or a spec whose `**Status:**` line is `draft`? Stop and recommend `/sdlc-spec <slug>` (to approve it).

**CLI first:** `sdlc --version`. Missing? Stop and ask the user to install it — the primary path cannot run without it.

## Which Path

Take the CLI. Switch to the Direct Execution fallback only when the CLI cannot do the job: the user declined the install step above asked for, the CLI exited non-zero after its retries, or it refused with `nested agent invocation blocked by SDLC_DEPTH`. Say which happened, then continue only on the user's word.

## Primary Path (Deterministic CLI)

Get one Tier-2 approval, then run:

```bash
sdlc implement <slug>
```

The CLI enforces `.sdlc/` immutability (auto-reverting unauthorized edits), runs `sdlc check --feature <slug> --strict --with-tests` (including `sdlc map check` if mapped), and retries up to 2 times. If it reports `tests-missing`, stop and ask the user to wire `commands.test` before continuing — a green implementation with no test run is not green. Use `--plan-only` to inspect the assembled prompt first; run parallel features in separate git worktrees.

## Direct Execution Fallback (when implementing in this session)

1. Follow the project's existing layout in `.sdlc/config.json` (never invent a new top-level root), the spec's `## Code Layout`, and `.sdlc/CONVENTIONS.md § Code shape` (public above `_private` helpers, S-I-D + A/HC/LC names, constraint-only comments).
2. Write each file's `IMPLEMENTS:`/`COVERS:` header with `sdlc tag <file> <KEY:ID>...`, never by hand; place any `@sdlc` tags per `.sdlc/ANNOTATION.md`.
3. **Do NOT modify anything under `.sdlc/`, with one exception: the weed line from step 4.** Verify `git diff --name-only -- .sdlc/` is empty after edits — `.sdlc/weeds.json` is the only path allowed to appear — and revert every other unauthorized `.sdlc/` change immediately.
4. Do NOT stealth-refactor unrelated files; record each encountered anti-pattern with `sdlc weed add "<symptom>" --evidence <file:line> --gate <check>`, and fix none of them in this feature.
5. Run the tests and linter named in `.sdlc/config.json` → `commands`, then `sdlc check --feature <slug> --strict`, and `sdlc map check` if `.sdlc/map/map.json` exists. An empty `commands` entry is not a pass — name it in the handoff. Fix errors and shape/layout/order warnings in code (retry cap 2).

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff) recommending `sdlc review <slug>` (or `/sdlc-review <slug>` in a fresh session per `.sdlc/CONVENTIONS.md` § Review independence), then stop.
