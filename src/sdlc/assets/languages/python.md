# Python Best Practices

## Manifest & Layout
- **Manifest:** `pyproject.toml` (preferred), `setup.py`/`setup.cfg`, `requirements*.txt`.
- **Layout:** `src/<pkg>/` or `<pkg>/` grouped by domain/responsibility; tests in `tests/` or `test/` mirroring source packages (`test_*.py`). Avoid flat dumps (`utils.py`, `helpers.py`).

## Idioms
- **Type hints on public APIs** (`list[str]`, `X | None` on 3.10+; `from __future__ import annotations` on 3.8+).
- **Dataclasses (`@dataclass(frozen=True)`)** for structured records before plain `__init__` classes.
- **Context managers (`with`)** for files, locks, and network resources; **`pathlib.Path`** over nested `os.path.join`.
- **Explicit encoding (`encoding="utf-8"`)** on text file reads/writes; **generators** for single-pass streams.
- **Guard clauses & early returns** to keep happy paths flat (nesting <= 3).

## Common Anti-Patterns
- Mutable default arguments (`def f(items=[])` — use `None`).
- Catching bare `except:` or swallowing `Exception` / `KeyboardInterrupt` / `asyncio.CancelledError`.
- Using `assert` for runtime input validation (stripped under `python -O`).
- Accessing another object's `_private` attributes across module/test boundaries.
- Circular imports papered over with unreasoned in-function imports.

## Naming & Complexity Notes
- `snake_case` for functions/variables/modules, `PascalCase` for classes, `UPPER_CASE` for constants.
- S-I-D + A/HC/LC verbs (`get_`, `create_`, `is_`, `has_`, `should_`); `@property` getters and dunders are idiomatic noun exemptions.
- Scope cyclomatic complexity per function (nested handlers/closures scored in their own scope).

## Canonical Verify Sequence
```bash
ruff check . && ruff format --check .
pyright   # or: mypy .
pytest -x --tb=short
```
