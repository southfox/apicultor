import argparse
import importlib.util
import os
import re
import sys
import urllib.error
from pathlib import Path

PROTECTED_BRANCHES = {"main"}
SKIP_TOKEN = "[no-pr]"
BRANCH_ISSUE = re.compile(r"^(\d+)[-_]")
COMMIT_ISSUE = re.compile(r"#(\d+)\b")
TEMPLATE = Path(__file__).resolve().parents[1] / "pull_request_template.md"

TYPES = ["Bug fix", "Feature", "Refactor / cleanup", "Build / release"]
PLATFORMS = ["Android", "iOS", "Web"]
ALL_PLATFORMS = set(PLATFORMS)
SHARED_PATHS = ("lib/", "pubspec.yaml", "pubspec.lock", "assets/")
LABEL_PLATFORMS = {"android": {"Android"}, "ios": {"iOS"}, "web": {"Web"}}
TEST_JOB = "Tests / Analyze and unit tests"
SCRIPT_JOB = "Script tests"
BUILD_JOB = re.compile(r"^Build / Build (Android|iOS|web)$")
SCHEMA_FILE = "lib/data/schema.dart"


def helpers():
    path = Path(__file__).with_name("post-comments.py")
    spec = importlib.util.spec_from_file_location("post_comments", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def issue_number(branch, messages):
    match = BRANCH_ISSUE.match(branch)
    if match:
        return int(match.group(1))
    for message in messages:
        found = COMMIT_ISSUE.search(message)
        if found:
            return int(found.group(1))
    return None


def platforms_for(paths, labels=()):
    found = set()
    for path in paths:
        if path.startswith(SHARED_PATHS):
            found |= ALL_PLATFORMS
        elif path.startswith("android/"):
            found.add("Android")
        elif path.startswith("ios/"):
            found.add("iOS")
        elif path.startswith("web/"):
            found.add("Web")
    for label in labels:
        found |= LABEL_PLATFORMS.get(label.lower(), set())
    return found


def types_for(paths, issue_type):
    found = set()
    if issue_type == "Bug":
        found.add("Bug fix")
    elif issue_type in ("Task", "Feature"):
        found.add("Feature")
    if any(path.startswith((".github/", "tool/")) for path in paths):
        found.add("Build / release")
    return found


def boxes(options, checked):
    return "\n".join(f"- [{'x' if option in checked else ' '}] {option}" for option in options)


def block(name, content):
    return f"<!-- apicultor:auto-pr:{name} -->\n{content.strip()}\n<!-- /apicultor:auto-pr:{name} -->"


def replace_block(body, name, content):
    pattern = re.compile(rf"<!-- apicultor:auto-pr:{name} -->.*?<!-- /apicultor:auto-pr:{name} -->", re.DOTALL)
    if not pattern.search(body):
        return body
    return pattern.sub(lambda _: block(name, content), body, count=1)


def first_paragraph(text, limit=600):
    for paragraph in re.split(r"\n\s*\n", text or ""):
        stripped = "\n".join(line for line in paragraph.splitlines() if not line.lstrip().startswith("#")).strip()
        if not stripped or stripped.startswith(("#", "<img", "|", "!", "<!--", "- [")):
            continue
        cleaned = re.sub(r"<[^>]+>", "", stripped)
        cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", " ".join(cleaned.split()))
        if not cleaned:
            continue
        return cleaned if len(cleaned) <= limit else cleaned[: limit - 1].rsplit(" ", 1)[0] + "…"
    return ""


def summary_for(number, issue, messages, paths):
    lines = []
    if number:
        lines += [f"Closes #{number}", ""]
    description = first_paragraph((issue or {}).get("body"))
    if description:
        lines += [description, ""]
    subjects = []
    for message in messages:
        subject = message.splitlines()[0].strip()
        if subject and not subject.startswith("Merge ") and subject not in subjects:
            subjects.append(subject)
    if subjects:
        lines += ["### Changes"] + [f"- {subject}" for subject in subjects] + [""]
    folders = sorted({"/".join(path.split("/")[:2]) if "/" in path else path for path in paths})
    if folders:
        shown = ", ".join(f"`{folder}`" for folder in folders[:12])
        more = f" and {len(folders) - 12} more" if len(folders) > 12 else ""
        count = f"{len(paths)} file" + ("" if len(paths) == 1 else "s")
        lines.append(f"Changed: {shown}{more} ({count}).")
    return "\n".join(lines)


def checklist_block(paths):
    items = [
        ("Local schema changes are compatible with data already on devices (or none)", SCHEMA_FILE not in paths),
        ("Supabase schema and sync rules updated to match (or not needed)", SCHEMA_FILE not in paths),
        ("Inspections and other field records are never overwritten or dropped", False),
    ]
    return "\n".join(f"- [{'x' if checked else ' '}] {item}" for item, checked in items)


def testing_block(results=None):
    if not results:
        return "_CI results appear here when the checks finish._"
    lines = []
    tests = results.get(TEST_JOB)
    if tests:
        lines.append(f"- [{'x' if tests == 'success' else ' '}] `flutter analyze` and `flutter test` pass (CI: {tests})")
    builds = sorted((BUILD_JOB.match(name).group(1), result) for name, result in results.items() if BUILD_JOB.match(name))
    if builds:
        ok = all(result == "success" for _, result in builds)
        detail = ", ".join(name if result == "success" else f"{name} ({result})" for name, result in builds)
        lines.append(f"- [{'x' if ok else ' '}] Builds: {detail}")
    scripts = results.get(SCRIPT_JOB)
    if scripts:
        lines.append(f"- [{'x' if scripts == 'success' else ' '}] CI script tests pass (CI: {scripts})")
    return "\n".join(lines) or "_No checks ran for this change._"


def render(template, number, issue, messages, files):
    paths = [item["filename"] for item in files]
    labels = [label["name"] for label in (issue or {}).get("labels", [])]
    issue_type = ((issue or {}).get("type") or {}).get("name")
    body = template
    body = re.sub(r"^Closes #[ \t]*$", lambda _: block("summary", summary_for(number, issue, messages, paths)), body, count=1, flags=re.MULTILINE)
    body = body.replace(boxes(TYPES, set()), block("type", boxes(TYPES, types_for(paths, issue_type))), 1)
    body = body.replace(boxes(PLATFORMS, set()), block("platforms", boxes(PLATFORMS, platforms_for(paths, labels))), 1)
    body = re.sub(
        r"(## Testing\n)((?:- \[ \] .*\n)+)",
        lambda match: match.group(1) + block("testing", testing_block()) + "\n" + "".join(
            line + "\n" for line in match.group(2).splitlines() if "tested on" in line.lower()
        ),
        body,
        count=1,
    )
    body = re.sub(r"(## Checklist\n)((?:- \[ \] .*\n?)+)", lambda match: match.group(1) + block("checklist", checklist_block(paths)) + "\n", body, count=1)
    return body


def refresh(body, number, issue, messages, files):
    paths = [item["filename"] for item in files]
    labels = [label["name"] for label in (issue or {}).get("labels", [])]
    issue_type = ((issue or {}).get("type") or {}).get("name")
    body = replace_block(body, "summary", summary_for(number, issue, messages, paths))
    body = replace_block(body, "type", boxes(TYPES, types_for(paths, issue_type)))
    body = replace_block(body, "platforms", boxes(PLATFORMS, platforms_for(paths, labels)))
    body = replace_block(body, "testing", testing_block())
    body = replace_block(body, "checklist", checklist_block(paths))
    return body


def title_for(number, issue, messages):
    if issue and issue.get("title"):
        return f"{issue['title'].rstrip('.')}. #{number}"
    return messages[0].splitlines()[0] if messages else "Update"


def compare(api, repo, base, branch):
    payload = api.request("GET", f"/repos/{repo}/compare/{base}...{branch}?per_page=250")
    messages = [commit["commit"]["message"] for commit in payload.get("commits", [])]
    return payload.get("ahead_by", 0), messages, payload.get("files", [])


def load_issue(api, repo, number):
    if not number:
        return None
    try:
        issue = api.request("GET", f"/repos/{repo}/issues/{number}")
    except urllib.error.HTTPError:
        return None
    return None if "pull_request" in issue else issue


def write_output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"{name}={value}\n")


