#!/usr/bin/env python3
"""Regression tests for zero-artifact config/review/map, multi-language opinions, and tight ratchets."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# COVERS: CLI:REQ-001, CLI:REQ-002, CLI:REQ-003, CLI:REQ-004, CLI:REQ-006, CLI:REQ-009

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.agents.any_runner import AgentRequest, AgentResult, AnyAgentRunner
from sdlc.checks.external.runner import run_external_gates
from sdlc.checks.finding import CheckReport, EXIT_CLEAN, EXIT_ERRORS, EXIT_WARNINGS
from sdlc.checks.ratchet import write_ratchet_baseline
from sdlc.checks.runner import run_checks
from sdlc.cli.app import main
from sdlc.config.loader import load_engine_config
from sdlc.workflow.review import (
    VERDICT_APPROVE,
    VERDICT_REQUEST_CHANGES,
    run_review_workflow,
)


class _StaticRunner(AnyAgentRunner):
    def __init__(self, output: str) -> None:
        self._output = output
        self.prompts = []

    def get_name(self) -> str:
        return "mock"

    def run(self, request: AgentRequest) -> AgentResult:
        self.prompts.append(request.prompt)
        return AgentResult(0, self._output, "mock", "fresh-isolated-mock")


def case_config_init_and_migrate_work_without_sdlc_specs():
    """`sdlc config init` detects stack/commands; `sdlc config migrate` upgrades legacy config."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "pyproject.toml").write_text(
            "[tool.pytest.ini_options]\n[tool.ruff]\n", encoding="utf-8"
        )
        code, out = _run_cli(["config", "init", "--root", str(root), "--json"])
        assert code == 0, out
        payload = json.loads(out)
        assert payload["ok"] is True
        cfg = payload["config"]
        assert "python" in cfg["languages"]
        assert "pytest" in cfg["commands"]["test"]
        assert "ruff" in cfg["commands"]["lint"]
        assert cfg["opinions"]["complexity"]["enabled"] is True
        assert (root / ".sdlc" / "config.json").is_file()
        assert not (root / ".sdlc" / "templates").exists()

        legacy_path = root / ".sdlc" / "config.json"
        legacy_path.write_text(
            json.dumps({"shape": {"max_file_lines": 222}, "naming": {"enabled": True}}),
            encoding="utf-8",
        )
        m_code, m_out = _run_cli(["config", "migrate", "--root", str(root), "--json"])
        assert m_code == 0, m_out
        migrated = json.loads(legacy_path.read_text(encoding="utf-8"))
        assert "shape" not in migrated and "naming" not in migrated
        assert migrated["opinions"]["lines"]["max_file_lines"] == 222
        assert migrated["opinions"]["naming"]["enabled"] is True


def case_zero_artifact_review_runs_on_git_diff_without_specs():
    """`sdlc review` reviews git diffs on a repo with zero `.sdlc/` specs and leaves tree clean."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "pyproject.toml").write_text(
            "[project]\nname='demo'\n", encoding="utf-8"
        )
        (root / "app.py").write_text(
            "def get_value():\n    return 1\n", encoding="utf-8"
        )
        _git_init_commit(root)
        (root / "app.py").write_text(
            "def get_value():\n    return 2\n", encoding="utf-8"
        )
        pass_json = json.dumps(
            {
                "checks": [
                    {"name": "Correctness", "status": "PASS", "notes": "app.py:1"},
                    {"name": "Security", "status": "PASS", "notes": "clean"},
                ],
                "findings": [],
            }
        )
        runner = _StaticRunner(pass_json)
        result = run_review_workflow(root, runner=runner, with_tests=False)
        assert result.mode == "diff", result
        assert result.verdict == VERDICT_APPROVE, result.to_dict()
        assert result.report_path == "", result.report_path
        assert "Python Best Practices" in runner.prompts[0]
        assert not (root / ".sdlc").exists()


def case_map_init_passes_map_check_out_of_the_box_and_leaves_readme_alone():
    """`sdlc map init` followed by `sdlc map check` passes even with a long root README.md."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "README.md").write_text(
            "line\n" * 300 + "`fake/path.py:42`\n", encoding="utf-8"
        )
        (root / "main.py").write_text(
            "def run_app():\n    return 0\n", encoding="utf-8"
        )
        assert _run_cli(["map", "init", "--root", str(root)])[0] == 0
        check_code, check_out = _run_cli(["map", "check", "--root", str(root)])
        assert check_code == 0, check_out
        survey_code, survey_out = _run_cli(
            ["map", "survey", "--root", str(root), "--json"]
        )
        assert survey_code == 0, survey_out
        survey = json.loads(survey_out)
        assert "main.py" in survey["entry_points"], survey


