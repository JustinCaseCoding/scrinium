"""The claude redesign contract for the modern window.

The layout puts the preview in the centre with the start action at the bottom,
keeps settings as a main-window view, uses design tokens instead of ``dark:``
classes, makes the catalogue one view with update state and retry, and gives
real empty states.
"""

from __future__ import annotations

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


MODERN_HTML = ("scrinium", "modern_ui", "window.html")
MODERN_JS = ("scrinium", "modern_ui", "window.js")


def test_the_modern_markup_uses_design_tokens_not_dark_classes():
    html = read(*MODERN_HTML)
    assert not re.search(r'(?<![-\w])dark:[^\s"]+', html), (
        "modern_ui/window.html still carries dark: utility classes")
    assert "bg-light-surface" in html
    assert "text-light-on-surface" in html


def test_the_preview_sits_in_the_centre_and_the_start_button_at_the_bottom():
    html = read(*MODERN_HTML)
    view = html[html.find('id="toolSelectedView"'):html.find('id="settingsView"')]
    hero = view.find('class="hero"')
    area = view.find('id="dynamicToolArea"')
    actions = view.find('class="stage-actions"')
    run = view.find('id="runToolBtn"')
    assert hero > 0 and area > hero, "the preview does not follow the tool header"
    assert actions > area, "the start action is not below the preview"
    assert run > actions, "the run button is not inside the bottom action bar"
    assert "flex-1 min-h-0" in view[area:area + 120], (
        "the preview area does not grow in the centre")
    assert ".stage-actions" in html


def test_settings_is_a_main_window_view_not_a_separate_window():
    html = read(*MODERN_HTML)
    js = read(*MODERN_JS)
    assert 'id="settingsView"' in html
    assert "settingsBtn" in html
    assert "VIEW = 'settings';" in js
    assert "API.open_settings()" not in js, (
        "the modern window opens settings in a second window")


def test_the_catalogue_is_one_view_with_update_state_and_retry():
    html = read(*MODERN_HTML)
    js = read(*MODERN_JS)
    assert 'id="catalogueView"' in html
    assert "settings.catalog_update" in js
    assert "settings.catalog_retry" in js
    assert "data-catalog-retry" in js
    assert "settings_catalog_update(entry.id)" in js
    from scrinium import texts

    keys = set(texts.all_keys())
    assert "settings.catalog_retry" in keys
    assert "settings.catalog_updated" in keys


def test_the_modern_window_has_real_empty_states():
    html = read(*MODERN_HTML)
    js = read(*MODERN_JS)
    assert 'id="emptyStateView"' in html
    assert "window.no_tools" in html
    assert "window.no_tools_hint" in html
    assert "settings.catalog_empty" in js
    assert "settings.catalog_error" in js
    assert "window.preview.error" in js
    assert "tui-error" in js


def test_the_run_button_lives_in_a_reachable_bottom_bar_for_less_motion():
    html = read(*MODERN_HTML)
    css = html[html.find("<style>"):html.find("</style>")]
    assert ".stage-actions { flex-shrink: 0;" in css
    assert "flex-wrap: wrap;" in css