def open_command(args):
    api = helpers()
    if args.branch in PROTECTED_BRANCHES:
        print(f"{args.branch}: protected branch, no pull request")
        return
    owner = args.repo.split("/")[0]
    existing = api.request("GET", f"/repos/{args.repo}/pulls?state=open&head={owner}:{args.branch}") or []
    if existing:
        pull = existing[0]
        write_output("number", pull["number"])
        ahead, messages, files = compare(api, args.repo, pull["base"]["ref"], args.branch)
        number = issue_number(args.branch, messages)
        issue = load_issue(api, args.repo, number)
        body = refresh(pull.get("body") or "", number if issue else None, issue, messages, files)
        if body != (pull.get("body") or ""):
            api.request("PATCH", f"/repos/{args.repo}/pulls/{pull['number']}", {"body": body})
            print(f"#{pull['number']}: generated sections updated")
        else:
            print(f"#{pull['number']}: already up to date")
        return
    if SKIP_TOKEN in (args.head_message or ""):
        print(f"{args.branch}: {SKIP_TOKEN} in the last commit, skipped")
        return
    ahead, messages, files = compare(api, args.repo, args.base, args.branch)
    if ahead == 0:
        print(f"{args.branch}: no commits ahead of {args.base}")
        return
    number = issue_number(args.branch, messages)
    issue = load_issue(api, args.repo, number)
    if issue is None:
        number = None
    body = render(TEMPLATE.read_text(encoding="utf-8"), number, issue, messages, files)
    pull = api.request("POST", f"/repos/{args.repo}/pulls", {
        "title": title_for(number, issue, messages),
        "head": args.branch,
        "base": args.base,
        "body": body,
    })
    write_output("number", pull["number"])
    print(f"#{pull['number']}: opened {pull.get('html_url', '')}")


