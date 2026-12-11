"""Auto-sort watcher: only finished, genuinely new files trigger a run."""

from __future__ import annotations

from types import SimpleNamespace

from scrinium import bridge


def snap(paare):
    """names plus the (size, mtime) map watcher.Snapshot builds."""
    sizes = {name: (1024, mtime) for name, mtime in paare}
    return SimpleNamespace(names=set(sizes), sizes=sizes)


def test_first_look_never_triggers():
    jetzt = snap([("neu.pdf", 100.0)])
    assert bridge.reife_dateien(jetzt, None, 30, 1000.0) == []


def test_finished_new_file_triggers():
    alt = snap([("alt.pdf", 100.0)])
    jetzt = snap([("alt.pdf", 100.0), ("neu.pdf", 900.0)])
    assert bridge.reife_dateien(jetzt, alt, 30, 1000.0) == ["neu.pdf"]


def test_file_still_growing_is_ignored():
    alt = snap([])
    jetzt = snap([("halb.part", 990.0)])
    assert bridge.reife_dateien(jetzt, alt, 30, 1000.0) == []


def test_known_file_is_not_reported_again():
    alt = snap([("alt.pdf", 100.0)])
    jetzt = snap([("alt.pdf", 100.0)])
    assert bridge.reife_dateien(jetzt, alt, 30, 5000.0) == []


def test_entry_without_size_info_is_skipped():
    jetzt = SimpleNamespace(names={"x.pdf"}, sizes={})
    alt = SimpleNamespace(names=set(), sizes={})
    assert bridge.reife_dateien(jetzt, alt, 1, 9999.0) == []


def test_result_is_sorted():
    alt = snap([])
    jetzt = snap([("b.pdf", 10.0), ("a.pdf", 10.0), ("c.pdf", 10.0)])
    assert bridge.reife_dateien(jetzt, alt, 1, 100.0) == ["a.pdf", "b.pdf", "c.pdf"]


def test_half_downloaded_file_never_counts():
    alt = snap([])
    jetzt = snap([("film.mp4.crdownload", 10.0), ("setup.exe.part", 10.0)])
    assert bridge.reife_dateien(jetzt, alt, 1, 100.0) == []
