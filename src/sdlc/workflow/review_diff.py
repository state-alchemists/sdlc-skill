"""Git diff and untracked-file excerpt assembly for diff-mode review prompts."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-009, CLI:NFR-001

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import List, Optional, Sequence

from sdlc.checks.shape.files import (
    get_diff_base,
    is_matching_scope_pattern,
    list_untracked_files,
)

MAX_DIFF_CHARS = 12000


def read_review_diff(
    root: Path,
    diff_ref: Optional[str],
    only_paths: Optional[Sequence[str]],
    max_chars: int = MAX_DIFF_CHARS,
) -> str:
    """Return a bounded unified diff covering `diff_ref` plus untracked files for HEAD."""
    if not (root / ".git").exists():
        return ""
    effective_ref = diff_ref or "HEAD"
    command = ["git", "diff", get_diff_base(root, effective_ref)]
    if only_paths:
        command.append("--")
        command.extend(only_paths)
    try:
        completed = subprocess.run(
            command, cwd=str(root), capture_output=True, text=True
        )
    except OSError:
        return ""
    if completed.returncode != 0:
        return ""
    sections: List[str] = []
    tracked_diff = completed.stdout.strip()
    if tracked_diff:
        sections.append(tracked_diff)
    if effective_ref == "HEAD":
        untracked_diff = _build_untracked_diff_section(root, only_paths, max_chars)
        if untracked_diff:
            sections.append(untracked_diff)
    text = "\n\n".join(sections)
    if len(text) > max_chars:
        return text[:max_chars] + "\n... (diff truncated)"
    return text


def _build_untracked_diff_section(
    root: Path, only_paths: Optional[Sequence[str]], max_chars: int
) -> str:
    untracked = list_untracked_files(root)
    if only_paths:
        untracked = [
            rel
            for rel in untracked
            if any(is_matching_scope_pattern(rel, pat) for pat in only_paths)
        ]
    parts: List[str] = []
    total_chars = 0
    for relative_path in untracked:
        block = _format_untracked_file_diff(
            root / relative_path, relative_path, max_chars
        )
        if not block:
            continue
        parts.append(block)
        total_chars += len(block)
        if total_chars > max_chars:
            break
    return "\n\n".join(parts)


def _format_untracked_file_diff(
    file_path: Path, relative_path: str, max_chars: int
) -> str:
    if not file_path.is_file():
        return ""
    try:
        with file_path.open("rb") as handle:
            raw = handle.read(max_chars + 1024)
    except OSError:
        return ""
    header = [
        "diff --git a/%s b/%s" % (relative_path, relative_path),
        "new file mode 100644",
    ]
    if b"\x00" in raw[:8192]:
        header.append("Binary files /dev/null and b/%s differ" % relative_path)
        return "\n".join(header)
    lines = raw.decode("utf-8", errors="replace").splitlines()
    header.extend(["--- /dev/null", "+++ b/%s" % relative_path])
    if lines:
        header.append("@@ -0,0 +1,%d @@" % len(lines))
        header.extend("+%s" % line for line in lines)
    return "\n".join(header)