def job_results(api, repo, run_id, attempt):
    payload = api.request("GET", f"/repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100")
    results = {}
    for job in payload.get("jobs", []):
        if job["name"] in ("Result", "Auto-merge", "Pull request"):
            continue
        result = job.get("conclusion") or job.get("status")
        if result != "skipped":
            results[job["name"]] = result
    return results


def testing_command(args):
    api = helpers()
    pull = api.request("GET", f"/repos/{args.repo}/pulls/{args.pr}")
    body = pull.get("body") or ""
    if "<!-- apicultor:auto-pr:testing -->" not in body:
        print(f"#{args.pr}: no generated Testing section")
        return
    updated = replace_block(body, "testing", testing_block(job_results(api, args.repo, args.run_id, args.attempt)))
    if updated != body:
        api.request("PATCH", f"/repos/{args.repo}/pulls/{args.pr}", {"body": updated})
        print(f"#{args.pr}: Testing section updated")


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    opener = commands.add_parser("open")
    opener.add_argument("--repo", required=True)
    opener.add_argument("--branch", required=True)
    opener.add_argument("--base", default="main")
    opener.add_argument("--head-message", default=os.environ.get("HEAD_MESSAGE", ""))
    tester = commands.add_parser("testing")
    tester.add_argument("--repo", required=True)
    tester.add_argument("--pr", type=int, required=True)
    tester.add_argument("--run-id", required=True)
    tester.add_argument("--attempt", default="1")
    args = parser.parse_args()
    try:
        open_command(args) if args.command == "open" else testing_command(args)
    except urllib.error.HTTPError as error:
        print(f"GitHub API error {error.code}: {error.read().decode(errors='replace')[:300]}")
        sys.exit(1)


if __name__ == "__main__":
    main()
