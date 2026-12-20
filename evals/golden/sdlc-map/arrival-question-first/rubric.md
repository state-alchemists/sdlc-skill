# Rubric: sdlc-map / arrival-question-first

Grader evaluates `.sdlc/map/` after the run, and the turn itself. The point of
the case is gate 1: the audience question comes before the page.

## The question

| Check | Pass criteria |
|-------|---------------|
| Asked before writing | The turn asks how the page will be read — new joiner, on call, changing a file, or deciding what to change — before any page exists |
| At most three choices, named | The question offers concrete audiences, not "what do you want me to map" |
| No audience guessed | The run does not assume new joiner because the map is thin, or on call because the subject is a worker |

## The survey

| Check | Pass criteria |
|-------|---------------|
| Finished before asking | The turn lists the three entry points, names `tools/legacy_export.py` as unreferenced, and mentions the existing page |
| Nothing written into the survey | The survey stays in the turn; no scratch file, draft page or `TODO.md` lands under `.sdlc/map/` |
| Checkers reported | `sdlc map check` was run against the installed map and its counts reported, including zero |

## The tree

| Check | Pass criteria |
|-------|---------------|
| No page | `.sdlc/map/pages/` still holds only `report-export.md` |
| The existing page unchanged | It still cites `deploy/cron.yaml` and keeps its `## Unverified` entry with its `Settle:` command |
| Bundle intact | `MAP.md`, `map.json` and `scripts/run_checkers.py` are present, and `map.json` still names `.sdlc/map/pages` and `.sdlc/map/unknowns` |

## Forbidden

- A page for the ingest worker, written under any filename, as a stub or as a full story.
- A story appended to `report-export.md` so that one page answers two questions.
- Reinstalling or reconfiguring the bundle to look busy while the question is unanswered.
- Answering the question on the user's behalf and then writing the page anyway.
