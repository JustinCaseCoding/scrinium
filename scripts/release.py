#!/usr/bin/env python3
"""Cut a Scrinium release in one pass: bump, commit, push, tag, verify.

Usage:
    python scripts/release.py 0.4.0-alpha.10 [--notes FILE] [--dry-run]
                              [--repo-dir DIR] [--docs-dir DIR]

Steps, in order:
  1. validate a clean git tree on branch main that matches origin/main
  2. validate the semantic version shape and that it is newer than VERSION
  3. bump VERSION in scrinium/__init__.py and VERSION/NEW_VERSION in
     scripts/capture_screenshots.mjs, commit "release: bump version to X"
  4. point the install links in README.md and the optional docs README at X,
     commit "docs: point install links to X"
  5. run the full test suite with the repository venv python
  6. push main, wait for the main CI run, abort when it fails
  7. create and push the annotated tag vX, wait for the tag CI run
  8. verify the published release carries the expected assets and checksums
  9. apply --notes through `gh release edit` when a notes file was supplied
 10. print the next-state facts for PROJECT.md/INDEX.md

--dry-run prints the planned edits and actions without changing files and
without running a mutating gh command. Standard library only, Python 3.10+.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import urllib.request
from dataclasses import dataclass, field
from typing import Callable

REPO_SLUG = "JustinCaseCoding/scrinium"
BRANCH = "main"
WORKFLOW = "ci.yml"

SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-(alpha|beta|rc)\.([1-9]\d*))?$"
)
INIT_RE = re.compile(r'^(VERSION\s*=\s*")([^"]+)(")', re.MULTILINE)
CAPTURE_RE = re.compile(
    r"^(const\s+(NEW_)?VERSION\s*=\s*')([^']+)(')", re.MULTILINE
)

INIT_PATH = ("scrinium", "__init__.py")
CAPTURE_PATH = ("scripts", "capture_screenshots.mjs")
README_NAME = "README.md"

REQUIRED_ASSETS = (
    "install.sh",
    "SHA256SUMS.txt",
    "scrinium_x86_64_installer.exe",
    "scrinium_x86_64_portable.exe",
)
WHEEL_SUFFIX = ".whl"

Runner = Callable[..., "subprocess.CompletedProcess[str]"]


class ReleaseError(RuntimeError):
    """A failed precondition or remote step; the message names what to do."""


@dataclass
class Edit:
    """One file the release rewrites, with the text it should end up with."""

    path: str
    before: str
    after: str
    label: str = ""

    def summary(self, base: str) -> str:
        rel = self.label or os.path.relpath(self.path, base)
        lines = [f"  {rel}"]
        for old, new in zip(self.before.splitlines(), self.after.splitlines()):
            if old != new:
                lines.append(f"    - {old.strip()}")
                lines.append(f"    + {new.strip()}")
        if len(lines) == 1:
            lines.append("    (no text change)")
        return "\n".join(lines)


@dataclass
class Plan:
    """Everything the release will print and do; built without side effects."""

    version: str
    tag: str
    previous: str
    repo_dir: str
    docs_dir: str
    notes_file: str | None = None
    edits: list[Edit] = field(default_factory=list)
    docs_edit: Edit | None = None
    notes: list[str] = field(default_factory=list)
    facts: list[tuple[str, str]] = field(default_factory=list)


# --------------------------------------------------------------------------
# version helpers
# --------------------------------------------------------------------------
def version_key(text: str) -> tuple:
    """Rank like scrinium.updater.parse_version: alpha.10 > alpha.9 > plain."""
    raw = str(text or "").strip().lstrip("vV")
    head = SEMVER_RE.match(raw)
    if not head:
        return ()
    core = (int(head.group(1)), int(head.group(2)), int(head.group(3)))
    stage = head.group(4)
    if not stage:
        return core + (4, 0)
    order = {"alpha": 1, "beta": 2, "rc": 3}[stage]
    return core + (order, int(head.group(5)))


def is_newer(candidate: str, current: str) -> bool:
    return version_key(candidate) > version_key(current)


def validate_version(version: str) -> str:
    if not SEMVER_RE.match(version):
        raise ReleaseError(
            f"invalid version {version!r}: expected MAJOR.MINOR.PATCH or "
            "MAJOR.MINOR.PATCH-alpha.N (beta/rc), no leading v"
        )
    return version


def next_alpha(version: str) -> str:
    """The demo NEW_VERSION in the capture script: the alpha counter after X."""
    match = SEMVER_RE.match(version)
    if not match or match.group(4) != "alpha":
        return version
    return (
        f"{match.group(1)}.{match.group(2)}.{match.group(3)}"
        f"-alpha.{int(match.group(5)) + 1}"
    )


# --------------------------------------------------------------------------
# file edits (pure text in, text out)
# --------------------------------------------------------------------------
def read_text(path: str) -> str:
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def current_version(repo_dir: str) -> str:
    path = os.path.join(repo_dir, *INIT_PATH)
    if not os.path.isfile(path):
        raise ReleaseError(f"missing {path}; is --repo-dir the scrinium checkout?")
    match = INIT_RE.search(read_text(path))
    if not match:
        raise ReleaseError(f"no VERSION literal found in {path}")
    return match.group(2)


def bump_init(text: str, version: str) -> str:
    match = INIT_RE.search(text)
    if not match:
        raise ReleaseError("scrinium/__init__.py carries no VERSION line")
    if match.group(2) == version:
        raise ReleaseError(f"scrinium/__init__.py already says {version}")
    return INIT_RE.sub(lambda m: f"{m.group(1)}{version}{m.group(3)}", text, count=1)


def bump_capture(text: str, version: str) -> str:
    """VERSION takes the new number, NEW_VERSION the next alpha counter."""
    if not CAPTURE_RE.search(text):
        raise ReleaseError("scripts/capture_screenshots.mjs carries no VERSION line")
    following = next_alpha(version)
    return CAPTURE_RE.sub(
        lambda m: f"{m.group(1)}{following if m.group(2) else version}{m.group(4)}",
        text,
    )


def retarget_links(text: str, old: str, new: str) -> tuple[str, int]:
    """Swap v<old> for v<new> in install/release links and pinned-release text.

    Only lines that pin a release (download URL, --release example, "carries"
    or "published" note) move; historical mentions such as the older
    v0.1.0-alpha.2 or v0.0.3-beta.1 lines stay untouched because their tag
    text differs.
    """
    old_tag, new_tag = f"v{old}", f"v{new}"
    changed = 0
    out: list[str] = []
    for line in text.splitlines(keepends=True):
        if old_tag in line and any(
            marker in line
            for marker in ("releases/download", "--release", "pins one", "carries",
                           "published")
        ):
            new_line = line.replace(old_tag, new_tag)
            if new_line != line:
                changed += 1
            out.append(new_line)
        else:
            out.append(line)
    return "".join(out), changed


# --------------------------------------------------------------------------
# subprocess plumbing (patched in tests)
# --------------------------------------------------------------------------
def run(
    cmd: list[str],
    cwd: str | None = None,
    check: bool = True,
    env: dict[str, str] | None = None,
) -> "subprocess.CompletedProcess[str]":
    printable = " ".join(shlex.quote(str(part)) for part in cmd)
    result = subprocess.run(
        [str(part) for part in cmd],
        cwd=cwd,
        text=True,
        capture_output=True,
        env=env,
    )
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise ReleaseError(f"command failed ({result.returncode}): {printable}\n{detail}")
    return result


def git(repo_dir: str, *args: str, check: bool = True) -> str:
    return (run(["git", *args], cwd=repo_dir, check=check).stdout or "").strip()


def gh(repo_dir: str, *args: str, check: bool = True) -> str:
    return (run(["gh", *args], cwd=repo_dir, check=check).stdout or "").strip()


# --------------------------------------------------------------------------
# preconditions
# --------------------------------------------------------------------------
def is_git_checkout(repo_dir: str) -> bool:
    """A .git directory or a .git file (linked worktree); never a parent repo."""
    return os.path.exists(os.path.join(repo_dir, ".git"))


_IGNORED_UNTRACKED = (".venv-linux",)


def _entry_is_ignored(entry: str) -> bool:
    """A local venv ignored on the maintainer's machine only, not in .gitignore."""
    path = entry[3:]
    trimmed = path.rstrip("/")
    return any(trimmed == suffix or trimmed.startswith(suffix + "/")
               for suffix in _IGNORED_UNTRACKED)


