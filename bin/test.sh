#!/usr/bin/env bash
# test.sh — every check CI runs. CI and `zrb skill test` both call this file.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
PYTHON="${PYTHON:-python3}"

step() { printf '\n== %s\n' "$*"; }

step "Formatting"
if command -v black >/dev/null 2>&1; then
  black --check src evals tests
else
  printf 'black is not installed: pipx install black (see AGENTS.md)\n' >&2
  exit 1
fi

step "Compile bundled scripts"
"${PYTHON}" -m compileall -q src evals tests zrb_init.py

step "Validator regression tests"
"${PYTHON}" tests/test_sdlc_validate.py

step "SDLC CLI checks, workflow, and installed-layout tests"
"${PYTHON}" tests/test_sdlc_checks.py
"${PYTHON}" tests/test_sdlc_defaults.py
"${PYTHON}" tests/test_sdlc_opinions.py
"${PYTHON}" tests/test_sdlc_tooling.py
"${PYTHON}" tests/test_sdlc_scan_scope.py
"${PYTHON}" tests/test_sdlc_spec_status.py
"${PYTHON}" tests/test_sdlc_spec_verbs.py
"${PYTHON}" tests/test_sdlc_tag.py
"${PYTHON}" tests/test_sdlc_init_baseline.py
"${PYTHON}" tests/test_sdlc_adopt_import.py
"${PYTHON}" tests/test_sdlc_adopt_approve.py
"${PYTHON}" tests/test_sdlc_cli_aliases.py
"${PYTHON}" tests/test_sdlc_status.py
"${PYTHON}" tests/test_sdlc_fix_hints.py
"${PYTHON}" tests/test_sdlc_workflow.py
"${PYTHON}" tests/test_sdlc_promote.py
"${PYTHON}" tests/test_sdlc_unborn_head.py
"${PYTHON}" tests/test_sdlc_review_isolation.py
"${PYTHON}" tests/test_agent_runner.py
"${PYTHON}" tests/test_sdlc_cli.py
"${PYTHON}" tests/test_sdlc_garden.py
"${PYTHON}" tests/test_sdlc_map.py
"${PYTHON}" tests/test_sdlc_glossary.py
"${PYTHON}" tests/test_sdlc_assets.py
"${PYTHON}" tests/test_sdlc_ast.py
"${PYTHON}" tests/test_sdlc_ast_loader.py
"${PYTHON}" tests/test_sdlc_external_gates.py

step "Eval runner tests"
"${PYTHON}" tests/test_eval_runner.py
"${PYTHON}" tests/test_eval_judge.py

step "Map checker regression tests"
"${PYTHON}" tests/test_map_checkers.py
"${PYTHON}" tests/test_map_checker_runner.py

step "Prompt invariants"
"${PYTHON}" tests/test_skill_prompts.py
"${PYTHON}" tests/test_skill_shape.py

step "Lint eval cases"
"${PYTHON}" evals/run.py

step "Installer tests"
"${PYTHON}" tests/test_sdlc_install.py
tests/test_install.sh

# This repo follows its own method: every requirement in .sdlc/specs/ must
# trace to code and tests.
step "Traceability gate over this repository"
PYTHONPATH=src "${PYTHON}" -m sdlc validate --strict

step "Full gate over this repository (traceability + shape + AST order + layout)"
PYTHONPATH=src "${PYTHON}" -m sdlc check --strict

step "All checks passed"
