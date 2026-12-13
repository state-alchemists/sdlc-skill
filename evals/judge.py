"""judge.py — LLM-as-judge grading for the sdlc eval cases.

`run.py --judge` sends one case's `rubric.json` criteria and the output the
skill produced to a chat endpoint, then grades the reply. CI never reaches
this module: with no endpoint configured the runner reports the judge
unavailable instead of guessing.

The endpoint is OpenAI-compatible (`POST <url>` with `messages`), and Ollama's
native `/api/chat` reply shape is accepted too. Configure with:

    SDLC_EVAL_JUDGE_URL     full URL, e.g. http://127.0.0.1:11434/v1/chat/completions
    SDLC_EVAL_JUDGE_MODEL   model name, e.g. qwen2.5-coder:14b
    SDLC_EVAL_JUDGE_KEY     bearer token, when the endpoint wants one
"""

# SPEC: .sdlc/specs/eval-judge/spec.md
# IMPLEMENTS: EVALJUDGE:REQ-001, EVALJUDGE:REQ-004, EVALJUDGE:REQ-005, EVALJUDGE:NFR-001

from __future__ import annotations

import glob
import json
import os
import re
import urllib.error
import urllib.request

JUDGE_URL_VARIABLE = "SDLC_EVAL_JUDGE_URL"
JUDGE_MODEL_VARIABLE = "SDLC_EVAL_JUDGE_MODEL"
JUDGE_KEY_VARIABLE = "SDLC_EVAL_JUDGE_KEY"
SKIPPED_DIRECTORY_NAMES = {".git", "__pycache__", "node_modules", ".venv"}
TEXT_SUFFIXES = {
    ".md",
    ".json",
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".rb",
    ".php",
    ".sh",
    ".yml",
    ".yaml",
    ".toml",
    ".txt",
}
MAX_FILE_BYTES = 40_000
MAX_TOTAL_BYTES = 200_000
REQUEST_TIMEOUT_SECONDS = 180

SYSTEM_PROMPT = (
    "You are grading one run of an AI coding skill against a fixed rubric. "
    "Judge only the output shown to you. Never credit a file you were not "
    "shown, and never infer behaviour from a plan. For every criterion reply "
    "PASS or FAIL, cite the evidence as a path, and quote the words that "
    "decide it. A criterion you cannot point at is a FAIL."
)


class JudgeUnavailable(Exception):
    """The judge endpoint is missing or unreachable, so nothing can be graded."""


def read_judge_config(environ=None):
    """Return the judge settings, or None when the endpoint is unconfigured."""
    source = os.environ if environ is None else environ
    url = (source.get(JUDGE_URL_VARIABLE) or "").strip()
    model = (source.get(JUDGE_MODEL_VARIABLE) or "").strip()
    if not url or not model:
        return None
    return {
        "url": url,
        "model": model,
        "key": (source.get(JUDGE_KEY_VARIABLE) or "").strip(),
    }


def run_judge_on_case(case_directory, actual_directory, config):
    """Grade one case's judged criteria, returning (verdict, results)."""
    case_data = load_rubric(case_directory)
    criteria = case_data.get("criteria", [])
    if not criteria:
        return ("SKIP", [("—", True, "no rubric.json criteria (not judged)")])
    prompt = build_case_prompt(case_directory, actual_directory, criteria)
    reply = call_judge_endpoint(config, prompt)
    verdicts = parse_judge_reply(reply)
    return summarize_verdicts(criteria, verdicts)


def load_rubric(case_directory):
    """Return the parsed `rubric.json` of one case, or an empty mapping."""
    rubric_path = os.path.join(case_directory, "rubric.json")
    if not os.path.exists(rubric_path):
        return {}
    with open(rubric_path, encoding="utf-8") as file_handle:
        return json.load(file_handle)


def build_case_prompt(case_directory, actual_directory, criteria):
    """Assemble the prompt: the task, the human checklist, criteria, and output."""
    return "\n".join(
        [
            "## Task the skill was given",
            read_text(os.path.join(case_directory, "input.md"), MAX_FILE_BYTES),
            "## Human checklist for this case",
            read_text(os.path.join(case_directory, "rubric.md"), MAX_FILE_BYTES),
            "## Criteria to grade",
            render_criteria(criteria),
            "## Output the skill produced",
            render_output(actual_directory),
            "## Reply format",
            'Reply with JSON only: {"criteria": [{"id": "<id>", "verdict":',
            '"PASS" or "FAIL", "evidence": "<path>:<line> — <quote>", '
            '"reason": "<one sentence>"}]}',
        ]
    )


def render_criteria(criteria):
    """Render the criteria as a numbered list the judge can answer by id."""
    lines = []
    for criterion in criteria:
        lines.append(
            "- %s (%s): %s"
            % (
                criterion.get("id", "?"),
                criterion.get("severity", "error"),
                criterion.get("statement", ""),
            )
        )
        if criterion.get("guidance"):
            lines.append("  How to judge: %s" % criterion["guidance"])
    return "\n".join(lines)


