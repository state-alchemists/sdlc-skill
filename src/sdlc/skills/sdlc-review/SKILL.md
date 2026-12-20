---
name: sdlc-review
description: "Use when a change or repository diff is ready for an independent verdict. Works on any repo with zero .sdlc/ specs (only .sdlc/config.json expected) or full spec-driven repos; runs deterministic checks, language best practices, OWASP audit, and an isolated reviewer."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-review

## When to use

Use when a change or diff is ready for an independent verdict. Works on any repository, with no `.sdlc/` specs (only `.sdlc/config.json` expected) or with full specs. Not to write or fix code: the reviewer changes nothing in source, tests, specs, config or `weeds.json`. Read-only is a scope, not a mode.

## Steps

0. Run `sdlc status --json` (add `--feature <slug>` in spec mode). CLI missing → ask the user to install it and stop. If `.sdlc/config.json` is missing and the user wants project-pinned opinions, suggest `sdlc config init` in the handoff; do not create it during a review.
1. Choose the scope. Diff or path mode (no `.sdlc/specs/`, or `--diff`/`--paths` given): review `git diff HEAD` plus untracked files, a range (`--diff main..HEAD`) or paths (`--paths <glob>`). Spec mode (`.sdlc/specs/<slug>/spec.md` exists): use the named `<slug>`, or the spec whose `## Code Layout` covers `git diff --name-only HEAD`; ask rather than guess when two fit.
2. Run `sdlc review` (diff), `sdlc review --diff main..HEAD` (branch) or `sdlc review <slug>` (spec). It runs `sdlc check --strict --with-tests` on the scope, spawns an isolated fresh-context reviewer with the diff and the language guides, computes the verdict in Python and prints the report (spec mode writes `.sdlc/reviews/<slug>/report-<ts>.md`; `--write` forces it). `SDLC_AGENT_IDLE_TIMEOUT` (300s) caps the verdict at `COMMENT` on timeout; `--runner <zrb|claude|codex|agy>` picks the agent, `--deterministic-only` runs the gates alone.

**Without `sdlc review` (reviewing in chat)**

3. **Independence gate, before reading code:** ask whether this session wrote or resumed the implementation (`/sdlc-implement`, `/sdlc-spec` on a delta, `/sdlc-adopt` when it tags code, or direct edits). Check the conversation first; ask only when unsettled. If yes or unsure, record it and cap the verdict at COMMENT.
4. Run `sdlc check --diff --strict --with-tests` (spec mode: `--feature <slug>` instead of `--diff`) and `sdlc map check` if `.sdlc/map/map.json` exists. Load `sdlc show languages/<lang>.md` (`python`, `go`, `rust`, `typescript`, `java`, `csharp`, `kotlin`) for each language and read `AGENTS.md` / `CLAUDE.md`.
5. Judge, with `file:line` evidence: correctness and edge cases (null or empty, errors, concurrency, regression tests); security (OWASP Top 10: authorization, injection, secrets, path traversal, unsafe deserialization, SSRF); language idioms; code shape (line limits, file size, complexity, directory cohesion, names, comments); compliance with specs, `.sdlc/rules.md` and ADRs when they exist. For each systemic finding say *if you merge this*, *how you would find out* and the *gate candidate* (a `.sdlc/config.json` option, linter or Semgrep rule, `/sdlc-map` maintain-mode checker, or none).
6. Verdict, first rule that matches. REQUEST CHANGES: a failing test, lint, typecheck or checker, a validator ERROR, a FAIL check, an unlogged rule violation, or a reviewer edit outside its own report. COMMENT: warnings, PARTIAL checks, or an in-session review. APPROVE: fresh session, clean checks, every applicable check PASS.
7. Print the report in the review-report template; in spec mode write it to `.sdlc/reviews/<slug>/report-<TIMESTAMP>.md` (no need to ask).

## Rules

`sdlc rules review-independence` (a session that wrote the code cannot approve it), `sdlc rules code-shape`, `sdlc rules enforcement-hierarchy` (where each gate candidate belongs).

## Handoff

Run `sdlc status --next` and paste its output, matching the verdict. For each gate candidate add `sdlc weed add "<symptom>" --evidence <file:line> --gate <check>` (and any `.sdlc/config.json` option) as a next action; do not run them. Then stop.
