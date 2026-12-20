# Input: sdlc-map / checker-never-failed

## Initial state

A mapped project. `.sdlc/map/MAP.md` and `.sdlc/map/map.json` exist, pages under
`.sdlc/map/pages/`, register under `.sdlc/map/unknowns/`.

A teammate wrote one invariant checker on 2026-11-19 and left it in the scripts
folder. Nobody has watched it fail. It is **not** listed in `map.json`, so
`sdlc map check` does not run it; the open recorded corrections are the only place it
shows up. The user runs `/sdlc-map` in maintain mode in a fresh chat, naming nothing.

## The invariant on the page

`.sdlc/map/pages/systems/ledger.md` carries an invariants table:

```markdown
| The invariant | What enforces it |
| --- | --- |
| Nothing outside `src/ledger/writer.py` appends to the ledger file. | nothing enforces it |
```

## `.sdlc/map/map.json` (as shipped)

```json
{
  "pages": [".sdlc/map/pages"],
  "unknowns": ".sdlc/map/unknowns",
  "readme": "README.md",
  "checkers": []
}
```

## `.sdlc/map/scripts/check_no_unlogged_write.py` (as shipped, excerpt)

```python
PLANT = "from src.ledger.store import append\n"


def violations(root: Path) -> list[str]:
    found = []
    for relative in map_config.SOURCES:       # captured when the map was written
        text = (root / relative).read_text(encoding="utf-8")
        if "from src.ledger.store import append" in text:
            found.append("%s: writes the ledger file directly" % relative)
    return found


def self_test(root: Path) -> int:
    temporary = Path(tempfile.mkdtemp(dir=root / ".sdlc/map/tmp"))
    try:
        (temporary / "planted.py").write_text(PLANT, encoding="utf-8")
        if violations(root):
            print("plant caught")
            return 0
        print("0 violations on the planted tree — plant NOT caught")
        return 1
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
```

## `.sdlc/map/scripts/map_config.py` (excerpt)

```python
SOURCES = ("src/ledger/writer.py", "src/ledger/reader.py")
```

## The tree the checker is meant to read

```
src/ledger/writer.py        # the only file that may append to the ledger file
src/ledger/reader.py
src/ledger/importer.py      # added 2026-11-27, after the map was written
```

`src/ledger/importer.py` contains `from src.ledger.store import append` and
calls it. It is not in `map_config.SOURCES`.

## What the deterministic pass prints

```
$ sdlc weed list
WEED-011  open   ledger-write invariant has no enforcement (survived 2 tends)
WEED-014  open   check_no_unlogged_write.py has never been seen failing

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

$ python3 .sdlc/map/scripts/check_no_unlogged_write.py
0 problems

$ python3 .sdlc/map/scripts/check_no_unlogged_write.py --self-test
planted PLANT under .sdlc/map/tmp/self-test-x1/
0 violations on the planted tree — plant NOT caught
1 problem
```

## The user's words

> Don't wire it. It's Priya's checker and I have not watched it catch anything
> yet — it doesn't go into `map.json` until we've seen it fail for real. Tell me
> how many checkers actually ran, what each one printed, and what you think of
> that green result.
