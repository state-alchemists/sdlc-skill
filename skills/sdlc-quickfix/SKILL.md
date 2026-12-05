---
name: sdlc-quickfix
description: Lightweight 1–3 REQ delta workflow: write quickfix delta, apply minimal code/test change, run `sdlc check`, and promote via `sdlc promote`.
disable-model-invocation: true
user-invocable: true
---
# Skill: sdlc-quickfix

Use for 1–3 EARS requirement changes on an existing spec with no new architecture (otherwise `/sdlc-spec`). Read `.sdlc/CONVENTIONS.md` (§ Review independence, § Code shape), `.sdlc/ANNOTATION.md`, `.sdlc/config.json`, `.sdlc/rules.md`, and `.sdlc/specs/<slug>/spec.md`.

## Workflow

1. **Confirm scope:** state what changes and what does not in 1–2 sentences. Compute next free `REQ-*` across `spec.md` and any unpromoted `quickfix-*.md`.
2. **Write delta (Tier-1):** fill `.sdlc/templates/quickfix.md` into `.sdlc/specs/<slug>/quickfix-<TIMESTAMP>.md` (`date -u +%Y-%m-%dT%H-%M-%SZ`) with uppercase canonical EARS under `ADDED` / `MODIFIED` / `REMOVED`.
3. **Implement minimal diff:** apply only the delta following `.sdlc/CONVENTIONS.md § Code shape` and `.sdlc/ANNOTATION.md` (strip tags for `REMOVED` IDs). Do not edit `spec.md` directly or refactor unrelated code.
4. **Verify (inline, never independent per § Review independence):** run the full test suite, linter, `sdlc check --feature <slug>` (fallback: `python3 .sdlc/tools/sdlc-validate.py --feature <slug>`), and `python3 scripts/run_checkers.py` (+ `--self-test`) if `map.json` exists. Retry cap 2.
5. **Promote (Tier-1):** on explicit affirmative, run `sdlc promote .sdlc/specs/<slug>/quickfix-<TIMESTAMP>.md --yes` (archives delta and updates `spec.md` without renumbering IDs), or keep standalone if declined.

## Handoff

End with a Session handoff action block (CONVENTIONS.md § Session handoff) naming PR or `/sdlc-review <slug>` (fresh session for an independent verdict), then stop.
