
from __future__ import annotations

import importlib.util
import os

LANGUAGES = ("de", "en")
FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sprache")

_aktuelle_sprache = "de"
_texte: dict = {}


def _lade(language: str) -> dict:
    global _texte
    path = os.path.join(FOLDER, f"{language}.py")
    if not os.path.isfile(path):
        return _texte
    try:
        spec = importlib.util.spec_from_file_location(f"_scrinium_{language}", path)
        if spec is None or spec.loader is None:
            return _texte
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
        texte = getattr(modul, "TEXTE", None)
        if isinstance(texte, dict):
            _texte = texte
    except Exception:
        pass
    return _texte


def set_language(language: str) -> str:
    global _aktuelle_sprache
    if language in LANGUAGES:
        _aktuelle_sprache = language
        _lade(language)
    return _aktuelle_sprache


def language() -> str:
    return _aktuelle_sprache


def languages() -> tuple:
    gefunden = []
    try:
        for datei in sorted(os.listdir(FOLDER)):
            if datei.endswith(".py") and not datei.startswith("_"):
                gefunden.append(datei[:-3])
    except OSError:
        pass
    return tuple(gefunden) or LANGUAGES


def sag(key: str, **platzhalter) -> str:
    if not _texte:
        _lade(_aktuelle_sprache)

    text = _texte.get(key)
    if text is None:
        for sprache_ in LANGUAGES:
            _lade(sprache_)
            if key in _texte:
                text = _texte[key]
                break
    if text is None:
        return key

    if platzhalter:
        try:
            return text.format(**platzhalter)
        except (KeyError, IndexError, ValueError):
            return text
    return text


def all_keys() -> list:
    return sorted(_texte)