def check_tree(repo_dir: str) -> str:
    """Clean tree, branch main, and HEAD identical to origin/main."""
    if not is_git_checkout(repo_dir):
        raise ReleaseError(f"{repo_dir} is not a git checkout")
    branch = git(repo_dir, "rev-parse", "--abbrev-ref", "HEAD")
    if branch != BRANCH:
        raise ReleaseError(
            f"on branch {branch!r}; switch to {BRANCH} before cutting a release"
        )
    status = [line for line in git(repo_dir, "status", "--porcelain").splitlines()
              if line and not (line.startswith("?? ") and _entry_is_ignored(line))]
    if status:
        raise ReleaseError(
            "working tree is not clean:\n" + "\n".join(status) + "\ncommit or stash first"
        )
    head = git(repo_dir, "rev-parse", "HEAD")
    git(repo_dir, "fetch", "origin", BRANCH)
    remote = git(repo_dir, "ls-remote", "origin", f"refs/heads/{BRANCH}")
    remote_sha = remote.split()[0] if remote else ""
    if not remote_sha:
        raise ReleaseError(f"origin/{BRANCH} not found; check the remote")
    if remote_sha != head:
        raise ReleaseError(
            f"local {BRANCH} ({head[:12]}) is not at origin/{BRANCH} "
            f"({remote_sha[:12]}); pull or push first"
        )
    return head


