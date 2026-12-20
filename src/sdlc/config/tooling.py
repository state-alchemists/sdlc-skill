"""What each recommended external tool is called, and how a machine installs it."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: TOOL:REQ-001, TOOL:NFR-001, AST:REQ-004, EXTGATE:REQ-005

from __future__ import annotations

import fnmatch
import os
import shlex
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sdlc.scan_scope import remove_nested_checkouts

SKIP_DIRECTORIES = frozenset(
    {
        ".git",
        ".hg",
        ".tox",
        ".venv",
        ".worktrees",
        "build",
        "dist",
        "node_modules",
        "target",
        "venv",
        "vendor",
    }
)

LANGUAGE_TOOLING: Tuple[Dict[str, Any], ...] = (
    {
        "manifests": ("pyproject.toml", "setup.py", "requirements.txt"),
        "language": "python",
        "linter": "ruff (PLR0915, C901, N8xx, TID251) + import-linter",
        "program": "ruff",
        "install": "pipx install ruff",
    },
    {
        "manifests": ("package.json", "tsconfig.json"),
        "language": "javascript/typescript",
        "linter": "eslint (@typescript-eslint/member-ordering, max-lines-per-function) + dependency-cruiser",
        "program": "eslint",
        "install": "npm install --save-dev eslint",
    },
    {
        "manifests": ("go.mod",),
        "language": "go",
        "linter": "golangci-lint (funlen, depguard, revive)",
        "program": "golangci-lint",
        "install": "brew install golangci-lint, or: go install github.com/golangci/golangci-lint/cmd/golangci-lint@latest",
    },
    {
        "manifests": ("Cargo.toml",),
        "language": "rust",
        "linter": "clippy (clippy::too_many_lines, clippy::cognitive_complexity)",
        "program": "cargo",
        "install": "rustup component add clippy",
    },
    {
        "manifests": ("*.csproj", "*.sln"),
        "language": "c#",
        "linter": "dotnet format analyzers (CA1502, CA1505, IDE0011) + StyleCop.Analyzers",
        "program": "dotnet",
        "install": "ships with the .NET SDK — https://dot.net",
    },
    {
        "manifests": ("*.kt",),
        "language": "kotlin",
        "linter": "detekt (ComplexMethod, LongMethod, Naming) + ktlint",
        "program": "detekt",
        "install": "add detekt to the Gradle build (gradle detekt)",
    },
    {
        "manifests": ("pom.xml", "build.gradle", "build.gradle.kts"),
        "language": "java",
        "linter": "checkstyle (DeclarationOrder / Sevntu) + ArchUnit",
        "program": "checkstyle",
        "install": "add the Checkstyle plugin to the build (mvn checkstyle:check, gradle checkstyleMain)",
        "unless": ("*.kt",),
    },
)

PROGRAM_INSTALL_HINTS: Dict[str, str] = {
    "ruff": "pipx install ruff",
    "pytest": "pipx install pytest",
    "mypy": "pipx install mypy",
    "import-linter": "pipx install import-linter",
    "eslint": "npm install --save-dev eslint",
    "tsc": "npm install --save-dev typescript",
    "ts-node": "npm install --save-dev ts-node",
    "jest": "npm install --save-dev jest",
    "vitest": "npm install --save-dev vitest",
    "golangci-lint": "brew install golangci-lint, or: go install github.com/golangci/golangci-lint/cmd/golangci-lint@latest",
    "gofmt": "ships with the Go toolchain",
    "checkstyle": "add the Checkstyle plugin to the build (mvn checkstyle:check, gradle checkstyleMain)",
    "detekt": "add detekt to the Gradle build (gradle detekt)",
    "ktlint": "brew install ktlint, or: add ktlint to the Gradle build",
    "dotnet": "ships with the .NET SDK — https://dot.net",
    "mvn": "ships with Maven",
    "gradle": "ships with Gradle",
    "cargo": "ships with Rust (rustup.rs)",
    "clippy-driver": "rustup component add clippy",
    "semgrep": "pipx install semgrep, or: brew install semgrep",
    "lizard": "pipx install lizard",
}


def detect_project_stack(root: Path) -> Dict[str, List[str]]:
    """Inspect manifests in `root` to report languages and recommended linters."""
    detected = get_tooling_recommendations(root)
    return {
        "languages": [str(item["language"]) for item in detected],
        "recommended_linters": [str(item["linter"]) for item in detected],
    }


def get_test_command_example(root: Path) -> str:
    """Return a typical `commands.test` value for the detected stack."""
    examples = {
        "python": "python3 -m unittest discover",
        "javascript/typescript": "npm test",
        "go": "go test ./...",
        "rust": "cargo test",
        "c#": "dotnet test",
        "kotlin": "gradle test",
        "java": "mvn test",
    }
    for entry in get_tooling_recommendations(root):
        if entry["language"] in examples:
            return examples[entry["language"]]
    return "the command your CI runs"


def get_tooling_recommendations(root: Path) -> List[Dict[str, str]]:
    """Return one `{language, linter, program, install}` record per detected stack."""
    return [
        {
            "language": str(entry["language"]),
            "linter": str(entry["linter"]),
            "program": str(entry["program"]),
            "install": str(entry["install"]),
        }
        for entry in LANGUAGE_TOOLING
        if _is_detected(root, entry)
    ]


def find_missing_program(command: str, root: Optional[Path] = None) -> Optional[str]:
    """Return the command's program when it cannot run from `root`, else None."""
    program = _get_program_name(command)
    if program is None:
        return None
    if _is_path_command(program):
        return None if _is_file_under_root(program, root) else program
    if shutil.which(program) is not None:
        return None
    return program


