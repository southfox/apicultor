import json
import os
import sys
from collections import defaultdict
from pathlib import Path


def parse(lines):
    suites, tests, errors, done = {}, {}, defaultdict(list), {}
    for line in lines:
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = event.get("type")
        if kind == "suite":
            suites[event["suite"]["id"]] = event["suite"].get("path") or ""
        elif kind == "testStart":
            test = event["test"]
            tests[test["id"]] = (test.get("suiteID"), test.get("name", ""))
        elif kind == "error":
            errors[event["testID"]].append(event.get("error", ""))
        elif kind == "testDone" and not event.get("hidden"):
            done[event["testID"]] = "skipped" if event.get("skipped") else event.get("result")

    passed, failed, skipped = [], [], []
    for test_id, result in done.items():
        suite_id, name = tests.get(test_id, (None, str(test_id)))
        suite = Path(suites.get(suite_id, "")).stem
        if result == "success":
            passed.append((suite, name))
        elif result == "skipped":
            skipped.append((suite, name))
        else:
            message = (errors.get(test_id) or [""])[0].strip().splitlines()
            failed.append((suite, name, message[0] if message else result))
    load_errors = [message for test_id, messages in errors.items() if test_id not in done for message in messages]
    return passed, failed, skipped, load_errors


def cell(text):
    return text.replace("|", "\\|").replace("\n", " ")[:300]


def grouped(cases):
    groups = defaultdict(list)
    for suite, name in cases:
        groups[suite].append(name)
    lines = []
    for suite in sorted(groups):
        lines.append(f"**{suite}**")
        lines.extend(f"- {name}" for name in sorted(groups[suite]))
        lines.append("")
    return lines


def render(passed, failed, skipped, load_errors, exit_code="", title="Unit tests", sha="", run_url=""):
    crashed = exit_code not in ("", "0") and not failed
    icon = "❌" if failed or crashed else "✅"
    summary = f"{len(passed)} passed, {len(failed)} failed"
    if skipped:
        summary += f", {len(skipped)} skipped"
    lines = [f"### {icon} {title}: {summary}", ""]
    details = []
    if sha:
        details.append(f"Commit `{sha[:7]}`")
    if run_url:
        details.append(f"[Workflow run]({run_url})")
    if details:
        lines += [" · ".join(details), ""]
    if crashed:
        lines += [
            f"> **The test run exited with code {exit_code} without reporting a failing test.** "
            "It probably failed to compile or load; check the workflow log.",
            "",
        ]
        lines += [f"> `{cell(message.strip().splitlines()[0])}`" for message in load_errors[:3] if message.strip()]
        if load_errors:
            lines.append("")
    if failed:
        lines += ["#### Failed", "", "| Suite | Test | Message |", "| --- | --- | --- |"]
        lines += [f"| {cell(suite)} | {cell(name)} | {cell(message)} |" for suite, name, message in sorted(failed)]
        lines.append("")
    if passed:
        lines += [f"<details><summary>Passed ({len(passed)})</summary>", ""] + grouped(passed) + ["</details>", ""]
    if skipped:
        lines += [f"<details><summary>Skipped ({len(skipped)})</summary>", ""] + grouped(skipped) + ["</details>", ""]
    if not passed and not failed and not skipped:
        lines += ["No test results were found.", ""]
    return "\n".join(lines)


def main():
    results = sys.argv[1]
    exit_code = sys.argv[2] if len(sys.argv) > 2 else ""
    title = sys.argv[3] if len(sys.argv) > 3 else "Unit tests"
    try:
        lines = Path(results).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        lines = []
    print(render(*parse(lines), exit_code, title, os.environ.get("HEAD_SHA", ""), os.environ.get("RUN_URL", "")))


if __name__ == "__main__":
    main()