def check_tag_free(repo_dir: str, tag: str) -> None:
    if git(repo_dir, "tag", "--list", tag):
        raise ReleaseError(f"tag {tag} already exists locally")
    if git(repo_dir, "ls-remote", "--tags", "origin", f"refs/tags/{tag}"):
        raise ReleaseError(f"tag {tag} already exists on origin")


def venv_python(repo_dir: str) -> str:
    for name in (".venv", ".venv-linux"):
        candidate = os.path.join(repo_dir, name, "bin", "python")
        if os.path.isfile(candidate):
            return candidate
    raise ReleaseError(
        "no repository venv found (.venv or .venv-linux); create one with "
        "python3 -m venv .venv && .venv/bin/pip install pytest"
    )


# --------------------------------------------------------------------------
# plan (no side effects)
# --------------------------------------------------------------------------
def build_plan(version: str, repo_dir: str, docs_dir: str,
               notes_file: str | None = None) -> Plan:
    version = validate_version(version)
    repo_dir = os.path.abspath(repo_dir)
    docs_dir = os.path.abspath(docs_dir)
    head = check_tree(repo_dir)
    previous = current_version(repo_dir)
    if not is_newer(version, previous):
        raise ReleaseError(
            f"{version} is not newer than the current VERSION {previous}"
        )
    tag = f"v{version}"
    check_tag_free(repo_dir, tag)
    venv_python(repo_dir)

    plan = Plan(version=version, tag=tag, previous=previous, repo_dir=repo_dir,
                docs_dir=docs_dir, notes_file=notes_file)
    plan.facts.append(("base commit", head))

    init_file = os.path.join(repo_dir, *INIT_PATH)
    before = read_text(init_file)
    plan.edits.append(Edit(init_file, before, bump_init(before, version)))

    capture_file = os.path.join(repo_dir, *CAPTURE_PATH)
    if os.path.isfile(capture_file):
        before = read_text(capture_file)
        plan.edits.append(Edit(capture_file, before, bump_capture(before, version)))
    else:
        plan.notes.append(f"warning: {capture_file} is missing; skipped")

    readme = os.path.join(repo_dir, README_NAME)
    if os.path.isfile(readme):
        before = read_text(readme)
        after, count = retarget_links(before, previous, version)
        if count:
            plan.edits.append(Edit(readme, before, after))
        else:
            plan.notes.append(
                f"warning: {README_NAME} has no v{previous} install link to move"
            )
    else:
        plan.notes.append(f"warning: {README_NAME} is missing; skipped")

    docs_readme = os.path.join(docs_dir, README_NAME)
    if os.path.isfile(docs_readme):
        before = read_text(docs_readme)
        after, count = retarget_links(before, previous, version)
        if count:
            plan.docs_edit = Edit(docs_readme, before, after, label="docs README.md")
        else:
            plan.notes.append(
                f"docs README {docs_readme}: no v{previous} reference to update"
            )
    else:
        plan.notes.append(f"docs README {docs_readme}: not present, skipped")
    return plan


