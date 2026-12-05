#!/usr/bin/env bash
# SPEC: .sdlc/specs/installer/spec.md
# IMPLEMENTS: INST:REQ-003, INST:REQ-004, INST:REQ-005, INST:REQ-006
# skill_targets.sh — install, uninstall and sweep the sdlc-* namespace.
#
# Sourced by bin/install.sh, which owns argument parsing, `log`, `run`, the
# `skills` array and `shipped_names`.
#
# Both operations work on the sdlc-* NAMESPACE inside a target, not on the names
# this repo happens to ship today: a skill merged away between versions must be
# removed on upgrade, or it lingers and answers its old slash command against
# paths that no longer exist.

# Print every sdlc-* skill directory currently installed in a target.
installed_skills_in() {
    local target="$1"
    [[ -d "${target}" ]] || return 0
    find "${target}" -maxdepth 1 -mindepth 1 -type d -name 'sdlc-*' | sort
}

is_shipped() { in_list "$1" "${shipped_names[@]}"; }

# True when this repo ships, or used to ship, a skill by that name. Anything
# else in the sdlc-* namespace belongs to the user and is never removed.
is_ours() { is_shipped "$1" || in_list "$1" "${RETIRED_SKILLS[@]}"; }

install_to() {
    local target="$1"
    log "Target: ${target}"
    run mkdir -p "${target}"

    local dest name
    while IFS= read -r dest; do
        [[ -n "${dest}" ]] || continue
        name="$(basename "${dest}")"
        if is_shipped "${name}"; then
            continue
        elif is_ours "${name}"; then
            run rm -rf "${dest}"
            log "  removed ${name} (no longer shipped)"
        else
            log "  kept ${name} (not ours — left untouched)"
        fi
    done < <(installed_skills_in "${target}")

    for skill in "${skills[@]}"; do
        name="$(basename "${skill}")"
        dest="${target}/${name}"
        if [[ -e "${dest}" ]]; then run rm -rf "${dest}"; fi
        run cp -R "${skill}" "${dest}"
        log "  installed ${name}"
    done
}

uninstall_from() {
    local target="$1"
    log "Target: ${target} (uninstall)"
    if [[ ! -d "${target}" ]]; then
        log "  nothing to remove — directory does not exist"; return
    fi

    local dest name removed=0
    while IFS= read -r dest; do
        [[ -n "${dest}" ]] || continue
        name="$(basename "${dest}")"
        if ! is_ours "${name}"; then
            log "  kept ${name} (not ours — left untouched)"
            continue
        fi
        run rm -rf "${dest}"
        log "  removed ${name}"
        removed=1
    done < <(installed_skills_in "${target}")
    [[ "${removed}" -eq 1 ]] || log "  nothing to remove"
}

action() {
    local target="$1"
    if [[ "${uninstall}" -eq 1 ]]; then uninstall_from "${target}"
    else install_to "${target}"
    fi
}

# Remove this repo's skills from directories an earlier version installed to.
# Anything else in them, including an sdlc-* skill of the user's own, is left
# exactly where it is — a superseded path is still the user's directory.
sweep_superseded_dirs() {
    local dir dest name swept
    for dir in "${SUPERSEDED_DIRS[@]}"; do
        [[ -d "${dir}" ]] || continue
        swept=0
        while IFS= read -r dest; do
            [[ -n "${dest}" ]] || continue
            name="$(basename "${dest}")"
            is_ours "${name}" || continue
            if [[ "${swept}" -eq 0 ]]; then
                log "Superseded: ${dir} (an earlier version installed here)"
                swept=1
            fi
            run rm -rf "${dest}"
            log "  removed ${name}"
        done < <(installed_skills_in "${dir}")
    done
}
