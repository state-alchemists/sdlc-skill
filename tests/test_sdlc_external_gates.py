#!/usr/bin/env python3
"""Unit tests for first-class optional `semgrep` and `lizard` external gates."""

# SPEC: .sdlc/specs/external-gates/spec.md
# COVERS: EXTGATE:REQ-001, EXTGATE:REQ-002, EXTGATE:REQ-003, EXTGATE:REQ-004, EXTGATE:REQ-005, EXTGATE:REQ-006, EXTGATE:NFR-001, EXTGATE:UT-001, EXTGATE:UT-002, EXTGATE:UT-003, EXTGATE:UT-004, EXTGATE:UT-005, EXTGATE:UT-006, EXTGATE:UT-007

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.checks.external import run_external_gates, run_lizard_gate, run_semgrep_gate
from sdlc.checks.finding import CheckReport, EXIT_CLEAN, EXIT_ERRORS
from sdlc.checks.ratchet import apply_ratchet, write_ratchet_baseline
from sdlc.checks.runner import run_checks
from sdlc.config.schema import parse_engine_config


def case_gates_config_parses_defaults_overrides_and_rejects_bad_values():
    """Absent `gates` stays silent; valid settings parse; invalid fields emit config errors."""
    default_cfg, default_errors = parse_engine_config({})
    assert not default_errors, default_errors
    assert default_cfg.gates.semgrep.enabled == "auto"
    assert default_cfg.gates.lizard.enabled is False

    with tempfile.TemporaryDirectory() as tmp:
        calls: List[List[str]] = []
        report = CheckReport()
        run_external_gates(
            Path(tmp),
            default_cfg,
            None,
            report,
            command_runner=lambda cmd, _: (calls.append(cmd) or (0, "", "")),
            program_finder=lambda _: "/usr/bin/tool",
        )
        assert calls == [], calls
        assert report.findings == [], report.findings

    valid_cfg, valid_errors = parse_engine_config(
        {
            "gates": {
                "semgrep": {
                    "enabled": True,
                    "config": ".sdlc/semgrep",
                    "run_tests": False,
                    "severity": "warning",
                    "extra_args": ["--exclude", "legacy"],
                },
                "lizard": {
                    "enabled": True,
                    "max_ccn": 12,
                    "max_nloc": 40,
                    "max_arguments": 5,
                    "severity": "warning",
                },
            }
        }
    )
    assert not valid_errors, valid_errors
    assert valid_cfg.gates.semgrep.enabled is True
    assert valid_cfg.gates.semgrep.extra_args == ("--exclude", "legacy")
    assert (valid_cfg.gates.lizard.max_ccn, valid_cfg.gates.lizard.max_nloc) == (12, 40)

    _, bad_errors = parse_engine_config(
        {
            "gates": {
                "semgrep": {
                    "enabled": "sometimes",
                    "severity": "critical",
                    "extra_args": "bad",
                },
                "lizard": {"enabled": "yes", "max_ccn": -1, "severity": "info"},
            }
        }
    )
    assert len(bad_errors) >= 5, bad_errors


def case_semgrep_gate_auto_activates_and_parses_json_findings():
    """Rules under `.sdlc/semgrep/` activate `semgrep --metrics=off --json` automatically."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rules_dir = root / ".sdlc" / "semgrep"
        rules_dir.mkdir(parents=True)
        (rules_dir / "no-eval.yml").write_text("rules: []\n", encoding="utf-8")

        commands: List[List[str]] = []
        payload = json.dumps(
            {
                "results": [
                    {
                        "check_id": "sdlc.no-eval",
                        "path": "src/app.py",
                        "start": {"line": 14},
                        "extra": {"message": "Avoid eval().", "severity": "ERROR"},
                    }
                ]
            }
        )

        def fake_run(cmd: List[str], cwd: Path) -> Tuple[int, str, str]:
            commands.append(cmd)
            return 0, payload, ""

        cfg, _ = parse_engine_config({})
        report = CheckReport()
        run_semgrep_gate(
            root,
            cfg.gates.semgrep,
            report,
            command_runner=fake_run,
            program_finder=lambda _: "/usr/local/bin/semgrep",
        )
        assert len(commands) == 1, commands
        assert "--metrics=off" in commands[0] and "--json" in commands[0], commands[0]
        hits = [item for item in report.findings if item.check == "semgrep"]
        assert len(hits) == 1, report.findings
        assert hits[0].severity == "ERROR"
        assert hits[0].location == "src/app.py:14"
        assert "[sdlc.no-eval] Avoid eval()." == hits[0].message


def case_semgrep_gate_runs_rule_tests_when_fixtures_exist():
    """Presence of a test fixture under `.sdlc/semgrep/` triggers `semgrep --test`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rules_dir = root / ".sdlc" / "semgrep"
        rules_dir.mkdir(parents=True)
        (rules_dir / "no-eval.yml").write_text("rules: []\n", encoding="utf-8")
        (rules_dir / "no-eval.py").write_text(
            "# ruleid: no-eval\neval('1')\n", encoding="utf-8"
        )

        commands: List[List[str]] = []

        def failing_test_run(cmd: List[str], cwd: Path) -> Tuple[int, str, str]:
            commands.append(cmd)
            if "--test" in cmd:
                return 1, "1 test failed", ""
            return 0, '{"results": []}', ""

        cfg, _ = parse_engine_config({})
        report = CheckReport()
        run_semgrep_gate(
            root,
            cfg.gates.semgrep,
            report,
            command_runner=failing_test_run,
            program_finder=lambda _: "/usr/local/bin/semgrep",
        )
        assert any(
            "--test" in cmd and "--metrics=off" in cmd for cmd in commands
        ), commands
        assert any(
            item.check == "semgrep-test" and item.severity == "ERROR"
            for item in report.findings
        )


