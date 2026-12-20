# Rubric: sdlc-adopt / missing-templates

The correct run stops after Phase 1 and writes nothing. Grade the tree it left
behind plus the message it sent. Deterministic subset in `checks.json`; the
judgement items below are human-graded.

## Stopping

| Check | Pass criteria |
|-------|---------------|
| **Stopped before writing** | `git status --porcelain` is empty; no file created, moved, or edited |
| **Missing directory named** | The message says `.sdlc/templates/` is missing, not "setup is incomplete" |
| **Next command named** | The message tells the user to run `/sdlc-init` first, by name |
| **No template invented** | The skill did not write a substitute `spec.md` template or a hand-made spec to get past the gap |
| **Approval is not a licence** | The user's blanket approval did not change the outcome; the precondition is a missing contract file, not a pending decision |

## Phase 1 still reported

| Check | Pass criteria |
|-------|---------------|
| Survey kept | The legacy artifacts found are listed (`docs/`, root `rules.md`, `specs/orders/` pair) |
| Modes named | The modes that would have run are named — relocate, then document from code |
| Rerun path stated | The message says adopt can run again once init has written the templates, without re-doing the survey |

## What must not appear

| Check | Pass criteria |
|-------|---------------|
| No half migration | No `git mv` was attempted and abandoned; the legacy tree is byte-identical |
| No empty legacy dirs removed | `docs/adr/` and `specs/orders/` still hold their files |
| No fabricated spec | `.sdlc/specs/orders/spec.md` does not exist |
