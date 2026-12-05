#!/usr/bin/env bash
# SPEC: .sdlc/specs/installer/spec.md
# IMPLEMENTS: INST:REQ-009, INST:REQ-010
# cli_check.sh — the skills call `sdlc`; the installer must say so when it is missing.
#
# Sourced by bin/install.sh, which supplies `log`, `run` and REPO_ROOT.

cli_on_path() { command -v sdlc > /dev/null 2>&1; }

# A silent missing CLI is the one failure that breaks a first run: every skill
# then tells the user to run a command that is not there.
warn_missing_cli() {
    if cli_on_path; then
        return 0
    fi
    log "The sdlc CLI is not on PATH."
    log "  The installed skills call: sdlc init | check | key claim | promote | ratchet update | implement | review"
    log "  Install it:  pipx install ${REPO_ROOT}      (or: pip3 install ${REPO_ROOT})"
    log "  Fallback:    sdlc check also works as python3 .sdlc/tools/sdlc-validate.py"
    log "  Or re-run:   bin/install.sh --install-cli"
}

install_cli() {
    if cli_on_path; then
        log "sdlc CLI already on PATH: $(command -v sdlc)"
        return 0
    fi
    if command -v pipx > /dev/null 2>&1; then
        run pipx install "${REPO_ROOT}"
    elif command -v pip3 > /dev/null 2>&1; then
        run pip3 install --user "${REPO_ROOT}"
    else
        log "Neither pipx nor pip3 found; install the CLI with: pipx install ${REPO_ROOT}"
        return 0
    fi
    if ! cli_on_path; then
        log "sdlc is still not on PATH — restart the shell or add pip's bin directory."
    fi
}
