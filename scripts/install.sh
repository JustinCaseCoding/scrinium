#!/bin/sh
# Scrinium installer: a private python environment under $HOME, no sudo,
# no system packages, and one launcher in $HOME/.local/bin.
#
#   sh install.sh                    newest release wheel
#   sh install.sh --release TAG      one release, e.g. v0.1.0-alpha.2
#   sh install.sh scrinium-....whl   a wheel you already have
#   sh install.sh --uninstall        remove the environment and the launcher
#
# Nothing is pinned: the wheel is looked up in the github releases and the
# newest published one wins, pre-releases included - that is what the alpha
# ships as. Set GITHUB_TOKEN to lift the anonymous api rate limit.

set -eu

APP="scrinium"
REPO="JustinCaseCoding/scrinium"
TAG=""

DEST="${SCRINIUM_HOME:-$HOME/.local/share/scrinium}"
BIN="${SCRINIUM_BIN:-$HOME/.local/bin}"
LAUNCHER="$BIN/$APP"
ICON="$HOME/.local/share/icons/hicolor/256x256/apps/$APP.png"
ENTRY="$HOME/.local/share/applications/$APP.desktop"

say() { printf '%s\n' "$*"; }
die() { printf '%s: %s\n' "$APP" "$*" >&2; exit 1; }

remove_all() {
    if [ -f "$LAUNCHER" ]; then
        rm -f "$LAUNCHER" && say "removed $LAUNCHER"
    fi
    if [ -f "$ENTRY" ]; then
        rm -f "$ENTRY" && say "removed $ENTRY"
    fi
    if [ -f "$ICON" ]; then
        rm -f "$ICON" && say "removed $ICON"
    fi
    if [ -d "$DEST" ]; then
        rm -rf "$DEST" && say "removed $DEST"
    fi
}

find_python() {
    for candidate in /usr/bin/python3 python3 python; do
        if command -v "$candidate" >/dev/null 2>&1; then
            if "$candidate" -c 'import venv, ensurepip' >/dev/null 2>&1; then
                printf '%s' "$candidate"
                return 0
            fi
        fi
    done
    return 1
}

case "${1:-}" in
    --uninstall|uninstall|remove)
        remove_all
        say "$APP is gone."
        exit 0
        ;;
    --help|-h|help)
        say "usage: sh install.sh [WHEEL] [--release TAG] | --uninstall"
        exit 0
        ;;
    --release)
        [ $# -ge 2 ] || die "--release needs a tag, e.g. --release v0.1.0-alpha.2"
        TAG="$2"
        shift 2
        ;;
    *) TAG="${SCRINIUM_RELEASE:-}" ;;
esac

PY="$(find_python)" || die "no python with venv support found (install python3)"

# prints three lines: tag, asset name, download url
resolve() {
    "$PY" - "$REPO" "$TAG" <<'PY'
import json, os, sys, urllib.error, urllib.request

repo, tag = sys.argv[1], sys.argv[2]
base = f"https://api.github.com/repos/{repo}/releases"
url = f"{base}/tags/{tag}" if tag else base
req = urllib.request.Request(url, headers={
    "Accept": "application/vnd.github+json",
    "User-Agent": "scrinium-installer",
})
token = os.environ.get("GITHUB_TOKEN")
if token:
    req.add_header("Authorization", f"Bearer {token}")

try:
    data = json.load(urllib.request.urlopen(req, timeout=30))
except urllib.error.HTTPError as exc:
    sys.exit(f"github answered {exc.code} for {url}")
except urllib.error.URLError as exc:
    sys.exit(f"could not reach github: {exc.reason}")

releases = data if isinstance(data, list) else [data]
for release in releases:
    if release.get("draft"):
        continue
    for asset in release.get("assets", []):
        if asset["name"].endswith(".whl"):
            print(release["tag_name"])
            print(asset["name"])
            print(asset["browser_download_url"])
            raise SystemExit(0)
sys.exit("that release carries no wheel")
PY
}