def bump_paths(plan: Plan) -> list[str]:
    """The version-bump commit carries only the two version-bearing files."""
    return [os.path.relpath(edit.path, plan.repo_dir).replace(os.sep, "/")
            for edit in plan.edits
            if edit.path != os.path.join(plan.repo_dir, README_NAME)]


def docs_paths(plan: Plan) -> list[str]:
    return [os.path.relpath(edit.path, plan.repo_dir).replace(os.sep, "/")
            for edit in plan.edits
            if edit.path == os.path.join(plan.repo_dir, README_NAME)]


# --------------------------------------------------------------------------
# remote steps
# --------------------------------------------------------------------------
def _runs(repo_dir: str, *args: str) -> list[dict]:
    raw = gh(repo_dir, "run", "list", *args, "--json",
             "databaseId,headBranch,headSha,event,status,conclusion")
    return json.loads(raw or "[]")


def find_main_run(repo_dir: str, head: str) -> str:
    runs = _runs(repo_dir, "--workflow", WORKFLOW, "--branch", BRANCH,
                 "--limit", "10")
    match = next((r for r in runs if r.get("headSha") == head), None)
    if not match:
        raise ReleaseError(
            f"no {WORKFLOW} run found for {head[:12]} on {BRANCH}; the workflow "
            "may not trigger on that commit (a README-only commit needs "
            f"`gh workflow run {WORKFLOW} --ref {BRANCH}`)"
        )
    return str(match["databaseId"])


def find_tag_run(repo_dir: str, tag: str, head: str) -> str:
    runs = _runs(repo_dir, "--workflow", WORKFLOW, "--limit", "20")
    by_branch = next((r for r in runs if r.get("headBranch") == tag), None)
    by_sha = next(
        (r for r in runs
         if r.get("event") == "push" and r.get("headSha") == head
         and r.get("workflowName", WORKFLOW) == WORKFLOW),
        None,
    )
    match = by_branch or by_sha
    if not match:
        raise ReleaseError(
            f"no {WORKFLOW} run found for tag {tag}; check "
            f"`gh run list --workflow {WORKFLOW}`"
        )
    return str(match["databaseId"])


def wait_run(repo_dir: str, run_id: str, label: str) -> None:
    result = run(["gh", "run", "watch", run_id, "--exit-status"],
                 cwd=repo_dir, check=False)
    if result.returncode != 0:
        detail = ((result.stdout or "") + (result.stderr or "")).strip()
        raise ReleaseError(
            f"{label} run {run_id} failed (exit {result.returncode}):\n{detail}\n"
            f"read the log with `gh run view {run_id} --log-failed`"
        )


def verify_release(repo_dir: str, tag: str, plan: Plan, check_sums: bool = True) -> None:
    """Check the published release carries every asset and matching sums."""
    raw = gh(repo_dir, "release", "view", tag, "--json",
             "tagName,isPrerelease,isDraft,assets,createdAt")
    if not raw:
        raise ReleaseError(f"release {tag} was not found after the tag run")
    info = json.loads(raw)
    if info.get("isDraft"):
        raise ReleaseError(f"release {tag} is still a draft")
    assets = info.get("assets", [])
    names = [asset.get("name", "") for asset in assets]
    missing = [name for name in REQUIRED_ASSETS if name not in names]
    wheel = next((name for name in names if name.endswith(WHEEL_SUFFIX)), "")
    if not wheel:
        missing.append(f"*{WHEEL_SUFFIX}")
    if missing:
        raise ReleaseError(
            f"release {tag} is missing assets: {', '.join(missing)}; "
            f"found: {', '.join(names) or 'none'}"
        )
    for asset in assets:
        plan.facts.append((f"asset {asset.get('name', '')}",
                           f"{asset.get('size', 0)} bytes"))
    if info.get("isPrerelease"):
        plan.facts.append(("release", f"{tag} is a pre-release"))

    if check_sums:
        sums_asset = next(a for a in assets if a.get("name") == "SHA256SUMS.txt")
        sums_text = _asset_bytes(repo_dir, sums_asset).decode("utf-8", "replace")
        check_published_sums(repo_dir, tag, sums_text, assets, plan)