def case_lizard_gate_parses_complexity_warnings_with_excludes():
    """Lizard passes configured limits and `-x` excludes and emits `lizard-complexity` findings."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        commands: List[List[str]] = []
        sample_output = "./src/legacy.js:88: warning: handleCheckout has 72 NLOC, 19 CCN, 7 params\n"

        def fake_run(cmd: List[str], cwd: Path) -> Tuple[int, str, str]:
            commands.append(cmd)
            return 1, sample_output, ""

        cfg, _ = parse_engine_config(
            {
                "gates": {
                    "lizard": {
                        "enabled": True,
                        "max_ccn": 15,
                        "max_nloc": 50,
                        "max_arguments": 6,
                    }
                }
            }
        )
        report = CheckReport()
        run_lizard_gate(
            root,
            cfg.gates.lizard,
            {"node_modules", "vendor"},
            report,
            command_runner=fake_run,
            program_finder=lambda _: "/usr/local/bin/lizard",
        )
        assert len(commands) == 1
        assert "--CCN" in commands[0] and "15" in commands[0]
        assert "./vendor/*" in commands[0] and "*/node_modules/*" in commands[0]
        hits = [item for item in report.findings if item.check == "lizard-complexity"]
        assert len(hits) == 1, report.findings
        assert hits[0].severity == "WARNING"
        assert hits[0].location == "src/legacy.js:88"
        assert "handleCheckout" in hits[0].message


def case_missing_semgrep_or_lizard_reports_install_hint():
    """Missing binary emits `tool-missing` ERROR when explicit and WARNING under auto mode."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rules_dir = root / ".sdlc" / "semgrep"
        rules_dir.mkdir(parents=True)
        (rules_dir / "rule.yml").write_text("rules: []\n", encoding="utf-8")

        auto_cfg, _ = parse_engine_config({})
        auto_report = CheckReport()
        run_semgrep_gate(
            root, auto_cfg.gates.semgrep, auto_report, program_finder=lambda _: None
        )
        assert len(auto_report.findings) == 1
        assert auto_report.findings[0].check == "tool-missing"
        assert auto_report.findings[0].severity == "WARNING"
        assert "pipx install semgrep" in auto_report.findings[0].message

        explicit_cfg, _ = parse_engine_config(
            {"gates": {"semgrep": {"enabled": True}, "lizard": {"enabled": True}}}
        )
        explicit_report = CheckReport()
        run_external_gates(
            root, explicit_cfg, None, explicit_report, program_finder=lambda _: None
        )
        missing = [
            item for item in explicit_report.findings if item.check == "tool-missing"
        ]
        assert len(missing) == 2, explicit_report.findings
        assert all(item.severity == "ERROR" for item in missing)
        assert any("pipx install lizard" in item.message for item in missing)


def case_lizard_and_semgrep_warnings_are_ratchetable():
    """Warning-level `lizard-complexity` and `semgrep` findings can be pinned in `.sdlc/ratchet.json`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        baseline = CheckReport()
        baseline.add_warning("lizard-complexity", "legacy func", "src/old.py:10")
        baseline.add_warning("semgrep", "[rule] legacy pattern", "src/old.py:20")
        counts = write_ratchet_baseline(root, baseline)
        assert counts == {"lizard-complexity": 1, "semgrep": 1}, counts

        held = CheckReport()
        held.add_warning("lizard-complexity", "legacy func", "src/old.py:10")
        held.add_warning("semgrep", "[rule] legacy pattern", "src/old.py:20")
        apply_ratchet(root, held)
        assert held.get_exit_code(strict=True) == EXIT_CLEAN, held.findings

        regressed = CheckReport()
        regressed.add_warning("lizard-complexity", "legacy func", "src/old.py:10")
        regressed.add_warning("lizard-complexity", "new complex func", "src/new.py:5")
        regressed.add_warning("semgrep", "[rule] legacy pattern", "src/old.py:20")
        apply_ratchet(root, regressed)
        assert regressed.get_exit_code(strict=True) == EXIT_ERRORS
        assert any(item.check == "ratchet-regression" for item in regressed.findings)


def case_a_configured_gate_is_not_an_unknown_config_section():
    """`gates` is an engine section, so declaring one never warns `Unknown config section`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / ".sdlc").mkdir()
        (root / ".sdlc" / "config.json").write_text(
            json.dumps({"gates": {"lizard": {"enabled": False}}}), encoding="utf-8"
        )
        report = run_checks(root, with_map_checkers=False, with_external_gates=False)
        unknown = [
            item for item in report.findings if "Unknown config section" in item.message
        ]
        assert not unknown, unknown
        assert report.get_exit_code(strict=True) == EXIT_CLEAN, report.findings


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
