"""Auto-sort watcher: only finished, genuinely new files trigger a run."""

from __future__ import annotations

from types import SimpleNamespace

from scrinium import bridge


def snap(rows):
    """names plus the (size, mtime) map watcher.Snapshot builds."""
    sizes = {name: (1024, mtime) for name, mtime in rows}
    return SimpleNamespace(names=set(sizes), sizes=sizes)


def test_first_look_never_triggers():
    new = snap([("neu.pdf", 100.0)])
    assert bridge.ready_files(new, None, 30, 1000.0) == []


def test_finished_new_file_triggers():
    old = snap([("alt.pdf", 100.0)])
    new = snap([("alt.pdf", 100.0), ("neu.pdf", 900.0)])
    assert bridge.ready_files(new, old, 30, 1000.0) == ["neu.pdf"]


def test_file_still_growing_is_ignored():
    old = snap([])
    new = snap([("halb.part", 990.0)])
    assert bridge.ready_files(new, old, 30, 1000.0) == []


def test_known_file_is_not_reported_again():
    old = snap([("alt.pdf", 100.0)])
    new = snap([("alt.pdf", 100.0)])
    assert bridge.ready_files(new, old, 30, 5000.0) == []


def test_entry_without_size_info_is_skipped():
    new = SimpleNamespace(names={"x.pdf"}, sizes={})
    old = SimpleNamespace(names=set(), sizes={})
    assert bridge.ready_files(new, old, 1, 9999.0) == []


def test_result_is_sorted():
    old = snap([])
    new = snap([("b.pdf", 10.0), ("a.pdf", 10.0), ("c.pdf", 10.0)])
    assert bridge.ready_files(new, old, 1, 100.0) == ["a.pdf", "b.pdf", "c.pdf"]


def test_half_downloaded_file_never_counts():
    old = snap([])
    new = snap([("film.mp4.crdownload", 10.0), ("setup.exe.part", 10.0)])
    assert bridge.ready_files(new, old, 1, 100.0) == []
