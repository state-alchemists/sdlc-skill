"""Module entry point for `python3 -m sdlc` and `.pyz` zipapp execution."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-010, CLI:NFR-001

import sys

from sdlc.cli.app import main

if __name__ == "__main__":
    sys.exit(main())
