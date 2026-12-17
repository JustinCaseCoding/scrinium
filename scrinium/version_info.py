"""Windows version resource text, written from the package version."""

from __future__ import annotations

import os

from . import APP_NAME, PORTABLE_NAME, VERSION

_FIELDS = (
    "CompanyName",
    "FileDescription",
    "FileVersion",
    "InternalName",
    "LegalCopyright",
    "OriginalFilename",
    "ProductName",
    "ProductVersion",
)

_TEXT = """VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={numbers},
    prodvers={numbers},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [
          {fields}
        ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def numbers(version: str = VERSION) -> tuple:
    """The four numbers windows expects; a pre-release suffix is dropped."""
    core = version.split("-", 1)[0]
    parts = [int(part) for part in core.split(".")]
    while len(parts) < 4:
        parts.append(0)
    if len(parts) > 4:
        raise ValueError(f"too many version parts: {version}")
    return tuple(parts)


def text(version: str = VERSION, exe: str = PORTABLE_NAME + ".exe") -> str:
    values = {
        "CompanyName": "JustinCaseCoding",
        "FileDescription": APP_NAME,
        "FileVersion": version,
        "InternalName": APP_NAME,
        "LegalCopyright": f"Copyright {APP_NAME}",
        "OriginalFilename": exe,
        "ProductName": APP_NAME,
        "ProductVersion": version,
    }
    fields = ",\n          ".join(
        f"StringStruct('{name}', '{values[name]}')" for name in _FIELDS
    )
    return _TEXT.format(numbers=numbers(version), fields=fields)


def write(path: str, version: str = VERSION,
          exe: str = PORTABLE_NAME + ".exe") -> str:
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text(version, exe))
    return path
