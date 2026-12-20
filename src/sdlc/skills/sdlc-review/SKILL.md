---
name: sdlc-review
description: "Use when a change or repository diff is ready for an independent verdict. Works on any repo with zero .sdlc/ specs (only .sdlc/config.json expected) or full spec-driven repos; runs deterministic checks, language best practices, OWASP audit, and an isolated reviewer."
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-review

Works on **any repository** — no `.sdlc/specs/` or templates required. Read `.sdlc/CONVENTIONS.md` (§ Review independence, § Code shape) when present, otherwise inspect via `sdlc show CONVENTIONS.md`. Load the repo's language guide(s) on demand via `sdlc show languages/<lang>.md` (`python`, `go`, `rust`, `typescript`, `java`, `csharp`, `kotlin`).

**CLI first:** `sdlc --version`. Missing? Stop and ask the user to install it. If `.sdlc/config.json` is missing and the user wants project-pinned opinions, suggest `sdlc config init` in the handoff (do not create it during a read-only review).

## Choosing scope (Zero-Artifact Diff Mode vs Spec Mode)

- **Diff / Path mode (default when no `.sdlc/specs/` exist or `--diff`/`--paths` is given):** review `git diff HEAD` (plus untracked files), a branch range (`--diff main..HEAD`), or specific paths (`--paths <glob>`). No `<slug>` needed.
- **Spec mode (when `.sdlc/specs/<slug>/spec.md` exists):** use the named `<slug>`, or pick the spec whose `## Code Layout` covers `git diff --name-only HEAD` (ask instead of guessing when two specs fit).

## Primary Path (Deterministic CLI)

```bash
sdlc review                      # zero-artifact diff review (working tree)
sdlc review --diff main..HEAD    # branch diff review
sdlc review <slug>               # spec-driven feature review
```

`sdlc review` runs deterministic gates (`sdlc check --strict --with-tests` scoped to the diff or feature), spawns an isolated fresh-context reviewer with the diff and detected language best-practice guide(s), computes the verdict in Python, and prints the report (or writes `.sdlc/reviews/<slug>/report-<ts>.md` in spec mode / `--write`).

Idle timeout is `SDLC_AGENT_IDLE_TIMEOUT` (300s default; timeout caps verdict at `COMMENT`). Pass `--runner <zrb|claude|codex|agy>` to pick deliberately, or `--deterministic-only` for gates alone.

## Interactive Fallback (when reviewing in chat without `sdlc review`)

1. **Independence gate (before reading code):** ask whether this session wrote or resumed the implementation (`/sdlc-implement`, `/sdlc-spec` (a delta), `/sdlc-adopt` Mode C, or direct edits). Check the conversation first; ask only when unsettled. If yes or uncertain, record in-session context and **cap the verdict at COMMENT**.
2. **Deterministic pass:** run `sdlc check --diff --strict --with-tests` (or `sdlc check --feature <slug> --strict --with-tests` in spec mode), and `sdlc map check` if `.sdlc/map/map.json` exists. Read `AGENTS.md` / `CLAUDE.md` and `sdlc show languages/<lang>.md` for every detected language.
3. **Judgement pass (with `file:line` evidence):**
   - **Correctness & Edge Cases** (null/empty, error propagation, concurrency, regression coverage).
   - **Security (OWASP Top 10)** (authz, injection, secrets, path traversal, unsafe deserialization, SSRF).
   - **Language Best Practices & Idioms** (against `languages/<lang>.md`; flag foreign-language anti-patterns).
   - **Code Shape & Opinions** (line limits, file size, complexity, directory proximity/cohesion, S-I-D & A/HC/LC naming, comments).
   - **Spec / Rules / ADR Compliance** (when `.sdlc/specs/`, `.sdlc/rules.md`, or ADRs exist).
   - For every systemic finding state: *If you merge this*, *How you would find out*, and *Gate candidate* (`.sdlc/config.json` opinion toggle, linter rule, Semgrep rule, `/sdlc-map` maintain-mode checker, or `none`).
4. **Verdict, first rule that matches:**
   - **REQUEST CHANGES:** any failing test, lint, typecheck, or checker; a validator ERROR; a FAIL check; an unlogged rule violation; or any edit the reviewer made to the tree outside its own report.
   - **COMMENT:** warnings, PARTIAL checks, or an in-session review (capped).
   - **APPROVE:** fresh session, clean deterministic pass, all applicable checks PASS.
5. **Output:** print the structured report (or write `.sdlc/reviews/<slug>/report-<TIMESTAMP>.md` when in spec mode — Tier-3).

**"Read-only" is a scope, not a mode.** The reviewer writes nothing to source, tests, specs, config, or `weeds.json`.

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff) matching the verdict. List `sdlc weed add "<symptom>" --evidence <file:line> --gate <check>` (and any `.sdlc/config.json` toggle) for each nominated Gate candidate as next actions rather than running them. Then stop.
