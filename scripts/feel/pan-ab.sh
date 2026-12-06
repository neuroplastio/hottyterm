#!/usr/bin/env bash
# Run inside an isolated desktop environment under rx -l, with SWAY_ROOT
# naming a preinstalled private sway build. Repeat using the same binary and
# library, changing only HOTTY_FEEDBACK_LAYERS between rounds.
# PAN_DIAG=0 omits the app's periodically refreshed traffic overlay when
# measuring covered motion independently of ordinary document updates.
set -euo pipefail

if (( $# < 5 )); then
  echo 'usage: pan-ab.sh OUTPUT HOTTYTERM LIB_DIR HOTTY_DRAW SCENE [pan.py options]' >&2
  exit 2
fi
if [[ ${XDG_RUNTIME_DIR:-} != /tmp/* || ${XDG_CACHE_HOME:-} != /tmp/* ||
      -n ${WAYLAND_DISPLAY:-} || -n ${DISPLAY:-} ]]; then
  echo 'pan-ab.sh requires a new isolated runtime and cache in /tmp' >&2
  exit 2
fi
: "${SWAY_ROOT:?set SWAY_ROOT to the prepared sway build}"
here=$(cd "$(dirname "$0")" && pwd)
out=$(realpath -m "$1")
term=$(realpath "$2")
lib=$(realpath "$3")
draw=$(realpath "$4")
scene=$(realpath "$5")
shift 5
mkdir "$out"
sha256sum "$term" "$lib/libhotty_blitz.so" "$draw" "$scene" > "$out/inputs.sha256"
cp "$scene" "$out/scene.excalidraw"
export GDK_BACKEND=wayland GSK_RENDERER=gl HOTTY_GTK_LAYERS_GL=1 PYTHONDONTWRITEBYTECODE=1
export ADW_DISABLE_PORTAL=1 GTK_A11Y=none GSETTINGS_BACKEND=memory
render_devices=(/dev/dri/renderD*)
if [[ -c ${render_devices[0]} ]]; then
  export SWAY_RENDER_NODE="${SWAY_RENDER_NODE:-${render_devices[0]}}"
fi
printf 'GSK_RENDERER=%s\nHOTTY_GTK_LAYERS_GL=%s\nSWAY_RENDER_NODE=%s\n' \
  "$GSK_RENDERER" "$HOTTY_GTK_LAYERS_GL" "${SWAY_RENDER_NODE:-}" > "$out/render.env"
state="$XDG_CACHE_HOME/hotty/sway-feel"
pid=

stop_terminal() {
  if [[ -n "$pid" ]]; then
    if jobs -pr | grep -Fxq "$pid"; then
      kill -TERM "$pid"
    fi
    wait "$pid" || true
    pid=
  fi
}

cleanup() {
  stop_terminal
  "$here/sway.sh" stop > "$out/stop.log" 2>&1 || true
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
"$here/sway.sh" start 1 > "$out/sway.log"
export WAYLAND_DISPLAY
WAYLAND_DISPLAY=$(cat "$state/display")
ipc=$(cat "$state/ipc")

swaymsg() {
  LD_LIBRARY_PATH="$SWAY_ROOT/usr/lib" "$SWAY_ROOT/usr/bin/swaymsg" -s "$ipc" "$@"
}

swaymsg 'output HEADLESS-1 mode --custom 3440x1440@144Hz' > "$out/mode.json"
swaymsg -t get_outputs -r > "$out/output.json"
round=0
draw_opts=()
if [[ ${PAN_DIAG:-1} == 1 ]]; then draw_opts+=(-diag); fi
printf 'PAN_DIAG=%s\n' "${PAN_DIAG:-1}" >> "$out/render.env"
for variant in ${PAN_VARIANTS:-0 1 0 1}; do
  [[ "$variant" == 0 || "$variant" == 1 ]] || exit 2
  dir="$out/$round-$variant"
  mkdir "$dir" "$dir/trace"
  cp "$out/scene.excalidraw" "$dir/scene.excalidraw"
  program=("$draw" "${draw_opts[@]}" "$dir/scene.excalidraw")
  if [[ -n ${PAN_CAPTURE_DIR:-} ]]; then
    stream="$PAN_CAPTURE_DIR/$round-$variant"
    mkdir -m 700 "$stream"
    program=(script -q -e -f -E never -O "$stream/app.osc" -T "$stream/app.timing" -- "${program[@]}")
  fi
  HOTTY_TRACE="$dir/trace" HOTTY_FEEDBACK_LAYERS="$variant" LD_LIBRARY_PATH="$lib" \
    "$term" --gtk-single-instance=false --window-decoration=false --title=feedback-pan \
      -e "${program[@]}" > "$dir/terminal.log" 2>&1 &
  pid=$!
  HOTTY_TRACE="$dir/trace" python3 "$here/pan.py" "$@" > "$dir/pan.jsonl" 2> "$dir/probe.log"
  awk '/^VmHWM:/ { print $2 }' "/proc/$pid/status" > "$dir/peak-rss.txt"
  stop_terminal
  python3 "$here/pan.py" --summarize "$dir" > "$dir/summary.json"
  sha256sum --check "$out/inputs.sha256" > "$dir/inputs.check"
  round=$((round + 1))
done
