# Cutting a release

`scripts/release.py` walks a release from the version bump to the published
assets in one command. It uses only the standard library (Python 3.10+) and
drives `git` and the `gh` CLI; nothing else is needed.

```console
$ python scripts/release.py 0.4.0-alpha.10 --dry-run
$ python scripts/release.py 0.4.0-alpha.10 --notes release-notes.md
```

## Flags

| Flag | Meaning |
|---|---|
| `version` | new version, `MAJOR.MINOR.PATCH` or `MAJOR.MINOR.PATCH-alpha.N` (`beta`, `rc`), no leading `v` |
| `--dry-run` | print the planned edits and commands; change no file and run no mutating `gh` call |
| `--notes FILE` | release notes file applied with `gh release edit` after publishing |
| `--repo-dir DIR` | the scrinium checkout (default: the checkout holding the script) |
| `--docs-dir DIR` | optional `SCR_docs` checkout; its `README.md` links are moved to the new tag and left uncommitted |

## What it does

1. Refuses anything but a clean working tree on `main` whose `HEAD` equals
   `origin/main`, a malformed version, a version that is not newer than
   `VERSION`, or a tag that already exists locally or on `origin`.
2. Bumps `VERSION` in `scrinium/__init__.py` and `VERSION` / `NEW_VERSION` in
   `scripts/capture_screenshots.mjs` (the demo version becomes the next alpha
   counter), committed as `release: bump version to <version>`.
3. Moves the install/release links in `README.md` (and the optional docs
   `README.md`) from the previous tag to the new one, committed as
   `docs: point install links to <version>`. Historical mentions of older tags
   stay untouched.
4. Re-runs the full suite with the checkout's venv python (`.venv` or
   `.venv-linux`).
5. Pushes `main`, finds the `ci.yml` run for that commit, and watches it with
   `gh run watch --exit-status`; a failing run aborts before any tag.
6. Creates the annotated tag `v<version>`, pushes it, waits for the tag run.
7. Verifies the release carries `install.sh`, `SHA256SUMS.txt`, a `.whl`,
   `scrinium_x86_64_installer.exe` and `scrinium_x86_64_portable.exe`, and
   checks every file in `SHA256SUMS.txt` against the published asset.
8. Applies `--notes` through `gh release edit <tag> --notes-file <file>
   --prerelease`.
9. Prints the next-state facts for `PROJECT.md` / `INDEX.md`: base and bump
   commits, test summary, CI run ids, tag, release state, asset sizes and
   sha256 sums.

Exit code `0` on success, `1` on a failed precondition or remote step, `2` on
a missing notes file. Every failure names what to fix.

## Notes

- `--dry-run` still calls read-only `git` (`status`, `fetch`, `ls-remote`) so
  the precondition checks are real; it makes no network call to GitHub and runs
  no `git commit`, `git push`, `git tag` or `gh` command.
- The `SCR_docs` checkout is never committed or pushed by this script; the
  links are moved on disk and reported, so the docs repo keeps its own commit
  rhythm.
- `--docs-dir` defaults to a sibling `SCR_docs` folder next to the checkout.