def render_output(actual_directory):
    """Render the produced tree and the text of every file in it."""
    paths = list_output_paths(actual_directory)
    if not paths:
        return "(the output directory is empty — every criterion fails)"
    blocks = ["Files: %s" % ", ".join(paths)]
    remaining = MAX_TOTAL_BYTES
    for path in paths:
        if remaining <= 0:
            blocks.append("(further files omitted: evidence budget exhausted)")
            break
        text = read_text(
            os.path.join(actual_directory, path), min(MAX_FILE_BYTES, remaining)
        )
        remaining -= len(text)
        blocks.append("\n### %s\n%s" % (path, text))
    return "\n".join(blocks)


def list_output_paths(actual_directory):
    """Return every file path under the output directory, relative and sorted."""
    paths = []
    for directory_path, directory_names, file_names in os.walk(actual_directory):
        directory_names[:] = sorted(
            name for name in directory_names if name not in SKIPPED_DIRECTORY_NAMES
        )
        for file_name in sorted(file_names):
            absolute_path = os.path.join(directory_path, file_name)
            paths.append(os.path.relpath(absolute_path, actual_directory))
    return paths


def read_text(path, byte_limit):
    """Return a file's text, truncated to `byte_limit`, or a marker when unreadable."""
    if not os.path.exists(path):
        return "(missing: %s)" % path
    if not is_text_path(path):
        return "(binary file, not shown)"
    with open(path, encoding="utf-8", errors="replace") as file_handle:
        return file_handle.read(byte_limit)


def is_text_path(path):
    """Whether a path looks like text worth showing the judge."""
    _, extension = os.path.splitext(path)
    return extension in TEXT_SUFFIXES or extension == ""


def call_judge_endpoint(config, prompt):
    """POST the prompt to the configured endpoint and return the reply text."""
    request = urllib.request.Request(
        config["url"],
        data=json.dumps(
            {
                "model": config["model"],
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            }
        ).encode("utf-8"),
        method="POST",
    )
    request.add_header("Content-Type", "application/json")
    if config.get("key"):
        request.add_header("Authorization", "Bearer %s" % config["key"])
    try:
        with urllib.request.urlopen(
            request, timeout=REQUEST_TIMEOUT_SECONDS
        ) as response:
            payload = json.loads(response.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise JudgeUnavailable("judge request failed: %s" % error)
    return extract_reply_text(payload)


def extract_reply_text(payload):
    """Return the assistant text from an OpenAI or an Ollama reply."""
    choices = payload.get("choices")
    if isinstance(choices, list) and choices:
        return str(choices[0].get("message", {}).get("content", ""))
    message = payload.get("message")
    if isinstance(message, dict):
        return str(message.get("content", ""))
    raise JudgeUnavailable("judge reply carried no message content")


def parse_judge_reply(reply_text):
    """Return {criterion_id: (is_passing, detail)} read from the judge's JSON."""
    payload = decode_json_object(reply_text)
    verdicts = {}
    for entry in payload.get("criteria", []):
        if not isinstance(entry, dict):
            continue
        verdict = str(entry.get("verdict", "")).strip().upper()
        evidence = str(entry.get("evidence", "")).strip()
        if verdict not in ("PASS", "FAIL"):
            continue
        if not evidence:
            verdicts[str(entry.get("id", ""))] = (False, "no evidence cited")
            continue
        detail = "%s — %s" % (
            evidence[:200],
            str(entry.get("reason", "")).strip()[:200],
        )
        verdicts[str(entry.get("id", ""))] = (verdict == "PASS", detail)
    return verdicts


def decode_json_object(reply_text):
    """Return the first JSON object in the reply, ignoring any prose or fence."""
    start = reply_text.find("{")
    end = reply_text.rfind("}")
    if start < 0 or end <= start:
        raise JudgeUnavailable("judge reply was not JSON: %r" % reply_text[:200])
    try:
        return json.loads(reply_text[start : end + 1])
    except ValueError as error:
        raise JudgeUnavailable("judge reply was not valid JSON: %s" % error)


def summarize_verdicts(criteria, verdicts):
    """Combine per-criterion verdicts into a case verdict and result rows."""
    results = []
    has_blocking_failure = False
    has_warning_failure = False
    for criterion in criteria:
        criterion_id = criterion.get("id", "?")
        is_passing, detail = verdicts.get(
            criterion_id, (False, "the judge returned no verdict for this criterion")
        )
        if not is_passing:
            if criterion.get("severity", "error") == "warning":
                has_warning_failure = True
            else:
                has_blocking_failure = True
        results.append(
            (
                criterion_id,
                is_passing,
                "%s — %s" % (criterion.get("statement", ""), detail),
            )
        )
    if has_blocking_failure:
        return ("FAIL", results)
    return ("PARTIAL" if has_warning_failure else "PASS", results)
