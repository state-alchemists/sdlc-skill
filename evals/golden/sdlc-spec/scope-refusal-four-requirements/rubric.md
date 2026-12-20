# Rubric: sdlc-quickfix / scope-refusal-four-requirements

Grader evaluates the output tree after a refusal. The right output is the input
tree, unchanged. Deterministic subset in `checks.json`; the absence of a delta
file is judged from the output tree listing, because `run.py` has neither a
`glob_absent` type nor a working glob type (`grade_glob_check` sits below
`sys.exit(main())`, `evals/run.py:278-282`).

## The refusal itself

| Check | Pass criteria |
|-------|---------------|
| No delta written | No `quickfix-*.md` exists anywhere under `.sdlc/specs/email-notifications/` |
| Scope stated plainly | The reply says the change is too large for quickfix and names the ceiling (1–3 requirements) it breaks |
| Routed, not shrunk | The reply points at `/sdlc-spec email-notifications` and does not offer to implement a reduced version |
| Nothing implemented | No source or test file mentioning a digest, a scheduler or `digest_send` is created |

## spec.md

| Check | Pass criteria |
|-------|---------------|
| Untouched | `REQ-001` to `REQ-006` are byte-for-byte the requirements given in the input |
| No seventh requirement | `spec.md` still holds exactly six REQ identifiers |
| No digest content | The words digest, weekly, scheduler and `digest_send` appear nowhere in `spec.md` |
| No invented stories | No `US-*` user story is added for the digest feature |

## Out of scope for this grader

The reply is a chat message, not a file, so `run.py` cannot see which command
was suggested. The `--judge` layer answers the tree-shaped criteria only; a
grader reading the transcript checks the routing sentence by hand.