def describe_missing_program(
    command: str, root: Optional[Path] = None
) -> Optional[str]:
    """Return the finding sentence for a command that cannot run, or None when it can."""
    program = find_missing_program(command, root)
    if program is None:
        return None
    if _is_path_command(program):
        base = Path(root) if root is not None else Path.cwd()
        return (
            "Command '%s' runs '%s', which is not a file under %s. "
            "Write the path relative to the project root." % (command, program, base)
        )
    return "Command '%s' needs '%s', which is not on PATH. Install it with: %s" % (
        command,
        program,
        get_install_hint(program),
    )


def describe_lint_advice(recommendation: Dict[str, str]) -> str:
    """Return the sentence naming the linter a detected stack expects."""
    return "No lint command configured for %s; recommended: %s — install with: %s" % (
        recommendation["language"],
        recommendation["linter"],
        recommendation["install"],
    )


def describe_ast_backend_advice(languages: List[str]) -> str:
    """Return the sentence recommending optional `zrb-sdlc-skill[ast]` for non-Python files."""
    return (
        "Non-Python files (%s) parsed with regex heuristics; install optional AST "
        "support with: pip install 'zrb-sdlc-skill[ast]' (or pipx inject zrb-sdlc-skill "
        "tree-sitter tree-sitter-language-pack)" % ", ".join(sorted(set(languages)))
    )


def get_install_hint(program: str) -> str:
    """Return the install line for `program`, naming it plainly when unknown."""
    hint = PROGRAM_INSTALL_HINTS.get(program)
    if hint is not None:
        return hint
    return "install %s and put it on PATH (look for the package named %s)" % (
        program,
        program,
    )


def _get_program_name(command: str) -> Optional[str]:
    try:
        tokens = shlex.split(command)
    except ValueError:
        return None
    if not tokens:
        return None
    return tokens[0]


def _is_detected(root: Path, entry: Dict[str, Any]) -> bool:
    if not _has_any_match(root, entry["manifests"]):
        return False
    unless = entry.get("unless", ())
    return not unless or not _has_any_match(root, unless)


def _has_any_match(root: Path, patterns: Tuple[str, ...]) -> bool:
    return any(_has_matching_pattern(root, pattern) for pattern in patterns)


def _has_matching_pattern(root: Path, pattern: str) -> bool:
    if not any(mark in pattern for mark in "*?["):
        return (root / pattern).is_file()
    return _find_named_file(root, pattern.rsplit("/", 1)[-1]) is not None


def _find_named_file(root: Path, name_pattern: str) -> Optional[str]:
    for current, dirnames, filenames in os.walk(root):
        dirnames[:] = remove_nested_checkouts(
            current, [name for name in dirnames if name not in SKIP_DIRECTORIES]
        )
        for filename in filenames:
            if fnmatch.fnmatchcase(filename, name_pattern):
                return os.path.join(current, filename)
    return None


def _is_path_command(program: str) -> bool:
    """Whether the program names a path rather than something looked up on PATH."""
    return os.sep in program or (os.altsep is not None and os.altsep in program)


def _is_file_under_root(program: str, root: Optional[Path]) -> bool:
    """Whether a path-style program names a file, resolved against `root` when there is one."""
    base = Path(root) if root is not None else Path.cwd()
    return (base / program).is_file()
