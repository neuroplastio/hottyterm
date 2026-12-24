#!/bin/sh
# Only on a probe-macos CI runner (parts=true): panes that are on the screen
# move with a motion stage (hotty's `parts`). scripts/probe/parts.py shows
# one step after another and waits at each for a capture of the window. The
# same program then reads the captures: which part of the terminal's cells,
# which header and which fill shows at each point, and how long a short move
# takes to land. It fails when a step is wrong.
#
#   scripts/probe-macos-parts.sh /Applications/hottyterm.app <out dir>
set -eu
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${RUNNER_OS:-}" = macOS ] || {
    echo 'Run through probe-macos.yml with parts=true, on its macOS runner.' >&2
    exit 1
}
APP="$1"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$2/parts"
OUT="$(cd "$2/parts" && pwd)"

python3 -m venv "$OUT/venv"
"$OUT/venv/bin/pip" -q install pyobjc-framework-Quartz

# A runner asks for less motion, and then every move is over at once.
echo "reduceMotion was $(defaults read com.apple.universalaccess reduceMotion 2>&1 | tail -1)"
defaults write com.apple.universalaccess reduceMotion -bool false

mkdir -p "$HOME/.config/ghostty"
cat > "$HOME/.config/ghostty/config" <<CFG
command = /usr/bin/python3 $HERE/scripts/probe/parts.py run $OUT
window-width = 60
window-height = 20
confirm-close-surface = false
quit-after-last-window-closed = true
CFG
"$APP/Contents/MacOS/ghostty" >"$OUT/app.log" 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null || true; rm -rf "$OUT/venv"' EXIT

# The app's largest on-screen window.
window() {
    "$OUT/venv/bin/python" -I - "$pid" <<'PY'
import sys
import Quartz
pid = int(sys.argv[1])
wins = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, Quartz.kCGNullWindowID)
mine = [w for w in wins if w.get("kCGWindowOwnerPID") == pid and w.get("kCGWindowLayer") == 0]
if not mine:
    sys.exit("no window for pid %d" % pid)
area = lambda w: w["kCGWindowBounds"]["Width"] * w["kCGWindowBounds"]["Height"]
print(max(mine, key=area)["kCGWindowNumber"])
PY
}

wid=""
n=0
while [ ! -f "$OUT/over" ] && [ "$n" -lt 1200 ]; do
    n=$((n + 1))
    for ready in "$OUT"/*.ready; do
        step="${ready%.ready}"
        if [ -f "$ready" ] && [ ! -f "$step.done" ]; then
            if [ -z "$wid" ]; then
                # The program runs, so this is the app that has started.
                open -a "$APP" || true
                sleep 2
                wid=$(window)
            fi
            screencapture -x -o -l "$wid" "$step.png"
            touch "$step.done"
        fi
    done
    sleep .05
done
[ -f "$OUT/over" ] || echo 'the program did not finish'
if [ -f "$OUT/failed" ]; then cat "$OUT/failed"; echo; fi
grep -iE 'hotty|error|panic' "$OUT/app.log" | tail -20 || true
/usr/bin/python3 "$HERE/scripts/probe/parts.py" check "$OUT"