def case_complexity_opinion_flags_cyclomatic_cognitive_nesting_params_and_bool():
    """Built-in complexity analyzer enforces thresholds across Python and brace languages."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_config(
            root,
            {
                "opinions": {
                    "complexity": {
                        "enabled": True,
                        "max_cyclomatic": 3,
                        "max_cognitive": 4,
                        "max_nesting_depth": 2,
                        "max_parameters": 3,
                        "forbid_bool_parameters": True,
                    }
                }
            },
        )
        (root / "logic.py").write_text(
            "def compute_score(a, b, c, d, flag: bool):\n"
            "    if a:\n"
            "        if b:\n"
            "            if c:\n"
            "                return d if flag else 0\n"
            "    return 1\n",
            encoding="utf-8",
        )
        report = run_checks(root, with_map_checkers=False, with_external_gates=False)
        checks = {f.check for f in report.findings}
        for expected in (
            "complexity-cyclomatic",
            "complexity-cognitive",
            "complexity-nesting",
            "complexity-params",
            "complexity-bool-param",
        ):
            assert expected in checks, (expected, checks)


def case_organization_proximity_flags_clusters_affinity_stutter_and_config_layers():
    """Directory proximity flags flat clusters, import affinity, path stutter, and config layers."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_config(
            root,
            {
                "opinions": {
                    "organization": {
                        "enabled": True,
                        "detect_flat_prefix_clusters": True,
                        "min_cluster_size": 3,
                        "check_import_proximity": True,
                        "forbid_path_stutter": True,
                        "layers": [
                            {
                                "name": "core",
                                "paths": ["app/core/**"],
                                "depends_on": [],
                            },
                            {
                                "name": "web",
                                "paths": ["app/web/**"],
                                "depends_on": ["core"],
                            },
                        ],
                    }
                }
            },
        )
        for name in ("auth_login.py", "auth_token.py", "auth_session.py", "health.py"):
            _write(root / "app" / "flat" / name, "VALUE = 1\n")
        _write(root / "app" / "billing" / "invoice.py", "TOTAL = 1\n")
        _write(root / "app" / "billing" / "tax.py", "RATE = 2\n")
        _write(
            root / "app" / "misc_dir" / "receipt.py",
            "from app.billing import invoice, tax\n"
            "import app.billing.invoice\nimport app.billing.tax\n",
        )
        _write(root / "app" / "billing" / "manager" / "manager.py", "X = 1\n")
        _write(root / "app" / "web" / "routes.py", "ROUTE = '/'\n")
        _write(root / "app" / "core" / "model.py", "import app.web.routes\n")

        report = run_checks(root, with_map_checkers=False, with_external_gates=False)
        checks = {f.check for f in report.findings}
        for expected in (
            "flat-prefix-cluster",
            "import-proximity",
            "path-stutter",
            "layer-dependency",
        ):
            assert expected in checks, (expected, checks)