download() {
    "$PY" - "$1" "$2" <<'PY'
import os, sys, urllib.request

url, target = sys.argv[1], sys.argv[2]
req = urllib.request.Request(url, headers={
    "Accept": "application/octet-stream",
    "User-Agent": "scrinium-installer",
})
token = os.environ.get("GITHUB_TOKEN")
if token:
    req.add_header("Authorization", f"Bearer {token}")
part = target + ".part"
with urllib.request.urlopen(req, timeout=60) as src, open(part, "wb") as out:
    while True:
        chunk = src.read(1 << 16)
        if not chunk:
            break
        out.write(chunk)
os.replace(part, target)
PY
}

say "python:  $PY"
say "target:  $DEST"

VENV_FLAGS=""
case "$(uname -s)" in
    Linux) VENV_FLAGS="--system-site-packages" ;;
esac

if [ ! -x "$DEST/venv/bin/python" ]; then
    mkdir -p "$DEST"
    "$PY" -m venv $VENV_FLAGS "$DEST/venv" \
        || die "could not create the environment in $DEST"
fi

if [ "$(uname -s)" = Linux ] && ! "$DEST/venv/bin/python" -c "import gi" >/dev/null 2>&1; then
    say "warning: PyGObject is missing - 'scrinium window' needs it (install python3-gobject)"
fi

WHEEL="${1:-}"
if [ -z "$WHEEL" ]; then
    CACHE="$DEST/cache"
    mkdir -p "$CACHE"
    RESOLVED="$(resolve)" || die "could not resolve a release"
    RELEASE="$(printf '%s\n' "$RESOLVED" | sed -n 1p)"
    ASSET="$(printf '%s\n' "$RESOLVED" | sed -n 2p)"
    URL="$(printf '%s\n' "$RESOLVED" | sed -n 3p)"
    [ -n "$ASSET" ] || die "could not resolve a release"
    say "release: $RELEASE"
    WHEEL="$CACHE/$ASSET"
    if [ ! -s "$WHEEL" ] || [ "${SCRINIUM_REFRESH:-}" = "1" ]; then
        say "downloading $ASSET"
        download "$URL" "$WHEEL" || die "download failed: $URL"
    fi
fi

[ -f "$WHEEL" ] || die "no such wheel: $WHEEL"
case "$WHEEL" in
    *.whl) ;;
    *) die "not a wheel: $WHEEL" ;;
esac

say "installing $(basename "$WHEEL")"
"$DEST/venv/bin/python" -m pip install --disable-pip-version-check --quiet \
    --force-reinstall "$WHEEL" || die "pip install failed"

mkdir -p "$BIN"
# a symlink to an older launcher would be written through, not replaced
rm -f "$LAUNCHER"
cat > "$LAUNCHER" <<EOF
#!/bin/sh
exec "$DEST/venv/bin/python" -m scrinium "\$@"
EOF
chmod +x "$LAUNCHER"

PNG="$("$DEST/venv/bin/python" -c 'import os, scrinium
print(os.path.join(os.path.dirname(scrinium.__file__), "scrinium.png"))' 2>/dev/null || true)"
if [ -n "$PNG" ] && [ -f "$PNG" ]; then
    mkdir -p "$(dirname "$ICON")"
    cp -f "$PNG" "$ICON"
else
    say "note: no icon shipped with this wheel - the desktop entry stays iconless"
    ICON=""
fi

mkdir -p "$(dirname "$ENTRY")"
{
    printf '%s\n' "[Desktop Entry]"
    printf '%s\n' "Type=Application"
    printf '%s\n' "Name=Scrinium"
    printf '%s\n' "Comment=One host for small tools."
    printf '%s\n' "Exec=$LAUNCHER window"
    if [ -n "$ICON" ]; then printf '%s\n' "Icon=$APP"; fi
    printf '%s\n' "Terminal=false"
    printf '%s\n' "Categories=Utility;"
    printf '%s\n' "StartupWMClass=$APP"
} > "$ENTRY"
say "desktop:  $ENTRY"

say ""
say "done.  $LAUNCHER"
"$DEST/venv/bin/python" -m scrinium --version 2>/dev/null || true
say ""
say "next:  $APP help"
say "       $APP window      opens the window"
say "       sh install.sh --uninstall   removes it again"
case ":$PATH:" in
    *":$BIN:"*) ;;
    *) say ""
       say "note: $BIN is not on your PATH yet - add it, or call $LAUNCHER" ;;
esac
