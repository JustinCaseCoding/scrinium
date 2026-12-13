"""Standalone page for the case that the web view is missing on Windows.

The words come from the language tables, only the CSS lives here.
"""

from __future__ import annotations

from . import i18n

_STYLE = """
  body { font-family: system-ui, "Segoe UI", "Cantarell", "Noto Sans",
         sans-serif; background: #141218;
         color: #e6e1e5; display: grid; place-items: center; height: 100vh;
         margin: 0; padding: 2rem; box-sizing: border-box; }
  .card { max-width: 620px; text-align: center; }
  h1 { font-size: 30px; margin: 0 0 1rem; }
  p { font-size: 18px; line-height: 1.6; color: #cac4d0; margin: 0 0 1rem; }
  code { background: #2b2930; padding: .3rem .6rem; border-radius: 6px;
         font-size: 16px; color: #a8c7fa; }
  .small { font-size: 15px; color: #938f99; margin-top: 1.5rem; }
"""


def build(lang: str) -> str:
    tr = i18n.T(lang)
    return (
        '<!DOCTYPE html><html lang="%s"><head><meta charset="utf-8">\n'
        "<title>Scrinium</title>\n<style>%s</style></head><body>"
        '<div class="card">\n  <h1>%s</h1>\n  <p>%s</p>\n  <p>%s</p>\n'
        '  <p class="small">%s<br>\n     <code>scrinium commands</code></p>\n'
        "</div></body></html>"
    ) % (lang, _STYLE, tr("errorpage.title"), tr("errorpage.body1"),
         tr("errorpage.body2"), tr("errorpage.hint"))
