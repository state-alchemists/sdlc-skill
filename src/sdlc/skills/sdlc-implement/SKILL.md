---
name: sdlc-implement
description: "Use after a spec is approved, to build it under the project's gates. Runs `sdlc implement <slug>` (`.sdlc/` write guard, `sdlc check --strict`, retry cap 2) or codes directly under the same rules."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-implement

## When to use

Use after a spec is approved, to build it under the project's gates. Not for a draft spec (`/sdlc-spec <slug>` approves it) or a project with no spec (`/sdlc-adopt`).

## Steps

0. Run `sdlc status --json --feature <slug>`. A missing spec or `## Test Plan`, or a `**Status:**` of `draft`, means stop and recommend `/sdlc-spec <slug>`. `sdlc --version` failing means ask the user to install the CLI and stop.
1. Take the CLI path unless it cannot do the job: the user declined the install, it exited non-zero after its retries, or it refused with `nested agent invocation blocked by SDLC_DEPTH`. Say which happened and use the direct path only on the user's word.
2. Ask once for approval to build, then run `sdlc implement <slug>`. It keeps `.sdlc/` unchanged (reverting stray edits), runs `sdlc check --feature <slug> --strict --with-tests` (with `sdlc map check` when mapped) and retries twice. On `tests-missing`, ask the user to set `commands.test` first: a green build with no test run is not green. `--plan-only` shows the prompt; run parallel features in separate git worktrees.

**Direct path (coding in this session)**

3. Follow the layout in `.sdlc/config.json` (never a new top-level root), the spec's `## Code Layout` and `sdlc rules code-shape`.
4. Write each file's `IMPLEMENTS:`/`COVERS:` header with `sdlc tag <file> <KEY:ID>...`, never by hand; place `@sdlc` tags as `sdlc rules header-mechanics` says.
5. Do NOT modify anything under `.sdlc/`, except the recorded correction of step 6. After edits, `git diff --name-only -- .sdlc/` must show only `.sdlc/weeds.json`; revert anything else.
6. Do not refactor unrelated files. Record each anti-pattern you meet with `sdlc weed add "<symptom>" --evidence <file:line> --gate <check>` and fix none of them here.
7. Run the tests and linter in `.sdlc/config.json` → `commands`, then `sdlc check --feature <slug> --strict` (and `sdlc map check` if mapped). An empty `commands` entry is not a pass: name it in the handoff. Retry at most twice.

## Rules

`sdlc rules code-shape`, `sdlc rules review-independence` (the reviewer must be a fresh session), `sdlc rules header-mechanics`.

## Handoff

Run `sdlc status --next` and paste its output; it names `sdlc review <slug>` (or `/sdlc-review <slug>` in a fresh session). Then stop.
