#!/bin/sh
# Run inside the offline verification stage, as the same unprivileged desktop user.
set -eu
test "$(id -u)" = 10001
if command -v python3 || command -v python; then
    echo 'This test requires a machine without Python on PATH.' >&2
    exit 1
fi
(cd /packages && sha256sum --check Reachly-*-linux-SHA256SUMS.txt)
mkdir -p "$HOME/checks" "$HOME/extracted"
tar -xzf /packages/Reachly-*-linux-x86_64.tar.gz -C "$HOME/extracted"
diff -qr /opt/reachly "$HOME/extracted/Reachly"
test -x /opt/reachly/Reachly
test -e /usr/share/applications/org.reachly.Reachly.desktop
test -s /usr/share/icons/hicolor/scalable/apps/org.reachly.Reachly.svg
test -s /opt/reachly/licenses/PyGObject.txt
test -s /opt/reachly/_internal/out/app/index.html
test -s /opt/reachly/_internal/libpython3.13.so.1.0
dpkg-query -W -f='${binary:Package} ${Version}\n' > "$HOME/checks/debian-packages.txt"
LD_LIBRARY_PATH=/opt/reachly/_internal find /opt/reachly/_internal -name '*.so*' -type f -exec ldd '{}' ';' > "$HOME/checks/dependencies.txt"
if grep 'not found' "$HOME/checks/dependencies.txt"; then
    echo 'Missing a native shared library.' >&2
    exit 1
fi

# Select an X11 software renderer only in this display-less build container.
export GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1 WEBKIT_DISABLE_COMPOSITING_MODE=1
export GSETTINGS_BACKEND=memory NO_AT_BRIDGE=1
export XDG_RUNTIME_DIR="$HOME/runtime" XDG_DATA_HOME="$HOME/data"
mkdir -m 0700 "$XDG_RUNTIME_DIR"

check_package() {
    label=$1
    executable=$2
    mkdir "$HOME/$label"
    cd "$HOME/$label"
    printf 'Starting %s under Xvfb\n' "$label"
    status=0
    timeout --kill-after=10s 85s dbus-run-session -- \
        xvfb-run -a -s "-screen 0 1440x1000x24 -nolisten tcp" \
        "$executable" --smoke-test || status=$?
    if test -f desktop-smoke.json; then
        cat desktop-smoke.json
        cp desktop-smoke.json "$HOME/checks/$label.json"
    fi
    if test "$status" -ne 0; then
        exit "$status"
    fi
    grep -q '"loaded": true' desktop-smoke.json
    grep -q '"demo": true' desktop-smoke.json
    grep -q '"exclusive_store": true' desktop-smoke.json
    grep -q '"saved": true' desktop-smoke.json
    grep -q '"evidence": true' desktop-smoke.json
    grep -Eq '"discovery_results": [1-9]' desktop-smoke.json
    test ! -e "$XDG_DATA_HOME/reachly/reachly.sqlite3"
}

check_package deb /opt/reachly/Reachly
check_package portable "$HOME/extracted/Reachly/Reachly"