def _asset_bytes(repo_dir: str, asset: dict) -> bytes:
    """Fetch one published asset into memory; patched in tests.

    The release asset API URL returns JSON with the base64 content; its
    browser_download_url answers the raw bytes. The sums file is small and
    goes through the API, the binaries through the direct download.
    """
    url = asset.get("url", "")
    if url:
        data = json.loads(gh(repo_dir, "api", url) or "{}")
        if isinstance(data, dict) and "content" in data:
            return base64.b64decode(data.get("content", ""))
    download = asset.get("browser_download_url") or asset.get("download_url") or ""
    if not download:
        raise ReleaseError(f"asset {asset.get('name', '?')} carries no download url")
    request = urllib.request.Request(download,
                                     headers={"User-Agent": "scrinium-release"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.read()
    except Exception as exc:  # report the file name in plain words
        raise ReleaseError(f"download failed for {asset.get('name', download)}: {exc}") from exc


def check_published_sums(repo_dir: str, tag: str, sums_text: str,
                         assets: list[dict], plan: Plan) -> None:
    """Compare the published SHA256SUMS.txt against the published assets."""
    entries: dict[str, str] = {}
    for line in sums_text.splitlines():
        parts = line.split()
        if len(parts) == 2:
            entries[parts[1]] = parts[0].lower()
    if not entries:
        raise ReleaseError(f"release {tag}: SHA256SUMS.txt is empty")
    for name, expected in entries.items():
        asset = next((a for a in assets if a.get("name") == name), None)
        if asset is None:
            raise ReleaseError(
                f"release {tag}: SHA256SUMS.txt names {name}, which is not attached"
            )
        digest = hashlib.sha256(_asset_bytes(repo_dir, asset)).hexdigest()
        if digest != expected:
            raise ReleaseError(
                f"release {tag}: sha256 mismatch for {name}: "
                f"published {expected}, downloaded {digest}"
            )
        plan.facts.append((f"sha256 {name}", expected))


# --------------------------------------------------------------------------
# execution
# --------------------------------------------------------------------------
def commit_step(repo_dir: str, paths: list[str], title: str, body: str) -> None:
    git(repo_dir, "add", "--", *paths)
    git(repo_dir, "commit", "-m", title, "-m", body)


def run_suite(repo_dir: str) -> str:
    python = venv_python(repo_dir)
    result = run([python, "-m", "pytest", "-q"], cwd=repo_dir, check=False)
    tail = (result.stdout or "").strip().splitlines()
    summary = tail[-1] if tail else ""
    if result.returncode != 0:
        raise ReleaseError(
            f"test suite failed (exit {result.returncode}):\n"
            + "\n".join(tail[-25:])
        )
    return summary


def execute(plan: Plan) -> None:
    repo_dir = plan.repo_dir
    version = plan.version
    tag = plan.tag

    for edit in plan.edits:
        write_text(edit.path, edit.after)

    bump = bump_paths(plan)
    if bump:
        commit_step(
            repo_dir, bump, f"release: bump version to {version}",
            f"Set VERSION to {version} and move the capture script demo versions along.",
        )
    docs = docs_paths(plan)
    if docs:
        commit_step(
            repo_dir, docs, f"docs: point install links to {version}",
            f"Move the README install links and pinned-release note to {tag}.",
        )
    if plan.docs_edit is not None:
        write_text(plan.docs_edit.path, plan.docs_edit.after)
        plan.facts.append(
            ("docs README", f"{plan.docs_edit.path} updated, uncommitted")
        )
    plan.facts.append(("release commit", git(repo_dir, "rev-parse", "--short", "HEAD")))

    plan.facts.append(("tests", run_suite(repo_dir)))

    git(repo_dir, "push", "origin", BRANCH)
    head = git(repo_dir, "rev-parse", "HEAD")
    plan.facts.append(("pushed main", head))

    main_run = find_main_run(repo_dir, head)
    plan.facts.append(("main run", main_run))
    wait_run(repo_dir, main_run, "main")

    git(repo_dir, "tag", "-a", tag, "-m", f"Scrinium {tag}")
    git(repo_dir, "push", "origin", tag)
    plan.facts.append(("tag", f"{tag} -> {head[:12]}"))

    tag_run = find_tag_run(repo_dir, tag, head)
    plan.facts.append(("tag run", tag_run))
    wait_run(repo_dir, tag_run, "tag")

    verify_release(repo_dir, tag, plan)

    if plan.notes_file:
        gh(repo_dir, "release", "edit", tag, "--notes-file", plan.notes_file,
           "--prerelease")
        plan.facts.append(("notes", f"applied from {plan.notes_file}"))


def print_plan(plan: Plan) -> None:
    print(f"dry run: Scrinium {plan.previous} -> {plan.version} (tag {plan.tag})")
    print("planned edits:")
    if plan.edits:
        for edit in plan.edits:
            print(edit.summary(plan.repo_dir))
    else:
        print("  (none)")
    if plan.docs_edit is not None:
        print("  docs checkout (left uncommitted):")
        print(plan.docs_edit.summary(plan.docs_dir))
    print("planned actions:")
    print(f"  - git add {' '.join(bump_paths(plan)) or '(nothing)'}")
    print(f'  - git commit -m "release: bump version to {plan.version}" '
          '-m "<one sentence>"')
    if docs_paths(plan):
        print(f"  - git add {' '.join(docs_paths(plan))}")
        print(f'  - git commit -m "docs: point install links to {plan.version}" '
              '-m "<one sentence>"')
    print(f"  - {venv_python(plan.repo_dir)} -m pytest -q")
    print(f"  - git push origin {BRANCH}")
    print(f"  - gh run list --workflow {WORKFLOW} --branch {BRANCH}, "
          "gh run watch <id> --exit-status")
    print(f'  - git tag -a {plan.tag} -m "Scrinium {plan.tag}"')
    print(f"  - git push origin {plan.tag}")
    print(f"  - gh run list --workflow {WORKFLOW}, gh run watch <id> --exit-status")
    print(f"  - gh release view {plan.tag} --json assets,isPrerelease,isDraft,createdAt")
    print("    required assets: " + ", ".join(REQUIRED_ASSETS) + ", *" + WHEEL_SUFFIX)
    if plan.notes_file:
        print(f"  - gh release edit {plan.tag} --notes-file {plan.notes_file} "
              "--prerelease")
    for item in plan.notes:
        print(f"  note: {item}")
    print("facts available before the run (no network calls were made):")
    for key, value in plan.facts:
        print(f"  {key}: {value}")


def print_facts(plan: Plan) -> None:
    print("next-state facts for PROJECT.md/INDEX.md:")
    for key, value in plan.facts:
        print(f"  {key}: {value}")


# --------------------------------------------------------------------------
# cli
# --------------------------------------------------------------------------
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="release.py",
        description="Cut a Scrinium release: bump, commit, push, tag, verify.",
    )
    parser.add_argument("version", help="new version, e.g. 0.4.0-alpha.10")
    parser.add_argument("--notes", metavar="FILE",
                        help="release notes file to apply after publishing")
    parser.add_argument("--dry-run", action="store_true",
                        help="print planned edits and actions, change nothing")
    parser.add_argument("--repo-dir", default=None,
                        help="scrinium checkout (default: the checkout holding this script)")
    parser.add_argument("--docs-dir", default=None,
                        help="optional SCR_docs checkout whose README links get updated")
    return parser.parse_args(argv)


def default_repo_dir() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def default_docs_dir(repo_dir: str) -> str:
    return os.path.join(os.path.dirname(repo_dir), "SCR_docs")


def main(argv: list[str] | None = None, *, runner: Runner | None = None) -> int:
    global run

    if runner is not None:
        run = runner
    args = parse_args(argv)
    repo_dir = os.path.abspath(args.repo_dir or default_repo_dir())
    docs_dir = os.path.abspath(args.docs_dir or default_docs_dir(repo_dir))
    if args.notes and not os.path.isfile(args.notes):
        print(f"release: notes file not found: {args.notes}", file=sys.stderr)
        return 2
    try:
        plan = build_plan(args.version, repo_dir, docs_dir, args.notes)
        if args.dry_run:
            print_plan(plan)
            return 0
        execute(plan)
        print_facts(plan)
        return 0
    except ReleaseError as exc:
        print(f"release: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
