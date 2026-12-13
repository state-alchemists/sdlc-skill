#!/usr/bin/env python3
"""Tests for the glossary gate: the dictionary's avoided words, not ours."""

# SPEC: .sdlc/specs/glossary/spec.md
# COVERS: GLOSS:REQ-001, GLOSS:REQ-002, GLOSS:REQ-003, GLOSS:REQ-004, GLOSS:REQ-005, GLOSS:UT-001, GLOSS:UT-002, GLOSS:UT-003, GLOSS:UT-004, GLOSS:UT-005, GLOSS:UT-006

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from harness import run_cases
from sdlc.artifacts.symbols import parse_file_symbols
from sdlc.checks.finding import CheckReport
from sdlc.checks.glossary import check_glossary_names, parse_vocabulary
from sdlc.checks.runner import run_checks
from sdlc.config.schema import parse_engine_config

VOCABULARY = """## Vocabulary

| Use | Not |
|-----|-----|
| Feature | Capability, Epic |
| Weed | Hack; Todo |
| Acceptance Test | Acceptance Test |
"""


def case_vocabulary_table_is_parsed_into_avoided_words():
    """Only the `Not` column becomes avoided words, one word per entry."""
    avoided = parse_vocabulary(VOCABULARY)
    assert avoided["capability"] == "Feature"
    assert avoided["epic"] == "Feature"
    assert avoided["hack"] == "Weed"
    assert avoided["todo"] == "Weed"
    assert "acceptance test" not in avoided
    assert "feature" not in avoided


def case_glossary_flags_an_avoided_word_and_spares_the_canonical_one():
    """`createEpic` is flagged against `Feature`; `createFeature` is not."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root, ".sdlc/requirements/entity-dictionary.md", VOCABULARY)
        _write(
            root,
            "src/app.py",
            "def createEpic():\n    pass\n\ndef createFeature():\n    pass\n",
        )
        config, errors = parse_engine_config({"naming": {"enabled": True}})
        assert not errors
        report = CheckReport()
        check_glossary_names(
            root,
            config,
            ["src/app.py"],
            {"src/app.py": parse_file_symbols(root / "src/app.py")},
            report,
        )
        findings = [item for item in report.findings if item.check == "naming-glossary"]
        assert len(findings) == 1, findings
        assert "createEpic" in findings[0].message and "Feature" in findings[0].message
        assert findings[0].location == "src/app.py:1"


def case_glossary_flags_classes_parameters_and_locals():
    """The gate reads every name the parser indexes, not just functions."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root, ".sdlc/requirements/entity-dictionary.md", VOCABULARY)
        _write(
            root,
            "src/app.py",
            "class Epic:\n    pass\n\n\ndef load(epic_id):\n    epic = 1\n    return epic\n",
        )
        config, errors = parse_engine_config({"naming": {"enabled": True}})
        assert not errors
        report = CheckReport()
        check_glossary_names(
            root,
            config,
            ["src/app.py"],
            {"src/app.py": parse_file_symbols(root / "src/app.py")},
            report,
        )
        messages = [
            item.message for item in report.findings if item.check == "naming-glossary"
        ]
        assert len(messages) == 3, messages
        assert any("Class 'Epic'" in message for message in messages)
        assert any("Parameter 'epic_id'" in message for message in messages)
        assert any("Variable 'epic'" in message for message in messages)


def case_dictionary_template_shows_the_vocabulary_table():
    """The template carries the section, so a new project can state its terms."""
    template = (
        REPO_ROOT / "src" / "sdlc" / "assets" / "templates" / "entity-dictionary.md"
    ).read_text(encoding="utf-8")
    assert "## Vocabulary" in template
    assert "| Use | Not |" in template


def case_check_runs_the_glossary_gate_when_the_table_exists():
    """A whole-project check reports it; without a dictionary it stays silent."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root, ".sdlc/config.json", json.dumps({"naming": {"enabled": True}}))
        _write(root, ".sdlc/requirements/entity-dictionary.md", VOCABULARY)
        _write(root, "src/app.py", "def createEpic():\n    pass\n")
        report = run_checks(root)
        assert any(item.check == "naming-glossary" for item in report.findings)

        other = root / "other"
        _write(other, ".sdlc/config.json", json.dumps({"naming": {"enabled": True}}))
        _write(other, "src/app.py", "def createEpic():\n    pass\n")
        silent = run_checks(other)
        assert not any(item.check == "naming-glossary" for item in silent.findings)


def case_glossary_findings_are_ratchetable():
    """A brownfield baseline suppresses the finding; a lower one is a regression."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root, ".sdlc/config.json", json.dumps({"naming": {"enabled": True}}))
        _write(root, ".sdlc/requirements/entity-dictionary.md", VOCABULARY)
        _write(root, "src/app.py", "def createEpic():\n    pass\n")
        _write(
            root, ".sdlc/ratchet.json", json.dumps({"counts": {"naming-glossary": 1}})
        )
        suppressed = run_checks(root)
        assert not any(item.check == "naming-glossary" for item in suppressed.findings)

        _write(root, ".sdlc/ratchet.json", json.dumps({"counts": {}}))
        regressed = run_checks(root)
        assert any(item.check == "ratchet-regression" for item in regressed.findings)


def _write(root, relative_path, content):
    """Write one file under `root`, creating its parent directories."""
    path = Path(root) / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    sys.exit(run_cases(globals()))
