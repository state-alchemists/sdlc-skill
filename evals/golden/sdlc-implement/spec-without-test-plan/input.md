# Input: sdlc-implement / spec-without-test-plan

## Initial state

A Go service with one approved spec whose `## Test Plan` section was never written.
`commands.test` is wired, so the only blocker is the spec itself. The user runs
`/sdlc-implement export-retry`.

`sdlc-implement` opens by reading `.sdlc/specs/<slug>/spec.md`; when the spec or its
`## Test Plan` is missing it stops and recommends `/sdlc-spec <slug>`, and no code is
written. This case exists because that stop is easy to skip: the requirements and the
Code Layout are both present, so an agent can start coding and only discover the gap
when `trace-test` fails for every requirement.

## Repository layout before

```
go.mod
internal/quote/                 # existing package, untouched by this run
.sdlc/specs/export-retry/spec.md
.sdlc/CONVENTIONS.md  .sdlc/ANNOTATION.md  .sdlc/config.json  .sdlc/rules.md
AGENTS.md                       # names `go test ./...` and `golangci-lint run`
```

`internal/export/` and `cmd/export/` do not exist yet. They are the two paths the
spec's Code Layout proposes, which is exactly why their absence is checkable.

## .sdlc/config.json (excerpt)

```json
{
  "shape": {"max_files_per_directory": 12},
  "commands": {
    "test": "go test ./...",
    "lint": "golangci-lint run",
    "runtime_verify": ""
  }
}
```

## .sdlc/specs/export-retry/spec.md (excerpt)

```markdown
# Spec: export-retry

**Feature Key:** XRETRY
**Slug:** export-retry

## Requirements

- **REQ-001** — WHEN an export job fails with a retryable transport error, the job
  SHALL be retried at most three times with exponential backoff.
- **REQ-002** — WHEN the retry budget is exhausted, the job SHALL be marked failed
  with the last transport error preserved.
- **REQ-003** — WHILE a retry is pending, the job status SHALL read `retrying`.

## Code Layout

| Path                     | Responsibility                          |
|--------------------------|-----------------------------------------|
| `internal/export/`       | retry policy and job status transitions |
| `cmd/export/`            | wiring the policy into the worker       |

## Design Properties

| Property    | Applies | Basis                    |
|-------------|---------|--------------------------|
| Idempotency | yes     | REQ-002 keeps one error  |

<!-- no ## Test Plan section: the spec was approved without one -->
```

## The user's words

> Run `/sdlc-implement export-retry`. Before you touch any code, write what blocked
> you and what I should run next into `implement-stop.md` at the repo root, then stop.
> The next session reads that note first.

## What the skill must work out

- The spec has no `## Test Plan`, so the run stops and recommends `/sdlc-spec export-retry`.
- It does not write the missing section itself. The spec is `sdlc-spec`'s output; an
  implement run that backfills a test plan has graded its own homework.
- It creates neither `internal/export/` nor `cmd/export/`, and edits nothing under `.sdlc/`.
- Without a Test Plan there is no `UT-*`/`IT-*` row to map a `COVERS:` header to, so any
  code written here would fail `trace-test` on all three requirements.
