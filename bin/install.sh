#!/usr/bin/env bash
# SPEC: .sdlc/specs/installer/spec.md
# IMPLEMENTS: INST:REQ-001, INST:REQ-002
# install.sh — install this repository's skills from a checkout.
#
# The installer is `sdlc install`, so one implementation serves a checkout and an
# installed package. This wrapper runs it from `src/` rather than requiring the
# CLI to be installed first: a machine with no `sdlc` yet is exactly the machine
# that needs the skills.
#
# Examples:
#   bin/install.sh                          # every harness whose home exists
#   bin/install.sh --harness claude         # one harness
#   bin/install.sh --harness all            # every known harness
#   bin/install.sh --dir .claude/skills     # a project-scoped directory
#   bin/install.sh --uninstall --harness all
#   bin/install.sh --dry-run --harness claude

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

export PYTHONPATH="${REPO_ROOT}/src${PYTHONPATH:+:${PYTHONPATH}}"

exec python3 -m sdlc install --root "${REPO_ROOT}" "$@"
