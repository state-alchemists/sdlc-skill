# SDLC AI Plugin

## Overview
Ten chat skills (nine that do the work, one read-only `/sdlc-next` that says which comes next) that guide an AI coding assistant through spec-driven development, plus one stdlib-only `sdlc` package whose gates fail the build when requirements stop tracing to code and tests. This repository follows its own method: see `.sdlc/`.

## Essential Commands
```bash
# Install (into every harness whose home exists)
sdlc install            # or: bin/install.sh from a checkout
# Test — every check CI runs, including traceability and the shape/order gate over this repo
bin/test.sh
# Lint
black --check src evals tests    # enforced by bin/test.sh; 88 columns, configured in pyproject.toml
# Run the CLI from a checkout (the package ships its own assets)
PYTHONPATH=src python3 -m sdlc check --strict
# Traceability only
PYTHONPATH=src python3 -m sdlc validate --strict
```

## Architecture
Markdown skills (`src/sdlc/skills/sdlc-*/SKILL.md`) are loaded by the host AI tool and call the installed `sdlc` package for everything deterministic. Every asset exists once, inside the package at `src/sdlc/assets/`; this repository's `.sdlc/` links to those files rather than copying them (RULE-004). See `.sdlc/docs/architecture.md`.

| Directory | Purpose |
|-----------|---------|
| `src/sdlc/` | The CLI, its gates, and the asset bundle it installs |
| `src/sdlc/skills/`, `bin/`, `evals/run.py` | Skills (inside the package), the checkout wrapper, and the eval runner |
| `tests/`, `evals/golden/` | Tests and golden eval cases |
| `.sdlc/config.json` | Source/test layout, comment styles, scan overrides |
| `.sdlc/requirements/` | Problem brief and entity dictionary (the vocabulary) |
| `.sdlc/specs/` | One spec per feature, with its test plan |
| `.sdlc/reviews/` | Review reports, one directory per feature |
| `.sdlc/keys/` | Feature Key claims |
| `.sdlc/map/` | Code map, pages, and checkers |
| `.sdlc/weeds.json` | The correction register |
| `.sdlc/ANNOTATION.md` | Comment syntax and header placement per language |
| `.sdlc/docs/product.md` | Product vision, alternatives and positioning |
| `.sdlc/docs/tech.md` | Tech decisions |
| `.sdlc/docs/test-strategy.md` | Testing approach |
| `.sdlc/CONVENTIONS.md` | Paths, EARS dialect, ID/traceability scheme |
| `.sdlc/templates/` | Templates the sdlc-* skills generate from |
| `.sdlc/rules.md` | Project invariants |
