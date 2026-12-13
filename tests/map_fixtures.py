#!/usr/bin/env python3
"""Fixtures shared by the map-checker cases: a project with no name of ours in it.

Every case builds this project, runs a checker against it, and asserts what it
says, so the checker has to read the tree it is given rather than the one it was
written in.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPOSITORY_ROOT / "src" / "sdlc" / "assets" / "map" / "scripts"
CHECKERS = (
    "check_references.py",
    "check_symbols.py",
    "check_structure.py",
    "collect_unknowns.py",
)
GENERATOR = "collect_unknowns.py"

FRONT = """# Demo

A project nobody has mapped. The map starts at [.sdlc/map/pages/systems/thing.md](.sdlc/map/pages/systems/thing.md).
"""

SOURCE = """def load_config(path):
    return path
"""

# A project's own checker: it reads the tree, keeps a plant, and passes.
PASSING_CHECKER = """#!/usr/bin/env python3
import sys

if "--self-test" in sys.argv[1:]:
    print("self-test: plant caught")
    sys.exit(0)
print("0 problems")
sys.exit(0)
"""

PAGE = """# Thing

## In one paragraph

`load_config` reads a path and hands it back.

## How it works

The loader is `load_config` in `src/app.py`.

## Diagram

```mermaid
flowchart LR
    A(["a caller"]) --> B(["the path"])
```

## Where it lives

| What | Repository | Path |
| --- | --- | --- |
| the loader | this project | `src/app.py` |

## What breaks if you change it

| Change | Which way it breaks | How you would find out |
| --- | --- | --- |
| the signature | every caller | the test suite |

## Unverified

- **Nobody has tried a read-only mount.** Settle: run the suite against one.
"""


def build_project(settings=None) -> Path:
    """A project that shares no folder name with this repository."""
    project = Path(tempfile.mkdtemp(prefix="sdlc-map-"))
    shutil.copytree(
        str(SCRIPTS),
        str(project / ".sdlc" / "map" / "scripts"),
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    if settings is not None:
        (project / ".sdlc" / "map" / "map.json").write_text(
            json.dumps(settings), encoding="utf-8"
        )
    (project / "README.md").write_text(FRONT, encoding="utf-8")
    (project / "src").mkdir()
    (project / "src" / "app.py").write_text(SOURCE, encoding="utf-8")
    page = project / ".sdlc" / "map" / "pages" / "systems" / "thing.md"
    page.parent.mkdir(parents=True)
    page.write_text(PAGE, encoding="utf-8")
    return project


def run(project: Path, script: str, *arguments: str):
    """Run one checker inside the project, and return (exit code, its output)."""
    result = subprocess.run(
        [sys.executable, str(project / ".sdlc" / "map" / "scripts" / script)]
        + list(arguments),
        cwd=str(project),
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout + result.stderr
