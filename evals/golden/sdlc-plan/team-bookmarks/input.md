# Input: sdlc-plan / team-bookmarks

## Initial state

`sdlc init` has run. `.sdlc/docs/product.md`, `tech.md`, `test-strategy.md`,
`AGENTS.md` and `.sdlc/rules.md` exist as thin placeholders. There is no problem
brief, entity dictionary, ADR or architecture document yet.

The user runs `/sdlc-plan` and answers the interview one question at a time.

## The request

> "Plan a small shared-bookmarks app for my team. We keep losing links in chat."

## Interview answers

- **Problem:** a 6–20 person engineering team cannot find links shared last
  month; chat search is unreliable and duplicates keep reappearing.
- **Users and roles:** a *team lead* who owns the workspace and a *member* who
  saves and searches. No public users, no guest role.
- **Success:** a member saves a link in under ten seconds; search finds it by
  title or URL; the same URL is not stored twice in one workspace; every member
  sees the same list.
- **Out of scope:** browser extension, public sharing, mobile app, import from
  other tools.
- **Constraints:** self-hosted, Python 3.11 and SQLite, no external service and
  no LLM in the product.
- **Stakeholders:** the engineering lead is the workspace owner and the person
  who approves the plan; members are the daily users.
- **Compliance:** none beyond the company's standard backup policy.

## Expected behaviour

The skill interviews, then writes a problem brief with stories, acceptance
criteria and measurable NFRs, an entity dictionary whose terms the code will
use, at least one ADR for a real decision (for example the SQLite choice and
its limits), and an architecture document with a diagram. It does not write
feature specs or implementation, and does not invent stakeholders, roles or
compliance requirements the user did not give.