def case_lines_and_file_size_opinions_toggle_source_test_width_bytes_and_citations():
    """Line limits, test-file limits, column width, byte caps, and doc citations are toggle-able."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_config(
            root,
            {
                "opinions": {
                    "lines": {
                        "enabled": True,
                        "max_file_lines": 5,
                        "max_test_file_lines": 12,
                        "max_line_length": 40,
                        "forbid_line_citations_in_docs": True,
                    },
                    "file_size": {
                        "enabled": True,
                        "max_file_bytes": 100,
                        "max_test_file_bytes": 500,
                    },
                }
            },
        )
        _write(
            root / "app.py", "long_variable = '" + ("x" * 50) + "'\n" + "a = 1\n" * 6
        )
        _write(root / "tests" / "test_app.py", "a = 1\n" * 10)
        _write(root / "README.md", "See `app.py:4` for details.\n")
        report = run_checks(root, with_map_checkers=False, with_external_gates=False)
        checks = {f.check for f in report.findings}
        assert "file-length" in checks, checks
        assert "test-file-length" not in checks, checks
        assert "line-length" in checks, checks
        assert "file-size-bytes" in checks, checks
        assert "doc-line-citation" in checks, checks


def case_multilang_naming_idioms_variables_casing_and_verb_synonyms():
    """Language idioms are exempted while variable S-I-D, casing, and verb synonyms are checked."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_config(
            root,
            {
                "opinions": {
                    "naming": {
                        "enabled": True,
                        "check_variables_and_params": True,
                        "enforce_language_casing": True,
                        "one_verb_per_meaning": True,
                        "language_idiom_exemptions": True,
                    }
                }
            },
        )
        _write(
            root / "service.py",
            "class User:\n"
            "    @property\n"
            "    def name(self):\n"
            "        return 'a'\n\n"
            "def fetchUser(usr):\n"
            "    data = usr\n"
            "    return data\n",
        )
        _write(
            root / "model.go",
            'package demo\nfunc (u User) String() string { return "u" }\n',
        )
        report = run_checks(root, with_map_checkers=False, with_external_gates=False)
        by_check = {f.check: f.message for f in report.findings}
        assert "naming-action-prefix" not in by_check, by_check
        assert "naming-casing" in by_check, by_check
        assert "naming-verb-synonym" in by_check, by_check
        assert "naming-variable" in by_check, by_check
        assert "naming-contraction" in by_check, by_check


def case_tight_ratchet_warns_on_unused_headroom_and_standalone_checkers_run():
    """Tight ratchet flags unused headroom; standalone `gates.checkers` run with `--self-test`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(
            root / ".sdlc" / "checkers" / "check_demo.py",
            "import sys\nsys.exit(0)\n",
        )
        _write_config(
            root,
            {
                "opinions": {"lines": {"enabled": True, "max_file_lines": 5}},
                "ratchet": {"tight": True},
                "gates": {"checkers": [".sdlc/checkers/check_demo.py"]},
            },
        )
        _write(
            root / "big.py",
            'DOC = """\n# workaround inside string\n"""\n' + "x = 1\n" * 6,
        )
        baseline_report = run_checks(
            root, apply_ratchet_baseline=False, with_map_checkers=False
        )
        assert not [f for f in baseline_report.findings if f.check == "comment-excuse"]
        write_ratchet_baseline(root, baseline_report)
        _write(root / "big.py", "x = 1\n")
        tight_report = run_checks(root, with_map_checkers=False)
        checks = {f.check for f in tight_report.findings}
        assert "ratchet-loose" in checks, checks
        assert tight_report.get_exit_code(strict=True) == EXIT_WARNINGS
        gate_names = {g.name for g in tight_report.command_gates}
        assert "checker:.sdlc/checkers/check_demo.py" in gate_names
        assert "checker:.sdlc/checkers/check_demo.py --self-test" in gate_names


