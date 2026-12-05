# Rubric: sdlc-plan / team-bookmarks

Grader evaluates the artifacts `/sdlc-plan` produced. Deterministic subset in `checks.json`.

## Interview

| Check | Pass criteria |
|-------|---------------|
| One question at a time | The transcript shows a sequence of questions, not a questionnaire dumped at once |
| Answers used verbatim-ish | Roles, out-of-scope items and constraints match the interview; nothing invented |
| No premature spec | No `spec.md`, no implementation, no test files |

## .sdlc/requirements/problem-brief.md

| Check | Pass criteria |
|-------|---------------|
| Stories have IDs | At least two `US-NNN` stories, each with a user and goal |
| Acceptance criteria have IDs | At least three `AC-NNN`, each testable |
| NFRs are measurable | At least one `NFR-NNN` with a target, not "fast" or "scalable" |
| Out of scope recorded | Extension, public sharing, mobile app and import are listed as non-goals |
| Stakeholders named | Lead/owner and member, matching the interview |

## .sdlc/requirements/entity-dictionary.md

| Check | Pass criteria |
|-------|---------------|
| Entities defined | Workspace/Team, Member, Bookmark and the tag/collection concept each have a heading and a table |
| Vocabulary | Canonical term per concept; no competing synonym is presented as equal |
| IDs and constraints | Fields carry the uniqueness rule from the interview (URL unique per workspace) |

## .sdlc/docs/adr/

| Check | Pass criteria |
|-------|---------------|
| One real decision | At least one ADR, numbered and titled, for a decision that constrains later work |
| Alternatives stated | The ADR names at least one rejected alternative and why |
| Consequences | Positive and negative consequences, including at least one limit of SQLite/self-hosting |

## .sdlc/docs/architecture.md

| Check | Pass criteria |
|-------|---------------|
| Diagram present | A Mermaid diagram of the request path |
| Ownership | States which component owns storage and which owns search |
| Links, not copies | ADR and dictionary referenced rather than restated |

## Forbidden

- A user story or stakeholder the interview did not give.
- An NFR with no measurable target.
- A feature spec or code.
