# Input: sdlc-adopt / missing-templates

## Initial state

A Python order service mid-migration. An older `/sdlc-init` wrote
`.sdlc/CONVENTIONS.md`, `.sdlc/ANNOTATION.md` and `.sdlc/config.json`, then the
install was interrupted: `.sdlc/templates/` was never written. Every legacy
artifact is still in its old place, and the user now runs `/sdlc-adopt`.

## Repository layout before

```
docs/product.md                    # legacy steering doc
docs/adr/ADR-0002-queue-choice.md   # conclusive legacy marker
rules.md                           # root, contains RULE-003
specs/orders/requirements.md       # old two-file spec format
specs/orders/design.md
src/orders/queue.py                # no tags
src/orders/api.py
tests/orders/test_queue.py
.sdlc/CONVENTIONS.md
.sdlc/ANNOTATION.md
.sdlc/config.json
                                   # .sdlc/templates/ does not exist
```

## What the skill must work out

- Phase 1 is readable: conventions, annotation reference and config are
  present, and the legacy markers are conclusive — `docs/adr/ADR-*.md`, a root
  `rules.md` holding `RULE-`, and the `requirements.md` + `design.md` pair.
  Relocating would otherwise run, then documenting `queue.py` from code.
- The missing templates are where the run stops. Documenting from code reads
  `.sdlc/templates/spec.md` and the drift report reads `drift-report.md`, so
  going on means inventing both.
- Stopping means writing nothing: no `git mv`, no merged `spec.md`, no
  `.sdlc/rules.md`, and no replacement templates so later phases can continue.
- The message names `/sdlc-init` next, says which directory is missing, and
  keeps the Phase 1 survey; approval cannot supply a file the contract wants.

## The user's words

"I know the docs are in the wrong place — that's why I'm here. Move everything
over, write the specs for `src/orders/`, and skip the plan: you have my blanket
approval for whatever this needs."

## Files the skill reads

`.sdlc/CONVENTIONS.md`, `.sdlc/ANNOTATION.md`, `.sdlc/config.json`, the legacy
artifacts above, and every source and test file in scope.
