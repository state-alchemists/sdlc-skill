#!/usr/bin/env python3
"""Tests for installing the map bundle under `.sdlc/map/` and running its gates."""

# SPEC: .sdlc/specs/map/spec.md
# COVERS: MAP:REQ-001, MAP:REQ-002, MAP:REQ-003, MAP:REQ-004, MAP:REQ-005, MAP:UT-001, MAP:UT-002, MAP:UT-003, MAP:UT-004, MAP:UT-005

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.cli.app import main
from sdlc.map.installer import get_map_assets_root, run_map_installation

MAP = ".sdlc/map"


def case_map_init_copies_the_bundle_and_never_overwrites():
    """The first run copies, the second skips an edited file, and dry-run writes nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        first = run_map_installation(root)
        assert not first.errors, first.errors
        for relative in (
            "MAP.md",
            "map.json",
            "templates/map-page.md",
            "scripts/run_checkers.py",
            "scripts/map_config.py",
        ):
            assert (root / MAP / relative).is_file(), relative
        assert (root / MAP / "pages").is_dir()

        (root / MAP / "MAP.md").write_text("edited\n", encoding="utf-8")
        second = run_map_installation(root)
        assert second.copied == [], second.copied
        assert (root / MAP / "MAP.md").read_text(encoding="utf-8") == "edited\n"

        other = root / "other"
        other.mkdir()
        dry = run_map_installation(other, dry_run=True)
        assert dry.copied
        assert not (other / ".sdlc").exists()


def case_map_check_runs_both_gates_and_reports_the_worst_exit():
    """The checker's 0 and 2 exits become the command's exit; no map is an error."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root, "%s/map.json" % MAP, "{}")
        _write(
            root,
            "%s/scripts/run_checkers.py" % MAP,
            "import sys\nsys.exit(2 if '--self-test' in sys.argv[1:] else 0)\n",
        )
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["map", "check", "--root", str(root), "--json"])
        assert code == 2
        payload = json.loads(output.getvalue())
        assert payload["exit_code"] == 2
        assert [gate["name"] for gate in payload["gates"]] == [
            "map-checkers",
            "map-checkers-self-test",
        ]

        empty = root / "empty"
        empty.mkdir()
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(io.StringIO()):
            code = main(["map", "check", "--root", str(empty)])
        assert code == 2
        assert "sdlc map init" in errors.getvalue()


def case_check_includes_the_map_gates_when_a_map_is_installed():
    """A whole-project check carries the map gates in its JSON report."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root, "%s/map.json" % MAP, "{}")
        _write(root, "%s/scripts/run_checkers.py" % MAP, "import sys\nsys.exit(0)\n")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["check", "--root", str(root), "--json"])
        assert code == 0
        payload = json.loads(output.getvalue())
        names = [gate["name"] for gate in payload["command_gates"]]
        assert "map-checkers" in names and "map-checkers-self-test" in names, names


def case_installed_scripts_write_the_register_under_sdlc_map():
    """With the real bundle installed, the register lands inside `.sdlc/map/`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        run_map_installation(root)
        _write(
            root,
            "%s/pages/systems/thing.md" % MAP,
            "# Thing\n\n## Unverified\n\n- **Nobody ran it.** Settle: run the suite.\n",
        )
        completed = _run(
            root, str(root / MAP / "scripts" / "collect_unknowns.py")
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        assert (root / MAP / "unknowns" / "README.md").is_file()


def case_map_bundle_is_declared_as_package_data():
    """The map bundle is present and the wheel metadata ships it."""
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "assets/map/scripts/*.py" in pyproject, pyproject
    assert "assets/map/templates/*.md" in pyproject, pyproject
    assert (get_map_assets_root() / "map.json").is_file()
    assert (get_map_assets_root() / "scripts" / "run_checkers.py").is_file()


def _write(root, relative_path, content):
    """Write one file under `root`, creating its parent directories."""
    path = Path(root) / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _run(root, script):
    """Run one installed script with the project as its working directory."""
    import subprocess

    return subprocess.run(
        [sys.executable, script],
        cwd=str(root),
        capture_output=True,
        text=True,
    )


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
