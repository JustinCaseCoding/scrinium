"""The release automation script: preconditions, edits, plan and remote steps.

Every subprocess and network call is stubbed; nothing real is pushed, tagged,
published or edited on GitHub.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "release.py")


def load_release():
    spec = importlib.util.spec_from_file_location("scrinium_release_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, module)
    spec.loader.exec_module(module)
    return module


release = load_release()

CURRENT = "0.4.0-alpha.9"
NEXT = "0.4.0-alpha.10"

INIT_TEXT = (
    'APP_NAME = "Scrinium"\n'
    'REPO = "JustinCaseCoding/scrinium"\n'
    'VERSION = "0.4.0-alpha.9"\n'
    'PORTABLE_NAME = "scrinium_x86_64_portable"\n'
)
CAPTURE_TEXT = (
    "const WIDTH = 1280;\n"
    "const VERSION = '0.4.0-alpha.9';\n"
    "const NEW_VERSION = '0.4.0-alpha.10';\n"
    "const PAGE = 'x';\n"
)
README_TEXT = (
    "## Install (alpha)\n"
    "$ curl -fsSL https://github.com/JustinCaseCoding/scrinium/releases/download/"
    "v0.4.0-alpha.9/install.sh | sh\n"
    "Without `--release` it takes the newest release; `--release\n"
    "v0.4.0-alpha.9` pins one; `sh install.sh --uninstall` removes it again.\n"
    "Windows: `v0.4.0-alpha.9` carries `scrinium_x86_64_portable.exe` (single\n"
    "The older `v0.1.0-alpha.2` carried the previous `Scrinium.exe` name, and\n"
    "`v0.0.3-beta.1` still carries the September sorter exe.\n"
)
DOCS_TEXT = (
    "Scrinium **0.4.0-alpha.9** is published as a pre-release.\n"
    "$ curl -fsSL https://github.com/JustinCaseCoding/scrinium/releases/download/"
    "v0.4.0-alpha.9/install.sh | sh\n"
    "`sh install.sh --release v0.4.0-alpha.9` takes that release\n"
    "Windows: `v0.4.0-alpha.9` carries `scrinium_x86_64_portable.exe` (one window\n"
)


# --------------------------------------------------------------------------
# fences
# --------------------------------------------------------------------------
def test_the_script_uses_only_the_standard_library():
    import ast

    tree = ast.parse(open(SCRIPT, encoding="utf-8").read())
    stdlib = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in stdlib, alias.name
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            assert node.module.split(".")[0] in stdlib, node.module


def test_the_script_has_no_german_identifiers_or_comments():
    text = open(SCRIPT, encoding="utf-8").read()
    for word in ("einstell", "ausgabe", "fehler", "versionieren", "pruef", "laeuft"):
        assert word not in text.lower()


# --------------------------------------------------------------------------
# versions
# --------------------------------------------------------------------------
def test_version_shape_is_validated():
    assert release.validate_version(NEXT) == NEXT
    assert release.validate_version("0.1.0") == "0.1.0"
    assert release.validate_version("0.3.0-beta.4") == "0.3.0-beta.4"
    for bad in ("v0.1.0", "1.2", "0.1.0-alpha", "0.1.0-alpha.0", "1.2.3.4", "", "latest",
                "0.1.0-alpha.x", "0.1.0-rc", "01.0.0", " 0.1.0"):
        with pytest.raises(release.ReleaseError, match="invalid version"):
            release.validate_version(bad)


def test_the_new_version_must_be_newer_than_version():
    assert release.is_newer("0.4.0-alpha.10", "0.4.0-alpha.9")
    assert release.is_newer("0.4.0", "0.4.0-alpha.9")
    assert release.is_newer("0.4.0-beta.1", "0.4.0-alpha.9")
    assert release.is_newer("0.5.0-alpha.1", "0.4.0-alpha.9")
    assert not release.is_newer("0.4.0-alpha.9", "0.4.0-alpha.9")
    assert not release.is_newer("0.4.0-alpha.2", "0.4.0-alpha.9")
    assert not release.is_newer("0.4.0-alpha.9", "0.4.0")
    assert not release.is_newer("0.3.0-alpha.20", "0.4.0-alpha.9")


def test_the_demo_version_moves_to_the_next_alpha():
    assert release.next_alpha("0.4.0-alpha.10") == "0.4.0-alpha.11"
    assert release.next_alpha("0.4.0-alpha.9") == "0.4.0-alpha.10"
    assert release.next_alpha("0.4.0-beta.3") == "0.4.0-beta.3"
    assert release.next_alpha("0.4.0") == "0.4.0"


# --------------------------------------------------------------------------
# edits
# --------------------------------------------------------------------------
def test_init_bump_rewrites_only_the_version_literal():
    new = release.bump_init(INIT_TEXT, NEXT)
    assert 'VERSION = "0.4.0-alpha.10"' in new
    assert new.count("0.4.0-alpha.10") == 1
    assert 'PORTABLE_NAME = "scrinium_x86_64_portable"' in new
    assert 'REPO = "JustinCaseCoding/scrinium"' in new
    with pytest.raises(release.ReleaseError, match="already says"):
        release.bump_init('VERSION = "0.4.0-alpha.10"\n', NEXT)
    with pytest.raises(release.ReleaseError, match="no VERSION line"):
        release.bump_init("X = 1\n", NEXT)


def test_capture_bump_moves_version_and_the_demo_new_version():
    new = release.bump_capture(CAPTURE_TEXT, NEXT)
    assert "const VERSION = '0.4.0-alpha.10';" in new
    assert "const NEW_VERSION = '0.4.0-alpha.11';" in new
    assert "const WIDTH = 1280;" in new
    assert new.count("0.4.0-alpha.11") == 1
    with pytest.raises(release.ReleaseError, match="capture_screenshots"):
        release.bump_capture("const X = 1;\n", NEXT)


def test_readme_links_move_and_history_lines_stay():
    new, count = release.retarget_links(README_TEXT, CURRENT, NEXT)
    assert count == 3
    assert "releases/download/v0.4.0-alpha.10/install.sh" in new
    assert "v0.4.0-alpha.10` pins one" in new
    assert "Windows: `v0.4.0-alpha.10` carries" in new
    assert "v0.1.0-alpha.2" in new and "v0.0.3-beta.1" in new
    assert "v0.4.0-alpha.9" not in new


def test_docs_links_move_published_line_and_examples():
    new, count = release.retarget_links(DOCS_TEXT, CURRENT, NEXT)
    assert count == 3
    assert "releases/download/v0.4.0-alpha.10/install.sh" in new
    assert "`sh install.sh --release v0.4.0-alpha.10` takes that release" in new
    assert "Windows: `v0.4.0-alpha.10` carries" in new
    assert "Scrinium **0.4.0-alpha.9** is published" in new


def test_retarget_reports_no_change_when_the_old_tag_is_absent():
    new, count = release.retarget_links(README_TEXT, "9.9.9-alpha.1", NEXT)
    assert count == 0
    assert new == README_TEXT


# --------------------------------------------------------------------------
# fixtures for a fake checkout
# --------------------------------------------------------------------------
@pytest.fixture()
def checkout(tmp_path):
    repo = tmp_path / "scrinium"
    (repo / "scrinium").mkdir(parents=True)
    (repo / "scripts").mkdir()
    (repo / ".git").mkdir()
    (repo / ".venv" / "bin").mkdir(parents=True)
    (repo / ".venv" / "bin" / "python").write_text("#!/bin/sh\n", encoding="utf-8")
    (repo / "scrinium" / "__init__.py").write_text(INIT_TEXT, encoding="utf-8")
    (repo / "scripts" / "capture_screenshots.mjs").write_text(CAPTURE_TEXT, encoding="utf-8")
    (repo / "README.md").write_text(README_TEXT, encoding="utf-8")
    docs = tmp_path / "SCR_docs"
    docs.mkdir()
    (docs / "README.md").write_text(DOCS_TEXT, encoding="utf-8")
    return repo, docs


def make_runner(calls, *, branch="main", status="", head="a" * 40, remote="a" * 40,
                git_outputs=None, gh_outputs=None, fail_on=None):
    """A fake subprocess.run that records every call and answers from tables."""
    git_outputs = git_outputs or {}
    gh_outputs = gh_outputs or {}

    def runner(cmd, cwd=None, check=True, env=None):
        calls.append(list(cmd))
        key = " ".join(cmd[:3])
        if fail_on and fail_on in key:
            return subprocess.CompletedProcess(cmd, 1, "", f"boom: {key}")
        out = ""
        if cmd[0] == "git":
            args = cmd[1:]
            if args[:2] == ["rev-parse", "--abbrev-ref"]:
                out = branch
            elif args[0] == "status":
                out = status
            elif args[:2] == ["rev-parse", "HEAD"]:
                out = head
            elif args[0] == "ls-remote":
                out = f"{remote}\trefs/heads/main" if remote else ""
            for pattern, value in git_outputs.items():
                if pattern in " ".join(args):
                    out = value
        elif cmd[0] == "gh":
            joined = " ".join(cmd[1:])
            for pattern, value in gh_outputs.items():
                if pattern in joined:
                    out = value
        return subprocess.CompletedProcess(cmd, 0, out, "")

    return runner


# --------------------------------------------------------------------------
# preconditions
# --------------------------------------------------------------------------
def _checkout_dir(monkeypatch, tmp_path):
    (tmp_path / ".git").mkdir()
    return str(tmp_path)


def test_a_dirty_tree_is_refused(monkeypatch, tmp_path):
    calls = []
    repo = _checkout_dir(monkeypatch, tmp_path)
    monkeypatch.setattr(release, "run", make_runner(calls, status=" M README.md"))
    with pytest.raises(release.ReleaseError, match="not clean"):
        release.check_tree(repo)


def test_an_untracked_local_venv_is_tolerated(monkeypatch, tmp_path):
    calls = []
    repo = _checkout_dir(monkeypatch, tmp_path)
    monkeypatch.setattr(release, "run",
                        make_runner(calls, status="?? .venv-linux/"))
    assert release.check_tree(repo) == "a" * 40


def test_a_wrong_branch_is_refused(monkeypatch, tmp_path):
    calls = []
    repo = _checkout_dir(monkeypatch, tmp_path)
    monkeypatch.setattr(release, "run", make_runner(calls, branch="issue-7"))
    with pytest.raises(release.ReleaseError, match="switch to main"):
        release.check_tree(repo)


def test_a_local_main_ahead_of_origin_is_refused(monkeypatch, tmp_path):
    calls = []
    repo = _checkout_dir(monkeypatch, tmp_path)
    monkeypatch.setattr(release, "run", make_runner(calls, head="a" * 40, remote="b" * 40))
    with pytest.raises(release.ReleaseError, match="not at origin/main"):
        release.check_tree(repo)


def test_a_missing_origin_main_is_refused(monkeypatch, tmp_path):
    calls = []
    repo = _checkout_dir(monkeypatch, tmp_path)
    monkeypatch.setattr(release, "run", make_runner(calls, remote=""))
    with pytest.raises(release.ReleaseError, match="origin/main not found"):
        release.check_tree(repo)


def test_a_non_checkout_is_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(release, "run", make_runner([]))
    with pytest.raises(release.ReleaseError, match="not a git checkout"):
        release.check_tree(str(tmp_path))


def test_an_existing_tag_is_refused(monkeypatch):
    calls = []
    monkeypatch.setattr(release, "run",
                        make_runner(calls, git_outputs={"tag --list": "v0.4.0-alpha.10"}))
    with pytest.raises(release.ReleaseError, match="already exists locally"):
        release.check_tag_free("/x", "v0.4.0-alpha.10")
    calls = []
    monkeypatch.setattr(release, "run", make_runner(
        calls, git_outputs={"ls-remote --tags": f"{'c' * 40}\trefs/tags/v0.4.0-alpha.10"}))
    with pytest.raises(release.ReleaseError, match="already exists on origin"):
        release.check_tag_free("/x", "v0.4.0-alpha.10")


# --------------------------------------------------------------------------
# plan and dry run
# --------------------------------------------------------------------------
def plan_runner(calls, **kwargs):
    return make_runner(
        calls,
        git_outputs={"tag --list": "", "ls-remote --tags": ""},
        **kwargs,
    )


def test_dry_run_prints_the_plan_and_changes_nothing(checkout, monkeypatch, capsys):
    repo, docs = checkout
    before = {p: p.read_text(encoding="utf-8") for p in
              [repo / "scrinium" / "__init__.py", repo / "scripts" / "capture_screenshots.mjs",
               repo / "README.md", docs / "README.md"]}
    calls = []
    monkeypatch.setattr(release, "run", plan_runner(calls))
    code = release.main([NEXT, "--dry-run", "--repo-dir", str(repo),
                         "--docs-dir", str(docs)])
    out = capsys.readouterr().out
    assert code == 0
    assert "planned edits:" in out and "planned actions:" in out
    assert '+ VERSION = "0.4.0-alpha.10"' in out
    assert "+ const NEW_VERSION = '0.4.0-alpha.11';" in out
    assert "releases/download/v0.4.0-alpha.10/install.sh" in out
    assert "git push origin main" in out
    assert f'git tag -a v{NEXT} -m "Scrinium v{NEXT}"' in out
    assert "gh release view" in out and "install.sh, SHA256SUMS.txt" in out
    # no file was rewritten and no mutating git or gh command ran
    for path, text in before.items():
        assert path.read_text(encoding="utf-8") == text
    flat = [" ".join(call) for call in calls]
    assert not any(word in line for line in flat
                   for word in (" commit ", " push ", " tag -a", "gh release",
                                "gh run", "pytest"))
    assert not any(call[0] == "gh" for call in calls)


def test_dry_run_with_notes_lists_the_release_edit(checkout, monkeypatch, capsys):
    repo, docs = checkout
    notes = repo.parent / "notes.md"
    notes.write_text("Scrinium v0.4.0-alpha.10\n", encoding="utf-8")
    monkeypatch.setattr(release, "run", plan_runner([]))
    code = release.main([NEXT, "--dry-run", "--repo-dir", str(repo),
                         "--docs-dir", str(docs), "--notes", str(notes)])
    out = capsys.readouterr().out
    assert code == 0
    assert f"gh release edit v{NEXT} --notes-file {notes} --prerelease" in out


def test_a_missing_notes_file_exits_two(checkout, monkeypatch, capsys):
    repo, docs = checkout
    monkeypatch.setattr(release, "run", plan_runner([]))
    code = release.main([NEXT, "--dry-run", "--repo-dir", str(repo),
                         "--docs-dir", str(docs), "--notes", str(repo / "nope.md")])
    assert code == 2
    assert "notes file not found" in capsys.readouterr().err


def test_an_older_version_exits_nonzero(checkout, monkeypatch, capsys):
    repo, docs = checkout
    monkeypatch.setattr(release, "run", plan_runner([]))
    code = release.main(["0.4.0-alpha.8", "--dry-run", "--repo-dir", str(repo),
                         "--docs-dir", str(docs)])
    assert code == 1
    assert "not newer than the current VERSION" in capsys.readouterr().err


def test_a_malformed_version_exits_nonzero(checkout, monkeypatch, capsys):
    repo, docs = checkout
    monkeypatch.setattr(release, "run", plan_runner([]))
    code = release.main(["v0.5.0", "--dry-run", "--repo-dir", str(repo),
                         "--docs-dir", str(docs)])
    assert code == 1
    assert "invalid version" in capsys.readouterr().err


def test_a_missing_docs_checkout_is_reported_not_fatal(checkout, monkeypatch, capsys):
    repo, docs = checkout
    monkeypatch.setattr(release, "run", plan_runner([]))
    code = release.main([NEXT, "--dry-run", "--repo-dir", str(repo),
                         "--docs-dir", str(repo.parent / "absent")])
    out = capsys.readouterr().out
    assert code == 0
    assert "not present, skipped" in out


def test_plan_splits_the_bump_and_docs_commits(checkout, monkeypatch):
    repo, docs = checkout
    monkeypatch.setattr(release, "run", plan_runner([]))
    plan = release.build_plan(NEXT, str(repo), str(docs))
    assert release.bump_paths(plan) == ["scrinium/__init__.py",
                                        "scripts/capture_screenshots.mjs"]
    assert release.docs_paths(plan) == ["README.md"]
    assert plan.docs_edit is not None
    assert plan.previous == CURRENT and plan.tag == f"v{NEXT}"


# --------------------------------------------------------------------------
# execution
# --------------------------------------------------------------------------
def release_gh(extra=None):
    """gh answers: main run, tag run, release view, asset API contents."""
    assets = [
        {"name": "install.sh", "size": 10, "url": "https://api.github.com/repos/x/y/releases/assets/1"},
        {"name": "SHA256SUMS.txt", "size": 99, "url": ""},
        {"name": "scrinium-0.4.0a10-py3-none-any.whl", "size": 20, "url": ""},
        {"name": "scrinium_x86_64_installer.exe", "size": 30, "url": ""},
        {"name": "scrinium_x86_64_portable.exe", "size": 40, "url": ""},
    ]
    answers = {
        "run list --workflow ci.yml --branch main":
            json.dumps([{"databaseId": 111, "headBranch": "main", "headSha": "a" * 40,
                         "event": "push", "workflowName": "ci.yml"}]),
        "run list --workflow ci.yml --limit":
            json.dumps([{"databaseId": 222, "headBranch": f"v{NEXT}", "headSha": "b" * 40,
                         "event": "push", "workflowName": "ci.yml"}]),
        "release view": json.dumps({"tagName": f"v{NEXT}", "isPrerelease": True,
                                    "isDraft": False, "assets": assets}),
    }
    if extra:
        answers.update(extra)
    return answers


def _release_runner(calls, *, sums_text="", watch_fail_on=None, assets=None):
    """Fake subprocess.run for a complete release run."""
    assets = assets if assets is not None else [
        {"name": "install.sh", "size": 10, "url": "https://api.github.com/repos/x/y/releases/assets/1"},
        {"name": "SHA256SUMS.txt", "size": 99, "url": "https://api.github.com/repos/x/y/releases/assets/2"},
        {"name": "scrinium-0.4.0a10-py3-none-any.whl", "size": 20,
         "url": "https://api.github.com/repos/x/y/releases/assets/3"},
        {"name": "scrinium_x86_64_installer.exe", "size": 30,
         "url": "https://api.github.com/repos/x/y/releases/assets/4"},
        {"name": "scrinium_x86_64_portable.exe", "size": 40,
         "url": "https://api.github.com/repos/x/y/releases/assets/5"},
    ]
    import base64

    def gh_answers(joined):
        if "run list" in joined and "--branch main" in joined:
            return json.dumps([{"databaseId": 111, "headBranch": "main", "headSha": "a" * 40,
                                "event": "push", "workflowName": "ci.yml"}])
        if "run list" in joined:
            return json.dumps([{"databaseId": 222, "headBranch": f"v{NEXT}", "headSha": "b" * 40,
                                "event": "push", "workflowName": "ci.yml"}])
        if "run watch" in joined:
            if watch_fail_on and watch_fail_on in joined:
                return None
            return ""
        if "release view" in joined:
            return json.dumps({"tagName": f"v{NEXT}", "isPrerelease": True,
                               "isDraft": False, "assets": assets})
        if joined.startswith("api "):
            return json.dumps({"content": base64.b64encode(sums_text.encode()).decode()})
        return ""

    def runner(cmd, cwd=None, check=True, env=None):
        calls.append(list(cmd))
        out = subprocess.CompletedProcess(cmd, 0, "", "")
        if cmd[0] == "gh":
            answer = gh_answers(" ".join(cmd[1:]))
            if answer is None:
                return subprocess.CompletedProcess(cmd, 1, "", "workflow failed")
            return subprocess.CompletedProcess(cmd, 0, answer, "")
        if cmd[0] == "git":
            args = cmd[1:]
            if args[:2] == ["rev-parse", "--abbrev-ref"]:
                return subprocess.CompletedProcess(cmd, 0, "main\n", "")
            if args[0] == "status":
                return subprocess.CompletedProcess(cmd, 0, "", "")
            if args[:2] == ["rev-parse", "HEAD"]:
                return subprocess.CompletedProcess(cmd, 0, "a" * 40 + "\n", "")
            if args[0] == "ls-remote":
                spec = args[-1]
                if "--tags" in args:
                    return subprocess.CompletedProcess(cmd, 0, "", "")
                if spec == "origin":
                    return subprocess.CompletedProcess(cmd, 0, "a" * 40 + "\trefs/heads/main\n", "")
                return subprocess.CompletedProcess(cmd, 0, "a" * 40 + f"\t{spec}\n", "")
            if args[:3] == ["tag", "--list", f"v{NEXT}"] or args[:2] == ["tag", "--list"]:
                return subprocess.CompletedProcess(cmd, 0, "", "")
            return out
        if cmd[0].replace("\\", "/").endswith("bin/python"):
            return subprocess.CompletedProcess(cmd, 0, "758 passed, 3 skipped in 1.0s\n", "")
        raise AssertionError(cmd)

    return runner


def test_full_run_makes_two_commits_then_tags_and_verifies(checkout, monkeypatch, capsys):
    repo, docs = checkout
    import base64
    import hashlib

    digest = hashlib.sha256(b"payload").hexdigest()
    sums = "\n".join(f"{digest}  {name}" for name in
                     ("scrinium-0.4.0a10-py3-none-any.whl",
                      "scrinium_x86_64_installer.exe",
                      "scrinium_x86_64_portable.exe"))
    calls = []
    monkeypatch.setattr(release, "run", _release_runner(calls, sums_text=sums))
    real_bytes = release._asset_bytes

    def fake_bytes(repo_dir, asset):
        if asset.get("name") == "SHA256SUMS.txt":
            return real_bytes(repo_dir, asset)
        return b"payload"

    monkeypatch.setattr(release, "_asset_bytes", fake_bytes)
    code = release.main([NEXT, "--repo-dir", str(repo), "--docs-dir", str(docs)])
    captured = capsys.readouterr()
    out, err = captured.out, captured.err
    assert code == 0, err
    assert 'VERSION = "0.4.0-alpha.10"' in (repo / "scrinium" / "__init__.py").read_text(encoding="utf-8")
    assert "const NEW_VERSION = '0.4.0-alpha.11';" in (
        repo / "scripts" / "capture_screenshots.mjs").read_text(encoding="utf-8")
    assert f"releases/download/v{NEXT}/install.sh" in (repo / "README.md").read_text(encoding="utf-8")
    assert f"releases/download/v{NEXT}/install.sh" in (docs / "README.md").read_text(encoding="utf-8")

    flat = [" ".join(call) for call in calls]
    bump = flat.index("git commit -m release: bump version to " + NEXT + " -m "
                      "Set VERSION to " + NEXT + " and move the capture script demo versions along.")
    docs_commit = flat.index("git commit -m docs: point install links to " + NEXT + " -m "
                             "Move the README install links and pinned-release note to v" + NEXT + ".")
    assert flat[bump - 1] == "git add -- scrinium/__init__.py scripts/capture_screenshots.mjs"
    assert flat[docs_commit - 1] == "git add -- README.md"
    assert bump < docs_commit
    assert any(line.endswith("push origin main") for line in flat)
    assert f"git tag -a v{NEXT} -m Scrinium v{NEXT}" in flat
    assert any(line.endswith(f"push origin v{NEXT}") for line in flat)
    assert any("run watch 111 --exit-status" in line for line in flat)
    assert any("run watch 222 --exit-status" in line for line in flat)
    assert any(line.startswith("gh release view v" + NEXT) for line in flat)
    assert not any("release edit" in line for line in flat)
    assert "next-state facts" in out
    assert "758 passed" in out
    assert f"sha256 scrinium_x86_64_portable.exe: {digest}" in out
    assert "asset scrinium_x86_64_portable.exe: 40 bytes" in out


def test_failing_main_run_aborts_before_the_tag(checkout, monkeypatch, capsys):
    repo, docs = checkout
    calls = []
    monkeypatch.setattr(release, "run", _release_runner(calls, watch_fail_on="run watch 111"))
    code = release.main([NEXT, "--repo-dir", str(repo), "--docs-dir", str(docs)])
    err = capsys.readouterr().err
    assert code == 1
    assert "main run 111 failed" in err
    flat = [" ".join(call) for call in calls]
    assert not any("tag -a" in line for line in flat)
    assert not any("push origin v" in line for line in flat)


def test_failing_tag_run_aborts_before_the_release_check(checkout, monkeypatch, capsys):
    repo, docs = checkout
    calls = []
    monkeypatch.setattr(release, "run", _release_runner(calls, watch_fail_on="run watch 222"))
    code = release.main([NEXT, "--repo-dir", str(repo), "--docs-dir", str(docs)])
    err = capsys.readouterr().err
    assert code == 1
    assert "tag run 222 failed" in err
    assert not any("release view" in " ".join(call) for call in calls)


def test_failing_test_suite_aborts_before_push(checkout, monkeypatch, capsys):
    repo, docs = checkout
    calls = []
    inner = _release_runner(calls)

    def runner(cmd, cwd=None, check=True, env=None):
        if cmd[0].replace("\\", "/").endswith("bin/python"):
            calls.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 1, "1 failed, 757 passed\n", "traceback")
        return inner(cmd, cwd=cwd, check=check, env=env)

    monkeypatch.setattr(release, "run", runner)
    code = release.main([NEXT, "--repo-dir", str(repo), "--docs-dir", str(docs)])
    err = capsys.readouterr().err
    assert code == 1
    assert "test suite failed" in err
    assert not any("push" in " ".join(call) for call in calls)


def test_notes_are_applied_after_the_release_is_verified(checkout, monkeypatch, capsys):
    repo, docs = checkout
    notes = repo.parent / "notes.md"
    notes.write_text("Scrinium v0.4.0-alpha.10\n", encoding="utf-8")
    calls = []
    inner = _release_runner(calls)

    def runner(cmd, cwd=None, check=True, env=None):
        if cmd[0] == "gh" and cmd[1:3] == ["release", "edit"]:
            calls.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return inner(cmd, cwd=cwd, check=check, env=env)

    monkeypatch.setattr(release, "run", runner)
    monkeypatch.setattr(release, "_asset_bytes", lambda repo_dir, asset: b"payload")
    monkeypatch.setattr(release, "check_published_sums", lambda *a, **k: None)
    code = release.main([NEXT, "--repo-dir", str(repo), "--docs-dir", str(docs),
                         "--notes", str(notes)])
    assert code == 0
    flat = [" ".join(call) for call in calls]
    edit = next(i for i, line in enumerate(flat)
                if line.startswith("gh release edit"))
    assert flat[edit] == f"gh release edit v{NEXT} --notes-file {notes} --prerelease"
    assert edit > next(i for i, line in enumerate(flat) if "run watch 222" in line)


def test_notes_are_applied_after_the_release_is_verified(checkout, monkeypatch, capsys):
    repo, docs = checkout
    notes = repo.parent / "notes.md"
    notes.write_text("Scrinium v0.4.0-alpha.10\n", encoding="utf-8")
    calls = []

    def runner(cmd, cwd=None, check=True, env=None):
        calls.append(list(cmd))
        if cmd[0] == "gh":
            joined = " ".join(cmd[1:])
            if "release edit" in joined:
                return subprocess.CompletedProcess(cmd, 0, "", "")
            for pattern, value in release_gh().items():
                if pattern in joined:
                    return subprocess.CompletedProcess(cmd, 0, value, "")
        if cmd[0].replace("\\", "/").endswith(".venv/bin/python"):
            return subprocess.CompletedProcess(cmd, 0, "1 passed\n", "")
        return plan_runner(calls)(cmd, cwd=cwd, check=check, env=env)

    monkeypatch.setattr(release, "run", runner)
    monkeypatch.setattr(release, "check_published_sums", lambda *a, **k: None)
    # skip the asset download: run verify with sums disabled
    monkeypatch.setattr(release, "verify_release", lambda r, t, p, check_sums=True: p.facts.append(
        ("release", f"{t} is a pre-release")))
    code = release.main([NEXT, "--repo-dir", str(repo), "--docs-dir", str(docs),
                         "--notes", str(notes)])
    assert code == 0
    flat = [" ".join(call) for call in calls]
    edit = next(i for i, line in enumerate(flat) if "release edit" in line)
    assert flat[edit] == f"gh release edit v{NEXT} --notes-file {notes} --prerelease"
    assert edit > next(i for i, line in enumerate(flat) if "run watch 222" in line)


def test_a_missing_asset_fails_the_verification(monkeypatch, tmp_path):
    plan = release.Plan(version=NEXT, tag=f"v{NEXT}", previous=CURRENT,
                        repo_dir=str(tmp_path), docs_dir=str(tmp_path))
    assets = [{"name": "install.sh", "size": 1, "url": ""},
              {"name": "SHA256SUMS.txt", "size": 1, "url": ""}]
    monkeypatch.setattr(release, "gh", lambda repo_dir, *args, **kw: json.dumps(
        {"tagName": f"v{NEXT}", "isPrerelease": True, "isDraft": False, "assets": assets}))
    with pytest.raises(release.ReleaseError, match="missing assets"):
        release.verify_release(str(tmp_path), f"v{NEXT}", plan, check_sums=False)


def test_a_draft_release_fails_the_verification(monkeypatch, tmp_path):
    plan = release.Plan(version=NEXT, tag=f"v{NEXT}", previous=CURRENT,
                        repo_dir=str(tmp_path), docs_dir=str(tmp_path))
    monkeypatch.setattr(release, "gh", lambda repo_dir, *args, **kw: json.dumps(
        {"tagName": f"v{NEXT}", "isPrerelease": True, "isDraft": True, "assets": []}))
    with pytest.raises(release.ReleaseError, match="still a draft"):
        release.verify_release(str(tmp_path), f"v{NEXT}", plan, check_sums=False)


def test_a_checksum_mismatch_fails_the_verification(monkeypatch, tmp_path):
    plan = release.Plan(version=NEXT, tag=f"v{NEXT}", previous=CURRENT,
                        repo_dir=str(tmp_path), docs_dir=str(tmp_path))
    import hashlib

    sums = "0" * 64 + "  scrinium_x86_64_portable.exe\n"
    assets = [{"name": "install.sh", "size": 1, "url": ""},
              {"name": "SHA256SUMS.txt", "size": 1, "url": ""},
              {"name": "scrinium-0.4.0a10-py3-none-any.whl", "size": 1, "url": ""},
              {"name": "scrinium_x86_64_installer.exe", "size": 1, "url": ""},
              {"name": "scrinium_x86_64_portable.exe", "size": 1, "url": ""}]

    def fake_gh(repo_dir, *args, **kw):
        if args[0] == "release":
            return json.dumps({"tagName": f"v{NEXT}", "isPrerelease": True,
                               "isDraft": False, "assets": assets})
        return ""

    monkeypatch.setattr(release, "gh", fake_gh)
    monkeypatch.setattr(release, "_asset_bytes", lambda repo_dir, asset: sums.encode())
    with pytest.raises(release.ReleaseError, match="sha256 mismatch"):
        release.verify_release(str(tmp_path), f"v{NEXT}", plan)
    assert hashlib.sha256(b"payload").hexdigest() != "0" * 64


def test_the_script_is_runnable_as_a_file():
    result = subprocess.run([sys.executable, SCRIPT, "--help"], text=True,
                            capture_output=True)
    assert result.returncode == 0
    assert "--dry-run" in result.stdout
    assert "--notes" in result.stdout and "--docs-dir" in result.stdout
