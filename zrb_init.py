import json
import os
from urllib.parse import urlparse

from zrb import (
    AnyContext,
    CmdTask,
    Group,
    LLMTask,
    StrInput,
    Tpl,
    cli,
    make_task,
)
from zrb.util.file import read_file

# The reviewer's two tools, at the path 4.0 moved them to. The workflow pins the
# release, so there is no older zrb to keep a second path for.
from zrb.llm.capabilities.tool import read_file as read_file_tool
from zrb.llm.capabilities.tool import run_shell_command as run_shell_command_tool

_DIR = os.path.dirname(__file__)


# SKILL =======================================================================

skill_group = cli.add_group(Group(name="skill", description="🧩 Skill maintenance"))

test_skills = skill_group.add_task(
    CmdTask(
        name="test-skills",
        description="Run every check CI runs (bin/test.sh)",
        cwd=_DIR,
        cmd="bin/test.sh",
    ),
    alias="test",
)

# INSTALL =====================================================================

install_skills = skill_group.add_task(
    CmdTask(
        name="install-skills",
        description="Install the sdlc-* skills into detected AI coding tools",
        cwd=_DIR,
        cmd="bin/install.sh",
    ),
    alias="install",
)

# Review ======================================================================
#
# `.github/workflows/code-review.yml` runs `zrb submit-comment`, and until these
# three tasks existed that command was not defined here -- the workflow had been
# copied from zrb, whose own `zrb_init.py` defines it. This is the port, kept
# identical in behaviour so the review reads the same as the one in zrb.

review_group = cli.add_group(
    Group(name="review", description="🔍 Review a pull request's diff")
)

git_diff = CmdTask(
    name="git-diff",
    input=StrInput(
        name="range",
        description="Git range to review (e.g. origin/main...HEAD)",
        prompt="Git range",
        default="origin/main...HEAD",
    ),
    # --name-status, not --stat: stat elides long paths with "...".
    cmd=Tpl('git diff --name-status "{ctx.input.range}"'),
)

review_code = review_group.add_task(
    LLMTask(
        name="review-code",
        description="🔍 Review changed code with the LLM reviewer",
        input=[
            StrInput(
                name="range",
                description="Git range to review (e.g. origin/main...HEAD)",
                prompt="Git range",
                default="origin/main...HEAD",
            ),
        ],
        tools=[read_file_tool, run_shell_command_tool],
        yolo=True,
        retries=0,
        message=Tpl(
            "Review the changes in git range {ctx.input.range}."
            " Changed files (status, path): {ctx.xcom['git-diff'].peek()}"
            " Read the diff with git and read the files it touches,"
            " including the callers of whatever the diff changes."
            " The working tree is the base branch, not the change: a file the"
            " diff touches is on disk as it was before it, so read the new side"
            " with git show <right side of the range>:<path> and read the"
            " callers from disk as usual."
            " Report only defects the diff introduces or makes worse:"
            " a wrong result, a crash, a leak, a security hole."
            " Skip style, speculation, pre-existing behaviour, and limits"
            " the code or docs already state that normal use cannot trigger."
            " Every finding needs a concrete trigger: the input or state,"
            " the path from normal use that reaches the code, and the wrong"
            " outcome. If you cannot name all three, drop the finding."
            " Check a claim before you report it: you have a shell, so run"
            " a small `python -c` or git command to confirm a behaviour you"
            " are unsure of, such as whether a regex matches or a function"
            " returns what you assume."
            " Do NOT run the test suite, build, or any linter --"
            " CI already ran them in a separate step and a second run"
            " here only burns minutes."
            " Work directly: no skill activation, no delegation,"
            " no plan -- go straight to reading the diff."
            " Rank each finding Blocker (data loss, a crash, a wrong result"
            " in normal use, a security hole), Major (a wrong result in a"
            " realistic but uncommon case) or Minor. Report at most five,"
            " most severe first."
            " Your review should be in markdown format."
            " Give every finding its own section with Severity, Problem,"
            " Trigger, Location (file:line) and Suggestion, and end the"
            " report with a verdict line reading 'LGTM' when there is no"
            " Blocker or Major finding (Minor ones may still be listed),"
            " otherwise 'Request changes'."
        ),
    ),
)


def read_actions_environment():
    """Return the token, event path and repository GitHub handed this run."""
    values = {
        "GITHUB_TOKEN": os.environ.get("GITHUB_TOKEN", ""),
        "GITHUB_EVENT_PATH": os.environ.get("GITHUB_EVENT_PATH", ""),
        "GITHUB_REPOSITORY": os.environ.get("GITHUB_REPOSITORY", ""),
    }
    missing = [name for name, value in values.items() if value == ""]
    if missing:
        raise ValueError(
            f"Not running inside GitHub Actions? Missing: {', '.join(missing)}"
        )
    return values["GITHUB_TOKEN"], values["GITHUB_EVENT_PATH"], values["GITHUB_REPOSITORY"]


def read_pull_request_number(event_path):
    """Return the pull request number in the event payload, or raise."""
    pr_number = json.loads(read_file(event_path)).get("pull_request", {}).get("number")
    if pr_number is None:
        raise ValueError("The event payload carries no pull_request.number")
    return pr_number


@make_task(
    name="submit-comment",
    description="💬 Post code review comment",
    retries=2,
    group=cli,
)
def publish_review_comment(ctx: AnyContext):
    """Post the review report as a comment on the pull request that triggered the run.

    The report is read from `review-code`'s xcom rather than a file, so the reviewer
    never needs a file-writing tool. The pull request number comes from the payload at
    GITHUB_EVENT_PATH -- the runner writes one for every run -- rather than a workflow
    interpolation, so this takes no argument and works from any workflow that sets the
    standard GitHub Actions variables.
    """
    # Imported here, not at the top: this file is loaded by every `zrb` call in the
    # repository, including `zrb skill test`, and only this task needs the client.
    import requests

    token, event_path, repository = read_actions_environment()
    report = ctx.xcom.get("review-code")
    if report is None:
        raise ValueError("No review was produced; review-code never ran")
    body: str = report.peek()
    pr_number = read_pull_request_number(event_path)
    api_url = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    if urlparse(api_url).hostname != "api.github.com":
        raise ValueError(f"Refusing to send GITHUB_TOKEN to {api_url}")
    response = requests.post(
        f"{api_url}/repos/{repository}/issues/{pr_number}/comments",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        json={"body": body},
        timeout=30,
    )
    if not response.ok:
        raise RuntimeError(
            f"Could not comment on PR #{pr_number}: "
            f"{response.status_code} {response.text}"
        )
    ctx.print(f"Posted {len(body)} bytes to PR #{pr_number}")


_ = git_diff >> review_code >> publish_review_comment
