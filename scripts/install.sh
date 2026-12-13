#!/bin/sh
# Scrinium installer: a private python environment under $HOME, no sudo,
# no system packages, and one launcher in $HOME/.local/bin.
#
#   sh install.sh                    newest pinned wheel from the release
#   sh install.sh scrinium-....whl   a wheel you already have
#   sh install.sh --uninstall        remove the environment and the launcher
#
# Written for the alpha: the wheel version is pinned below on purpose.

set -eu

APP="scrinium"
VERSION="0.1.0a1"
ASSET="scrinium-$VERSION-py3-none-any.whl"
URL="https://github.com/JustinCaseCoding/scrinium/releases/download/v0.1.0-alpha.1/$ASSET"

DEST="${SCRINIUM_HOME:-$HOME/.local/share/scrinium}"
BIN="${SCRINIUM_BIN:-$HOME/.local/bin}"
LAUNCHER="$BIN/$APP"

say() { printf '%s\n' "$*"; }
die() { printf '%s: %s\n' "$APP" "$*" >&2; exit 1; }

remove_all() {
    if [ -f "$LAUNCHER" ]; then
        rm -f "$LAUNCHER" && say "removed $LAUNCHER"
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
        say "usage: sh install.sh [WHEEL] | --uninstall"
        exit 0
        ;;
esac

PY="$(find_python)" || die "no python with venv support found (install python3)"

say "python:  $PY"
say "target:  $DEST"

if [ ! -x "$DEST/venv/bin/python" ]; then
    mkdir -p "$DEST"
    "$PY" -m venv "$DEST/venv" || die "could not create the environment in $DEST"
fi

WHEEL="${1:-}"
if [ -z "$WHEEL" ]; then
    CACHE="$DEST/cache"
    mkdir -p "$CACHE"
    WHEEL="$CACHE/$ASSET"
    if [ ! -s "$WHEEL" ]; then
        say "downloading $ASSET"
        if command -v curl >/dev/null 2>&1; then
            curl -fsSL "$URL" -o "$WHEEL" || die "download failed: $URL"
        elif command -v wget >/dev/null 2>&1; then
            wget -q "$URL" -O "$WHEEL" || die "download failed: $URL"
        else
            die "neither curl nor wget found"
        fi
    fi
fi

[ -f "$WHEEL" ] || die "no such wheel: $WHEEL"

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
