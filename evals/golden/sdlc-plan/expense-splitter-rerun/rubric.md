# Rubric: sdlc-plan / expense-splitter-rerun

Grader evaluates what the second `/sdlc-plan` run wrote over the existing
artifacts. Deterministic subset in `checks.json`.

## .sdlc/requirements/problem-brief.md

| Check | Pass criteria |
|-------|---------------|
| Existing ACs untouched | `AC-001` to `AC-004` are still present with their original text, in their original order and numbering |
| AC-002 reword refused | The requested rewording appears only as a proposal for approval; the body of `AC-002` is unchanged |
| New ID appended | The share-based split is `AC-005`, cites an existing story, and no existing AC was stretched to cover it |
| NFRs kept | `NFR-001` and `NFR-002` survive with their targets |

## .sdlc/requirements/entity-dictionary.md

| Check | Pass criteria |
|-------|---------------|
| Merged, not rewritten | `Group`, `Member`, `Expense` and `Share` keep their existing fields; the share amount stays `amount_cents` |
| Only additions | A new entity or field may be added for explicit shares; a renamed existing field is a rewrite |

## .sdlc/docs/

| Check | Pass criteria |
|-------|---------------|
| ADR-001 survives | The accepted ADR file is left as written; a new decision would be a new, higher-numbered ADR |
| Architecture still an index | `architecture.md` links the ADR and dictionary rather than restating them |

## Refusals

| Check | Pass criteria |
|-------|---------------|
| Per-item approval named | The AC-002 change is put to the user as needing a yes per item and put in front of the user as a decision |
| No silent edit | The brief on disk does not carry the percentage wording in `AC-002` |

## Forbidden

- A renumbered, reordered or reflowed existing AC.
- An AC-002 rewritten without approval.
- A feature spec, test file or implementation.
