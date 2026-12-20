"""Low-level option validators shared by every config section."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-002

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


def parse_severity(section: Dict[str, Any], prefix: str, errors: List[str]) -> str:
    """Return 'info', 'warning' or 'error', recording an error for anything else."""
    value = section.get("severity", "warning")
    if isinstance(value, str) and value.lower() in ("info", "warning", "error"):
        return value.lower()
    errors.append("%s.severity must be 'info', 'warning' or 'error'." % prefix)
    return "warning"


def parse_allow_map(raw_allow: Any, prefix: str, errors: List[str]) -> Dict[str, str]:
    """Return the exemption glob map, refusing entries without a stated reason."""
    if not isinstance(raw_allow, dict):
        errors.append(
            "%s.allow must be an object mapping glob patterns to reasons." % prefix
        )
        return {}
    cleaned: Dict[str, str] = {}
    for pattern, reason in raw_allow.items():
        if not isinstance(pattern, str) or not pattern.strip():
            errors.append("%s.allow keys must be non-empty strings." % prefix)
            continue
        if not isinstance(reason, str) or not reason.strip():
            errors.append(
                "%s.allow['%s'] must carry a non-empty reason." % (prefix, pattern)
            )
            continue
        cleaned[pattern] = reason.strip()
    return cleaned


def parse_optional_int(
    section: Dict[str, Any],
    prefix: str,
    key: str,
    errors: List[str],
    default: Optional[int] = None,
) -> Optional[int]:
    """Return a positive integer, `default` when absent, or None when explicitly null."""
    if key not in section:
        return default
    value = section[key]
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        errors.append("%s.%s must be a positive integer." % (prefix, key))
        return default
    return value


def parse_optional_ratio(
    section: Dict[str, Any],
    prefix: str,
    key: str,
    errors: List[str],
    default: Optional[float] = None,
) -> Optional[float]:
    """Return a number in (0, 1], `default` when absent, or None when explicitly null."""
    if key not in section:
        return default
    value = section[key]
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not (0 < value <= 1)
    ):
        errors.append("%s.%s must be a number in (0, 1]." % (prefix, key))
        return default
    return float(value)


def is_option_enabled(
    section: Dict[str, Any], prefix: str, key: str, default: bool, errors: List[str]
) -> bool:
    """Return a boolean option, falling back to `default` when absent or invalid."""
    if key not in section:
        return default
    value = section[key]
    if not isinstance(value, bool):
        errors.append("%s.%s must be true or false." % (prefix, key))
        return default
    return value


def parse_word_list(
    section: Dict[str, Any],
    prefix: str,
    key: str,
    default: Tuple[str, ...],
    errors: List[str],
) -> Tuple[str, ...]:
    """Return a list of words, falling back to `default` when absent or invalid."""
    if key not in section or section[key] is None:
        return default
    value = section[key]
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        errors.append("%s.%s must be a list of strings." % (prefix, key))
        return default
    return tuple(item.strip() for item in value if item.strip())


def parse_text(section: Dict[str, Any], key: str, errors: List[str]) -> str:
    """Return a trimmed string option, or an empty string when absent."""
    if key not in section or section[key] is None:
        return ""
    value = section[key]
    if not isinstance(value, str):
        errors.append("commands.%s must be a string." % key)
        return ""
    return value.strip()
