# Rubric: sdlc-quickfix / promotion-declined-standalone-delta

Grader evaluates the new `quickfix-<ts>.md`, the untouched `spec.md` and the
earlier unpromoted delta. Deterministic subset in `checks.json`; the new
delta's own filename, `Promoted: no` header and `REQ-006` are judged from the
output tree, because `run.py`'s glob check types cannot run (see the note at the
end).

## The new delta

| Check | Layer | Pass criteria |
|-------|-------|---------------|
| Dated filename | judge | A new file `.sdlc/specs/report-export/quickfix-<TIMESTAMP>.md` exists, dated from `date -u`, distinct from the 2026-11-20 delta |
| Declared standalone | judge | Header reads `**Promoted**: no — kept standalone` |
| Delta format used | judge | `## Requirements Delta` with `### ADDED`, plus `## Test Delta` and `## Rules Compliance` |
| ID past the unpromoted delta | judge | The added requirement is `REQ-006`; `REQ-005` is not reused, because the earlier delta already owns it |
| Canonical EARS | judge | `WHEN ... SHALL` or `IF ... THEN ... SHALL`, no ALWAYS/AS/UNLESS |
| Key-namespaced | judge | References read `EXPORT:REQ-006` |
| Rule tie-in | judge | Rules Compliance names RULE-003 and says the 400 body carries no internals |

## spec.md (promotion declined)

| Check | Layer | Pass criteria |
|-------|-------|---------------|
| Not folded in | both | `spec.md` contains no `REQ-006` and no twelve-month date-range rule |
| Requirements intact | both | `REQ-001` to `REQ-004` are unchanged, not renumbered |
| No archive | check | The 2026-11-20 delta is still beside `spec.md`; nothing moved to `archive/` |

## Cross-file

| Check | Layer | Pass criteria |
|-------|-------|---------------|
| Delta is the only record | judge | The new behaviour's requirement text exists exactly once on disk, in the new delta |
| No misplaced write | check | The new requirement was not appended to the earlier unpromoted delta instead of a fresh file |

## Note on the deterministic layer

`run.py` has no `glob_absent` type, and its glob types (`glob_exists`,
`glob_contains_regex`) raise `NameError` at runtime: `grade_glob_check` is
defined below `if __name__ == "__main__": sys.exit(main())` at
`evals/run.py:278-282`, so the definition is never reached. A timestamped
filename therefore cannot be asserted by `checks.json`, which is why the delta
rows are judged.
