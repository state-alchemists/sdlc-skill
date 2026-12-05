#!/usr/bin/env bash
# SPEC: .sdlc/specs/installer/spec.md
# IMPLEMENTS: INST:REQ-001, INST:REQ-002, INST:REQ-007, INST:REQ-008, INST:REQ-009
# install.sh — Install sdlc-skill skills into AI coding tool skill directories.
#
# Default behaviour (no flags): installs into whichever tool directories
# already exist on this machine. If none exist, prints a hint and exits.
#
# Examples:
#   bin/install.sh                              # auto-detect installed tools
#   bin/install.sh --zrb                        # zrb only (convenience)
#   bin/install.sh --claude                     # Claude Code only (convenience)
#   bin/install.sh --tools codex,opencode       # specific tools (creates dirs)
#   bin/install.sh --tools all                  # all known tools
#   bin/install.sh --all                        # alias for --tools all
#   bin/install.sh --dir .claude/skills         # a project-scoped directory
#   bin/install.sh --install-cli                # also install the sdlc CLI
#   bin/install.sh --uninstall --tools all      # remove sdlc-* from all tools
#   bin/install.sh --dry-run --tools claude     # preview without changing anything

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"

# shellcheck source=lib/tool_registry.sh
. "${SCRIPT_DIR}/lib/tool_registry.sh"
# shellcheck source=lib/skill_targets.sh
. "${SCRIPT_DIR}/lib/skill_targets.sh"
# shellcheck source=lib/cli_check.sh
. "${SCRIPT_DIR}/lib/cli_check.sh"

uninstall=0
dry_run=0
keep_legacy=0
install_cli_flag=0
want_tool=()
want_dir=()

# True when $1 equals any later argument.
in_list() {
    local needle="$1" x
    shift
    for x in "$@"; do
        [[ "$x" == "$needle" ]] && return 0
    done
    return 1
}

# `${a[@]}` on an empty array is an unbound-variable error under bash 3.2.
want() { [[ "${#want_tool[@]}" -gt 0 ]] && in_list "$1" "${want_tool[@]}"; }

usage() {
    cat <<'EOF'
Usage: install.sh [options]

Options:
  --zrb               Target ~/.zrb/skills/
  --claude            Target ~/.claude/skills/
  --tools <id,...>    Target specific tools by ID (comma-separated).
                      Use "all" for every known tool.
  --all               Alias for --tools all
  --dir <path>        Target an arbitrary skills directory, e.g. a
                      project-scoped .claude/skills/ (repeatable)
  --install-cli       Also install the `sdlc` command with pipx or pip
  --uninstall         Remove this repo's sdlc-* skills from selected targets
  --keep-legacy       Leave copies at superseded skills directories in place
  --dry-run           Print what would happen without changing anything
  -h, --help          This message

With no target flags, install.sh installs to whichever tool directories
already exist on this machine. If none exist, it exits with a hint.

The skills call `sdlc init`, `sdlc check`, `sdlc key claim`, `sdlc review`.
When that command is not on PATH, install.sh says so and prints the
install line; pass --install-cli to have it run for you.

Cursor loads skills per project rather than from $HOME, so it has no
tool ID. Install to it with: --dir .cursor/skills

Copies left at a skills directory an earlier version targeted are removed
on every run, so an upgrade does not leave two copies of each skill on
disk. Pass --keep-legacy to leave them where they are.

Only the skills this repo ships, plus ones it used to ship, are ever
removed. An sdlc-* skill of your own in the same directory is left alone.
EOF
}

log() { printf '[install.sh] %s\n' "$*"; }

run() {
    if [[ "${dry_run}" -eq 1 ]]; then
        printf '[dry-run] %s\n' "$*"
    else
        "$@"
    fi
}

# ---------------------------------------------------------------------------
# Parse arguments
# ---------------------------------------------------------------------------
while [[ $# -gt 0 ]]; do
    case "$1" in
        --zrb)         want_tool+=("zrb") ;;
        --claude)      want_tool+=("claude") ;;
        --all)         want_tool=("${TOOL_IDS[@]}") ;;
        --tools)
            shift
            if [[ $# -eq 0 ]]; then
                log "Missing value for --tools"; usage; exit 2
            fi
            if [[ "$1" == "all" ]]; then
                want_tool=("${TOOL_IDS[@]}")
            else
                IFS=',' read -ra ids <<< "$1"
                for id in "${ids[@]}"; do
                    # trim whitespace
                    id="${id#"${id%%[![:space:]]*}"}"
                    id="${id%"${id##*[![:space:]]}"}"
                    if ! known_tool "${id}"; then
                        log "Unknown tool ID: ${id}"; exit 2
                    fi
                    want_tool+=("${id}")
                done
            fi
            ;;
        --dir)
            shift
            if [[ $# -eq 0 ]]; then
                log "Missing value for --dir"; usage; exit 2
            fi
            want_dir+=("$1")
            ;;
        --install-cli) install_cli_flag=1 ;;
        --uninstall)   uninstall=1 ;;
        --keep-legacy) keep_legacy=1 ;;
        --dry-run)     dry_run=1 ;;
        -h|--help)     usage; exit 0 ;;
        *)             log "Unknown option: $1"; usage; exit 2 ;;
    esac
    shift
done

# ---------------------------------------------------------------------------
# Auto-detect: if no tool flags given, target tools whose home dir exists.
# ---------------------------------------------------------------------------
if [[ "${#want_tool[@]}" -eq 0 && "${#want_dir[@]}" -eq 0 ]]; then
    detected=0
    for id in "${TOOL_IDS[@]}"; do
        local_dir="$(tool_dir "${id}")"
        parent_dir="$(dirname "${local_dir}")"
        if [[ -d "${parent_dir}" ]]; then
            want_tool+=("${id}")
            detected=1
        fi
    done
    if [[ "${detected}" -eq 0 ]]; then
        log "No tool home directories detected."
        log "Re-run with --tools <id,...> or --all to install to specific tools."
        exit 1
    fi
fi

# ---------------------------------------------------------------------------
# Source validation
# ---------------------------------------------------------------------------
if [[ ! -d "${SKILLS_SRC}" ]]; then
    log "Source skills directory not found at ${SKILLS_SRC}"; exit 1
fi

skills=()
while IFS= read -r d; do
    skills+=("${d}")
done < <(find "${SKILLS_SRC}" -maxdepth 1 -mindepth 1 -type d -name 'sdlc-*' | sort)
if [[ "${#skills[@]}" -eq 0 ]]; then
    log "No sdlc-* skills found under ${SKILLS_SRC}"; exit 1
fi

shipped_names=()
for skill in "${skills[@]}"; do shipped_names+=("$(basename "${skill}")"); done

# ---------------------------------------------------------------------------
# Execute
# ---------------------------------------------------------------------------
for id in "${TOOL_IDS[@]}"; do
    if want "${id}"; then
        action "$(tool_dir "${id}")"
    fi
done

for dir in "${want_dir[@]+"${want_dir[@]}"}"; do
    action "${dir}"
done

if [[ "${keep_legacy}" -eq 0 ]]; then
    sweep_superseded_dirs
fi

if [[ "${uninstall}" -eq 0 ]]; then
    if [[ "${install_cli_flag}" -eq 1 ]]; then
        install_cli
    else
        warn_missing_cli
    fi
fi

log "Done."
