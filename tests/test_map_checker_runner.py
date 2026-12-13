#!/usr/bin/env python3
"""The map runner: one command CI can run for every checker the map lists.

`run_checkers.py` is the line CI wires, so it cannot drift from `map.json`: a
listed checker with no file behind it must stop the run, a failing checker must
carry its exit code, and neither may leave bytecode in the project it judged.

Run it directly:

    python3 tests/test_map_checker_runner.py

Exit 0 means every case passed; a failed assertion names the case.
"""

import sys

from harness import run_cases
from map_fixtures import CHECKERS, GENERATOR, PASSING_CHECKER, build_project, run


# --------------------------------------------------------------------------
# The runner: one command CI can run for every checker the map has
# --------------------------------------------------------------------------
def case_one_command_reaches_the_four_and_every_listed_checker():
    """CI wires one line, and that line cannot drift from `map.json`."""
    project = build_project(
        settings={
            "pages": [".sdlc/map/pages"],
            "unknowns": ".sdlc/map/unknowns",
            "checkers": [".sdlc/map/scripts/check_demo.py"],
        }
    )
    assert run(project, GENERATOR)[0] == 0
    (project / ".sdlc" / "map" / "scripts" / "check_demo.py").write_text(
        PASSING_CHECKER, encoding="utf-8"
    )
    code, output = run(project, "run_checkers.py")
    assert code == 0, output
    for name in (
        "collect_unknowns.py",
        "check_references.py",
        "check_symbols.py",
        "check_structure.py",
        "check_demo.py",
    ):
        assert name in output, "%s never ran:\n%s" % (name, output)
    assert "5 checker(s), 0 failed" in output, output


def case_a_listed_checker_that_is_gone_stops_the_run():
    """A name in the list with no file behind it is drift, not a quiet pass."""
    project = build_project(
        settings={
            "pages": [".sdlc/map/pages"],
            "unknowns": ".sdlc/map/unknowns",
            "checkers": [".sdlc/map/scripts/check_deleted.py"],
        }
    )
    assert run(project, GENERATOR)[0] == 0
    code, output = run(project, "run_checkers.py")
    assert code == 2, output
    assert "MISSING check_deleted.py" in output, output


def case_a_listed_checker_that_fails_fails_the_run():
    """The runner reports the finding and carries its exit code, not its own."""
    project = build_project(
        settings={
            "pages": [".sdlc/map/pages"],
            "unknowns": ".sdlc/map/unknowns",
            "checkers": [".sdlc/map/scripts/check_fails.py"],
        }
    )
    assert run(project, GENERATOR)[0] == 0
    (project / ".sdlc" / "map" / "scripts" / "check_fails.py").write_text(
        '#!/usr/bin/env python3\nimport sys\nprint("VIOLATION src/app.py")\nsys.exit(1)\n',
        encoding="utf-8",
    )
    code, output = run(project, "run_checkers.py")
    assert code == 1, output
    assert "VIOLATION src/app.py" in output, output


def case_self_test_asks_only_the_checkers_a_tend_run_wrote():
    """The four ship without a plant; asking them for one asks nothing."""
    project = build_project(
        settings={
            "pages": [".sdlc/map/pages"],
            "unknowns": ".sdlc/map/unknowns",
            "checkers": [".sdlc/map/scripts/check_demo.py"],
        }
    )
    assert run(project, GENERATOR)[0] == 0
    (project / ".sdlc" / "map" / "scripts" / "check_demo.py").write_text(
        PASSING_CHECKER, encoding="utf-8"
    )
    code, output = run(project, "run_checkers.py", "--self-test")
    assert code == 0, output
    assert "check_demo.py --self-test" in output, output
    assert "check_references.py" not in output, output
    assert "1 checker(s), 0 failed" in output, output


def case_running_the_checkers_leaves_no_bytecode_in_the_project():
    """A gate that writes `__pycache__` beside itself has edited the tree it is
    judging, and the edit arrives in the next person's commit."""
    project = build_project()
    assert run(project, GENERATOR)[0] == 0
    for script in CHECKERS + ("run_checkers.py",):
        run(project, script)
    stray = sorted(
        path.relative_to(project).as_posix() for path in project.rglob("__pycache__")
    )
    assert not stray, "the checkers left bytecode in the project: %s" % ", ".join(stray)


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
