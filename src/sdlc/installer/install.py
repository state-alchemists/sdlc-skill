"""Install, upgrade and remove this package's skills in a harness's skills directory.

Every operation works on the `sdlc` / `sdlc-*` namespace of a target rather than on the
names this version ships: a skill merged away between releases has to leave on
upgrade, or it lingers and answers an old slash command against paths that no
longer exist. Names that are neither shipped nor retired belong to the user and
are never touched.
"""

# SPEC: .sdlc/specs/installer/spec.md
# IMPLEMENTS: INST:REQ-003, INST:REQ-004, INST:REQ-005, INST:REQ-006, INST:REQ-007, INST:REQ-009, INST:REQ-010, INSTALL:REQ-007

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Tuple

from sdlc.installer.registry import (
    RETIRED_SKILLS,
    SUPERSEDED_DIRECTORIES,
    detect_harnesses,
    read_harness_directory,
    resolve_home_path,
)
from sdlc.installer.skills import (
    OWNERSHIP_MARKER,
    ROUTER_SKILL_NAME,
    SKILLS_DIRECTORY,
    is_in_skill_namespace,
    mark_router_copy,
    list_shipped_skill_names,
    list_shipped_skills,
)

Log = Callable[[str], None]

PREFIX = "[sdlc install]"

SKILL_CALLS = (
    "sdlc init | check | key claim | promote | ratchet update | implement | review"
)


def log_to(message: str) -> None:
    """Print one installer line in the format the shell script printed."""
    print(f"{PREFIX} {message}")


def is_ours(name: str, shipped_names: Sequence[str]) -> bool:
    """Whether *name* is a skill this package ships or used to ship."""
    return name in shipped_names or name in RETIRED_SKILLS


def is_our_copy(path: Path, shipped_names: Sequence[str]) -> bool:
    """Whether the installed directory *path* is this package's to replace or remove.

    An `sdlc-*` name is ours when we ship or shipped it. The bare `sdlc` name is
    ours only when the copy carries the marker this installer writes into it.
    """
    if path.name == ROUTER_SKILL_NAME:
        return (path / OWNERSHIP_MARKER).is_file()
    return is_ours(path.name, shipped_names)


def list_installed_skills(target: Path) -> List[Path]:
    """Every `sdlc` or `sdlc-*` skill directory currently in *target*, by name."""
    if not target.is_dir():
        return []
    return sorted(
        (
            entry
            for entry in target.iterdir()
            if entry.is_dir() and is_in_skill_namespace(entry.name)
        ),
        key=lambda entry: entry.name,
    )


def install_into(target: Path, skills: Sequence[Path], dry_run: bool, log: Log) -> None:
    """Replace this package's skills in *target*, keeping everything else."""
    log(f"Target: {target}")
    create_directory(target, dry_run, log)
    shipped = tuple(skill.name for skill in skills)
    blocked = set()
    for existing in list_installed_skills(target):
        if existing.name in shipped and is_our_copy(existing, shipped):
            continue
        if existing.name in shipped:
            blocked.add(existing.name)
            log(f"  kept {existing.name} (not ours — left untouched; not installed)")
        elif is_ours(existing.name, shipped):
            remove_tree(existing, dry_run, log)
            log(f"  removed {existing.name} (no longer shipped)")
        else:
            log(f"  kept {existing.name} (not ours — left untouched)")
    for skill in skills:
        if skill.name in blocked:
            continue
        copy_tree(skill, target / skill.name, dry_run, log)
        mark_router_copy(target / skill.name, dry_run)
        log(f"  installed {skill.name}")


def uninstall_from(
    target: Path, shipped_names: Sequence[str], dry_run: bool, log: Log
) -> None:
    """Remove this package's skills from *target*, leaving the user's own."""
    log(f"Target: {target} (uninstall)")
    if not target.is_dir():
        log("  nothing to remove — directory does not exist")
        return
    removed = False
    for existing in list_installed_skills(target):
        if not is_our_copy(existing, shipped_names):
            log(f"  kept {existing.name} (not ours — left untouched)")
            continue
        remove_tree(existing, dry_run, log)
        log(f"  removed {existing.name}")
        removed = True
    if not removed:
        log("  nothing to remove")


def remove_superseded_copies(
    shipped_names: Sequence[str], dry_run: bool, log: Log
) -> None:
    """Remove this package's skills from directories an earlier version wrote to."""
    for directory in SUPERSEDED_DIRECTORIES:
        path = resolve_home_path(directory)
        if not path.is_dir():
            continue
        announced = False
        for existing in list_installed_skills(path):
            if not is_our_copy(existing, shipped_names):
                continue
            if not announced:
                log(f"Superseded: {path} (an earlier version installed here)")
                announced = True
            remove_tree(existing, dry_run, log)
            log(f"  removed {existing.name}")


