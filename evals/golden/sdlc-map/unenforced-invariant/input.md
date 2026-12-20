# Input: sdlc-map / unenforced-invariant

## Initial state

A mapped project, `.sdlc/map/MAP.md` and `.sdlc/map/map.json`, pages under `.sdlc/map/pages/`.
This is the second `/sdlc-map` maintain run on the same tree.

`.sdlc/map/pages/systems/storage.md` carries an invariants table with one row that has survived
two runs:

```markdown
| The invariant | What enforces it |
| --- | --- |
| No module under `src/` imports `sqlite3` directly; every query goes through `src/db/session.py`. | nothing enforces it |
```

The user asked for the third answer: write the checker.

## Naming convention (this project)

`.sdlc/map/scripts/check_<what>.py`. For this invariant the name is
`.sdlc/map/scripts/check_no_direct_sqlite.py`.

## `.sdlc/map/map.json` (as shipped)

```json
{
  "pages": [".sdlc/map/pages"],
  "unknowns": ".sdlc/map/unknowns",
  "readme": "README.md",
  "checkers": []
}
```

## What the deterministic pass prints

```
$ sdlc map check
== collect_unknowns.py --check
0 problems
== check_references.py
0 problems
== check_symbols.py
0 problems
== check_structure.py
0 problems

4 checker(s), 0 failed

$ sdlc map check --self-test
No map checkers were listed; nothing to run.
```

## The tree the checker must read

```
src/db/session.py        # the only file that may import sqlite3
src/app.py               # imports src.db.session
.sdlc/map/scripts/map_config.py    # the settings reader every checker uses
```
