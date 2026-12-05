#!/usr/bin/env bash
# SPEC: .sdlc/specs/installer/spec.md
# IMPLEMENTS: INST:REQ-001, INST:REQ-002
# tool_registry.sh — where each AI coding tool keeps its skills.
#
# Sourced by bin/install.sh. Uses a case function rather than associative
# arrays so it still runs on bash 3.2 (the macOS default shell).

tool_dir() {
    case "$1" in
        zrb)            echo "${HOME}/.zrb/skills" ;;
        claude)         echo "${HOME}/.claude/skills" ;;
        agents)         echo "${HOME}/.agents/skills" ;;
        codex)          echo "${HOME}/.codex/skills" ;;
        opencode)       echo "${HOME}/.config/opencode/skills" ;;
        windsurf)       echo "${HOME}/.windsurf/skills" ;;
        github-copilot) echo "${HOME}/.copilot/skills" ;;
        gemini)         echo "${HOME}/.gemini/skills" ;;
        amazon-q)       echo "${HOME}/.amazonq/skills" ;;
        cline)          echo "${HOME}/.cline/skills" ;;
        codebuddy)      echo "${HOME}/.codebuddy/skills" ;;
        continue)       echo "${HOME}/.continue/skills" ;;
        crush)          echo "${HOME}/.crush/skills" ;;
        factory)        echo "${HOME}/.factory/skills" ;;
        iflow)          echo "${HOME}/.iflow/skills" ;;
        junie)          echo "${HOME}/.junie/skills" ;;
        kilocode)       echo "${HOME}/.kilocode/skills" ;;
        kiro)           echo "${HOME}/.kiro/skills" ;;
        lingma)         echo "${HOME}/.lingma/skills" ;;
        pi)             echo "${HOME}/.pi/skills" ;;
        qoder)          echo "${HOME}/.qoder/skills" ;;
        qwen)           echo "${HOME}/.qwen/skills" ;;
        roocode)        echo "${HOME}/.roo/skills" ;;
        antigravity)    echo "${HOME}/.agent/skills" ;;
        bob)            echo "${HOME}/.bob/skills" ;;
        costrict)       echo "${HOME}/.cospec/skills" ;;
        forgecode)      echo "${HOME}/.forge/skills" ;;
        kimi)           echo "${HOME}/.kimi/skills" ;;
        trae)           echo "${HOME}/.trae/skills" ;;
        vibe)           echo "${HOME}/.vibe/skills" ;;
        auggie)         echo "${HOME}/.augment/skills" ;;
        *)              return 1 ;;
    esac
}

known_tool() { tool_dir "$1" > /dev/null 2>&1; }

# Ordered list for usage display and --tools all.
#
# zrb, claude, agents, codex, opencode, github-copilot and gemini were checked
# against each tool's own docs; the rest follow the <dotdir>/skills/ convention
# inherited from OpenSpec's supported-tools table.
TOOL_IDS=(
    zrb claude agents codex opencode windsurf github-copilot
    gemini amazon-q cline codebuddy continue crush factory iflow
    junie kilocode kiro lingma pi qoder qwen roocode
    antigravity bob costrict forgecode kimi trae vibe auggie
)

# Skills this repo used to ship; removed on upgrade because they still answer
# their old slash command against paths that no longer exist.
RETIRED_SKILLS=(sdlc-requirements sdlc-architect sdlc-document sdlc-migrate)

# Directories earlier versions wrote to. An upgrade leaves a full copy at the old
# path, where a tool reading both ends up with two copies of each skill.
SUPERSEDED_DIRS=(
    "${HOME}/.opencode/skills"   # now ~/.config/opencode/skills
    "${HOME}/.github/skills"     # now ~/.copilot/skills
    "${HOME}/.cursor/skills"     # Cursor reads skills per project, not from $HOME
)
