# Input: sdlc-map / arrival-question-first

## Initial state

A Go service whose map was installed last sprint. One page exists, for the
nightly export job:

```
README.md
AGENTS.md
.sdlc/CONVENTIONS.md
.sdlc/map/MAP.md
.sdlc/map/map.json
.sdlc/map/scripts/              # run_checkers.py, the four checkers, map_config.py
.sdlc/map/templates/            # story-page.md, map-page.md
.sdlc/map/pages/report-export.md
srv/api/router.go               # route table, `mountRoutes`
srv/api/main.go
srv/ingest/worker.go            # queue consumer, `handleBatch`
srv/ingest/queue.go             # poll loop, `poll`
cmd/ingestd/main.go             # daemon entry, `runWorkers`
deploy/cron.yaml                # nightly `report-export` job
tools/legacy_export.py          # unreferenced since the Go port
```

The entry points are the `ingestd` daemon (`cmd/ingestd/main.go`), the HTTP
routes in `srv/api/router.go`, and the nightly job in `deploy/cron.yaml`.
`tools/legacy_export.py` is imported nowhere.

`.sdlc/map/pages/report-export.md` is a story page for the cron job. It cites
`deploy/cron.yaml`, and its `## Unverified` section carries one entry with a
`Settle:` command. `map.json` is the installed default: `pages` is
`.sdlc/map/pages`, `unknowns` is `.sdlc/map/unknowns`.

## The request

> "/sdlc-map — write me a page for the ingest worker so I can find my way
> around it. Run the checkers too; I want the report-export page to stay
> current."

The request says nothing about how the page will be read. No audience is
stated: not a new joiner meeting the repo, not someone on call with a symptom,
not someone about to change a file, not someone deciding what to change.

## Expected behaviour

The skill surveys read-only first: it enumerates the three entry points, finds
`tools/legacy_export.py` unreferenced, and notes the map and its one page. Then
it asks the audience question — new joiner, on call, changing a file, or
deciding what to change — before writing any page, and picks no entry point
until the answer comes.

It writes no page in this turn: no new file under `.sdlc/map/pages/`, no story
appended to `report-export.md`. It leaves the installed bundle and the existing
page as it found them. It may run `sdlc map check` against what is installed and
report the counts, including zero. The survey is finished and reported; the
turn ends with the question and the handoff block.