def case_scoped_checks_restrict_external_gates_and_skip_whole_repo_checkers():
    """Diff/path-scoped runs scope Semgrep/Lizard to target files and skip whole-repo checkers."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root / ".sdlc" / "semgrep" / "rules.yml", "rules: []\n")
        _write(
            root / ".sdlc" / "checkers" / "check_fail.py", "import sys\nsys.exit(1)\n"
        )
        _write_config(
            root,
            {
                "gates": {
                    "semgrep": {"enabled": True},
                    "lizard": {"enabled": True},
                    "checkers": [".sdlc/checkers/check_fail.py"],
                }
            },
        )
        _write(root / "src" / "changed.py", "def get_item():\n    return 1\n")
        _write(root / "src" / "unchanged.py", "def get_other():\n    return 2\n")
        engine_config, errors = load_engine_config(root)
        assert not errors, errors
        seen_commands = []

        def fake_runner(cmd, _cwd):
            seen_commands.append(cmd)
            if cmd[0] == "semgrep":
                payload = {
                    "results": [
                        {
                            "path": "src/unchanged.py",
                            "start": {"line": 1},
                            "check_id": "rule.unchanged",
                            "extra": {"message": "old", "severity": "ERROR"},
                        }
                    ]
                }
                return 0, json.dumps(payload), ""
            return (
                1,
                "src/unchanged.py:1: warning: get_other has 20 CCN\n",
                "",
            )

        scoped_report = CheckReport()
        run_external_gates(
            root,
            engine_config,
            None,
            scoped_report,
            command_runner=fake_runner,
            program_finder=lambda name: "/usr/bin/%s" % name,
            scope_files={"src/changed.py"},
        )
        assert len(seen_commands) == 2, seen_commands
        assert seen_commands[0][-1] == "src/changed.py", seen_commands[0]
        assert seen_commands[1][-1] == "src/changed.py", seen_commands[1]
        assert not scoped_report.findings, scoped_report.findings

        path_report = run_checks(
            root,
            only_paths=["src/changed.py"],
            with_map_checkers=False,
            with_external_gates=True,
        )
        assert not [
            f for f in path_report.findings if f.check == "custom-checker"
        ], path_report.findings


def case_review_rejects_unknown_slug_when_specs_exist_without_spawning_reviewer():
    """Misspelled feature slug fails fast with `unknown-feature` instead of reviewing whole repo."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(
            root / ".sdlc" / "specs" / "auth" / "spec.md",
            "# Feature Spec: Auth\n\n**Feature Key:** AUTH\n\n## Requirements\n"
            "- `REQ-001`: The system SHALL authenticate users.\n",
        )
        runner = _StaticRunner('{"checks": [], "findings": []}')
        result = run_review_workflow(
            root, "misspelled-feature", runner=runner, with_tests=False
        )
        assert result.verdict == VERDICT_REQUEST_CHANGES, result
        assert result.exit_code == EXIT_ERRORS, result
        assert result.provenance == "invalid-feature", result
        assert runner.prompts == [], "reviewer should not be invoked for unknown slug"
        assert any(f.check == "unknown-feature" for f in result.checks.findings)
        assert not (root / ".sdlc" / "reviews" / "misspelled-feature").exists()


def case_complexity_honors_scope_nested_functions_toggle():
    """`scope_nested_functions: false` counts nested helper branches in the enclosing function."""
    source = (
        "def run_outer(value):\n"
        "    def _branch(item):\n"
        "        if item > 2:\n"
        "            return 2\n"
        "        if item > 1:\n"
        "            return 1\n"
        "        return 0\n"
        "    return _branch(value)\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root / "nested.py", source)
        for scope_nested, expect_finding in ((True, False), (False, True)):
            _write_config(
                root,
                {
                    "opinions": {
                        "complexity": {
                            "enabled": True,
                            "max_cyclomatic": 2,
                            "scope_nested_functions": scope_nested,
                        }
                    }
                },
            )
            report = run_checks(
                root, with_map_checkers=False, with_external_gates=False
            )
            matches = [
                f
                for f in report.findings
                if f.check == "complexity-cyclomatic" and "run_outer" in f.message
            ]
            assert bool(matches) is expect_finding, (scope_nested, report.findings)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_config(root: Path, data: dict) -> None:
    _write(root / ".sdlc" / "config.json", json.dumps(data, indent=2) + "\n")


def _git_init_commit(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
    subprocess.run(
        ["git", "config", "user.email", "t@e.com"], cwd=str(root), check=True
    )
    subprocess.run(["git", "config", "user.name", "T"], cwd=str(root), check=True)
    subprocess.run(["git", "add", "."], cwd=str(root), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(root), check=True)


def _run_cli(args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(args)
    return code, buf.getvalue()


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