def warn_missing_cli(root: Optional[Path], log: Log) -> None:
    """Say that the skills call a command this machine does not have."""
    if is_cli_on_path():
        return
    log("The sdlc CLI is not on PATH.")
    log(f"  The installed skills call: {SKILL_CALLS}")
    log(
        f"  Install it:  {' '.join(build_install_command(root))}   (assets ship inside the package)"
    )
    log("  Or re-run:   sdlc install --install-cli")


def install_cli(root: Optional[Path], dry_run: bool, log: Log) -> None:
    """Install the CLI with pipx, falling back to pip, then re-check the PATH."""
    if is_cli_on_path():
        log(f"sdlc CLI already on PATH: {shutil.which('sdlc')}")
        return
    pipx = shutil.which("pipx")
    if pipx:
        run_command(["pipx", "install", "--force", resolve_source(root)], dry_run, log)
    elif shutil.which("pip3"):
        run_command(
            ["pip3", "install", "--user", "--upgrade", resolve_source(root)],
            dry_run,
            log,
        )
    else:
        log(
            "Neither pipx nor pip3 found; install the CLI with: "
            f"{' '.join(build_install_command(root))}"
        )
        return
    if not dry_run and not is_cli_on_path():
        log("sdlc is still not on PATH — restart the shell or add pip's bin directory.")


def run_install(
    harnesses: Sequence[str],
    directories: Sequence[str],
    uninstall: bool = False,
    keep_legacy: bool = False,
    dry_run: bool = False,
    with_cli: bool = False,
    root: Optional[Path] = None,
    log: Log = log_to,
) -> int:
    """Install or remove the shipped skills, and say what the CLI still needs."""
    skills = list_shipped_skills()
    if not skills:
        log(f"No sdlc-* skills found under {SKILLS_DIRECTORY}")
        return 1
    names = list_shipped_skill_names()
    targets = resolve_targets(harnesses, directories, log)
    if not targets:
        return 1
    for target in targets:
        if uninstall:
            uninstall_from(target, names, dry_run, log)
        else:
            install_into(target, skills, dry_run, log)
    if not keep_legacy:
        remove_superseded_copies(names, dry_run, log)
    if not uninstall:
        if with_cli:
            install_cli(root, dry_run, log)
        else:
            warn_missing_cli(root, log)
    log("Done.")
    return 0


def create_directory(target: Path, dry_run: bool, log: Log) -> None:
    """Make *target* and its parents, or print the `mkdir -p` that stands for it."""
    if dry_run:
        print(f"[dry-run] mkdir -p {target}")
        return
    target.mkdir(parents=True, exist_ok=True)


def copy_tree(source: Path, destination: Path, dry_run: bool, log: Log) -> None:
    """Put *source* at *destination*, replacing whatever is there."""
    if destination.exists() or destination.is_symlink():
        remove_tree(destination, dry_run, log)
    if dry_run:
        print(f"[dry-run] cp -R {source} {destination}")
        return
    shutil.copytree(source, destination)


def remove_tree(path: Path, dry_run: bool, log: Log) -> None:
    """Remove a file, a symlink or a directory tree, or print the `rm -rf` for it."""
    if dry_run:
        print(f"[dry-run] rm -rf {path}")
        return
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


def run_command(command: Sequence[str], dry_run: bool, log: Log) -> None:
    """Run *command*, or print it when this is a dry run."""
    if dry_run:
        print(f"[dry-run] {' '.join(command)}")
        return
    subprocess.run(list(command), check=True)


def resolve_targets(
    harnesses: Sequence[str], directories: Sequence[str], log: Log
) -> Tuple[Path, ...]:
    """Every directory to act on, auto-detecting the harnesses when none was named."""
    chosen = list(harnesses)
    if not chosen and not directories:
        chosen = list(detect_harnesses())
        if not chosen:
            log("No tool home directories detected.")
            log(
                "Re-run with --harness <id,...> or --harness all to install to specific harnesses."
            )
            return ()
    targets = []
    for harness_id in chosen:
        directory = read_harness_directory(harness_id)
        if directory is None:
            log(f"Unknown harness: {harness_id}")
            return ()
        targets.append(directory)
    targets.extend(Path(directory).expanduser() for directory in directories)
    return tuple(targets)


def is_cli_on_path() -> bool:
    """Whether an `sdlc` command is runnable."""
    return shutil.which("sdlc") is not None


def resolve_source(root: Optional[Path]) -> str:
    """What to install: the checkout when running from one, the release otherwise."""
    if root is not None:
        return str(root)
    return "zrb-sdlc-skill"


def build_install_command(root: Optional[Path]) -> List[str]:
    """The command that puts this CLI on the PATH, named the way a user can paste it."""
    return ["pipx", "install", resolve_source(root)]
