#!/usr/bin/env bash
# Run with rx -l inside a private runtime and cache. No active display is reused.
# ANSWER_RECTANGULAR_TOOLBAR=1 runs the control without rounded toolbar corners.
# ANSWER_OVERLAY=1 updates the translucent toolbar during the held pan.
set -euo pipefail

if (( $# != 3 )); then
  echo 'usage: answer-barrier.sh OUTPUT HOTTYTERM LIB_DIR' >&2
  exit 2
fi
if [[ ${XDG_RUNTIME_DIR:-} != /tmp/* || ${XDG_CACHE_HOME:-} != /tmp/* ||
      -n ${WAYLAND_DISPLAY:-} || -n ${DISPLAY:-} ]]; then
  echo 'answer-barrier.sh requires a new isolated runtime and cache in /tmp' >&2
  exit 2
fi
: "${SWAY_ROOT:?set SWAY_ROOT to the prepared sway build}"
: "${HOTTY_DIR:?set HOTTY_DIR to the Hotty 0.12 SDK checkout}"
here=$(cd "$(dirname "$0")" && pwd)
probe="$here/answer-barrier.py"
out=$(realpath -m "$1")
term=$(realpath "$2")
lib=$(realpath "$3")
mkdir "$out"
mkdir "$out/trace"
export GDK_BACKEND=wayland GSK_RENDERER=gl HOTTY_GTK_LAYERS_GL=1 PYTHONDONTWRITEBYTECODE=1
export ADW_DISABLE_PORTAL=1 GTK_A11Y=none GSETTINGS_BACKEND=memory
render_devices=(/dev/dri/renderD*)
if [[ -c ${render_devices[0]} ]]; then
  export SWAY_RENDER_NODE="${SWAY_RENDER_NODE:-${render_devices[0]}}"
fi
state="$XDG_CACHE_HOME/hotty/sway-feel"
pid=

stop_terminal() {
  if [[ -n "$pid" ]]; then
    if jobs -pr | grep -Fxq "$pid"; then kill -TERM "$pid"; fi
    wait "$pid" || true
    pid=
  fi
}

cleanup() {
  stop_terminal
  "$here/sway.sh" stop > "$out/stop.log" 2>&1 || true
}

start_terminal() {
  local name=$1 mode=$2 trace=$3 location=${4:-$out}
  HOTTY_FEEDBACK_LAYERS="$mode" HOTTY_TRACE="$trace" LD_LIBRARY_PATH="$lib" \
    "$term" --gtk-single-instance=false --window-decoration=false --title=answer-barrier \
      --window-padding-x=0 --window-padding-y=0 --background-opacity=1 \
      -e python3 "$probe" app "$name" "$location/$name.events.jsonl" > "$location/$name.log" 2>&1 &
  pid=$!
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
"$here/sway.sh" start 1 > "$out/sway.log"
export WAYLAND_DISPLAY
WAYLAND_DISPLAY=$(cat "$state/display")
LD_LIBRARY_PATH="$SWAY_ROOT/usr/lib" "$SWAY_ROOT/usr/bin/swaymsg" -s "$(cat "$state/ipc")" \
  'output HEADLESS-1 mode --custom 640x480@60Hz' > "$out/mode.json"
states=(initial held-a held-b)
if [[ ${ANSWER_OVERLAY:-0} == 1 ]]; then states+=(held-b-updated); fi
states+=(held-c answer)
for name in "${states[@]}"; do
  start_terminal "$name" 0 ''
  python3 "$probe" snapshot "$out/$name.rgb"
  stop_terminal
done
start_terminal live 1 "$out/trace"
python3 "$probe" replay "$out"
stop_terminal
status=0
python3 "$probe" verify "$out" | tee "$out/summary.json" || status=$?
control="$out/flat-control"
mkdir "$control" "$control/trace"
for name in "${states[@]}"; do
  ln "$out/$name.rgb" "$control/$name.rgb"
done
start_terminal live 0 "$control/trace" "$control"
python3 "$probe" replay "$control"
stop_terminal
python3 "$probe" verify "$control" --flat | tee "$control/summary.json" || status=$?
exit "$status"
