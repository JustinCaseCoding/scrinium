"""`scrinium tools`, the folders owned by scrinium itself."""

from __future__ import annotations

import json
import os
from . import parsers
from .. import package

from .catalog_cmd import catalog_main
from ..i18n import t
from .output import err_out, out
from .shared import _own_version



def tools_main(argv: list[str]) -> int:
    """Old name for catalog, kept so scripts do not break."""
    if argv and argv[0] in ("remove", "enable", "disable", "install"):
        rename = {"remove": "uninstall"}
        return catalog_main([rename.get(argv[0], argv[0])] + list(argv[1:]))
    if argv and argv[0] == "pack":
        p = parsers.parser(prog="scrinium tools pack")
        p.add_argument("folder")
        p.add_argument("--out")
        p.add_argument("--version")
        p.add_argument("--json", action="store_true", dest="as_json")
        args = p.parse_args(argv[1:])
        source = os.path.abspath(os.path.expanduser(args.folder))
        if not os.path.isdir(source):
            err_out(t("console.no_such_folder", path=source))
            return 2
        name = os.path.basename(source.rstrip(os.sep)).lstrip("_")
        target_file = args.out or os.path.join(os.getcwd(), f"{name}.tool")
        written = package.pack(source, target_file,
                               args.version or _own_version(source))
        ok, message, manifest = package.check(written)
        if not ok:
            err_out(t("console.broken_package", message=message))
            return 1
        if args.as_json:
            out(json.dumps({"path": written, "manifest": manifest},
                           indent=2, ensure_ascii=False))
        else:
            out(t("console.packed", id=manifest.get("id"),
                  version=manifest.get("version"), path=written))
        return 0
    if not argv or argv[0] == "list":
        return catalog_main(["list"] + list(argv[1:]))
    err_out(t("console.tools_use_catalog", name=argv[0]))
    return 2
