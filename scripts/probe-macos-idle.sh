#!/bin/sh
# What surfaces that only animate cost hottyterm, on a probe-macos runner:
# probe-macos.yml with idle=true. A program shows surfaces shaped like
# plx's (strips with a pulsing dot, a spinner and typing dots; a sidebar of
# fading miniatures), all infinite CSS animations of opacity and transform,
# and nothing else changes. For each scenario the probe reads the app's CPU
# over IDLE_SECS (10) and takes `sample` of it (the artifact), with the
# per-thread CPU from `ps -M`:
#   static   the same surfaces, no animation;
#   dot      one strip with one pulsing dot;
#   plx      every surface animating;
#   hidden   plx with the window minimized.
#
# With a baseline app (probe-macos.yml's baseline or baseline_run), the
# frames of loops the window server plays (docs/compositor.md, stage 2a)
# are checked against the baseline's, which hotty-blitz draws: a strip
# with the pulsing dot, a slow fade and two steps() animations (a two-tone
# square turning a quarter at a time, a colour swapping), each app at the
# same window position, CHECK_SHOTS (40) screenshots of it once the loops
# were seen whole. Each animated element (a run of columns that change) is
# matched on its own, as no two shots catch the same mix of the elements'
# phases: every shot of it on either side must have one on the other
# within CHECK_TOLERANCE (12) pixels that differ by more than 48 in a
# channel, and the rest must be the same. A loop frozen, missing,
# misplaced or upside down does not match. The shots are in the artifact
# (idle/match/).
set -u
[ "${GITHUB_ACTIONS:-}" = true ] && [ "${RUNNER_OS:-}" = macOS ] || {
    echo 'Run through probe-macos.yml with idle=true, on its macOS runner.' >&2
    exit 1
}
APP="$1"
OUT="$2/idle"
BASE="${3:-}"
SECS="${IDLE_SECS:-10}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"

cat > "$OUT/idle.py" <<'EOF'
import base64, os, select, sys, tty
scenario, ready = sys.argv[1], sys.argv[2]
fd = sys.stdin.fileno()
tty.setraw(fd)
def cmd(head, payload=b""):
    os.write(1, f"\x1b]7279;{head};{base64.b64encode(payload).decode()}\x1b\\".encode())
still = scenario == "static"
css = ("body{margin:0;font:13px sans-serif;background:#1b1b1f;color:#ddd}"
       ".bar{display:flex;gap:8px;align-items:center;padding:4px 8px}"
       ".dot{width:8px;height:8px;border-radius:50%;background:#6c6}"
       ".spin{display:inline-flex}"
       ".t i{display:inline-block;width:4px;height:4px;border-radius:50%;background:currentColor;opacity:.35;margin-left:3px}"
       ".mini{position:relative;height:56px;margin:6px;border:1px solid #444}"
       ".tint{position:absolute;inset:0;background:currentColor;opacity:.35}"
       "@keyframes p{0%,100%{opacity:1}50%{opacity:.4}}"
       "@keyframes r{to{transform:rotate(360deg)}}"
       "@keyframes f{50%{opacity:.12}}")
if not still:
    css += (".dot{animation:p 1600ms ease-in-out infinite}"
            ".spin>svg{animation:r 850ms linear infinite}"
            ".d1{animation:p 1200ms linear infinite}"
            ".d2{animation:p 1200ms linear infinite .4s}"
            ".d3{animation:p 1200ms linear infinite .8s}"
            ".tint{animation:f 2000ms ease-in-out infinite}")
style = "<style>" + css + "</style>"
spin = ("<span class=spin><svg width=14 height=14 viewBox='0 0 14 14'><circle cx=7 cy=7 r=5 "
        "stroke='#6af' stroke-width=2 fill=none stroke-dasharray='20 12'/></svg></span>")
typing = "<span class=t><i class=d1></i><i class=d2></i><i class=d3></i></span>"
os.write(1, b"\x1b[2J\x1b[H")
if scenario == "check":
    os.write(1, b"\x1b[?25l")
    css = ("body{margin:0;background:#1b1b1f;color:#ddd;font:13px sans-serif}"
           ".k{display:flex;gap:12px;align-items:center;padding:2px 8px}"
           ".dot{width:8px;height:8px;border-radius:50%;background:#6c6;animation:p 1600ms ease-in-out infinite}"
           ".fd{width:60px;height:12px;background:linear-gradient(90deg,#e33,#33e);animation:o 6s linear infinite}"
           ".st{width:12px;height:12px;background:linear-gradient(#ee3 50%,#3ee 50%);animation:r 4s steps(4) infinite}"
           ".cl{width:40px;height:12px;animation:c 4s steps(1) infinite}"
           "@keyframes p{0%,100%{opacity:1}50%{opacity:.4}}"
           "@keyframes o{50%{opacity:0}}"
           "@keyframes r{to{transform:rotate(360deg)}}"
           "@keyframes c{0%{background:#c3c}50%{background:#3c3}}")
    style = "<style>" + css + "</style>"
def surface(name, body, c, r, x, y):
    cmd(f"a=doc:s={name}:q=2", (style + body).encode())
    os.write(1, f"\x1b[{y + 1};{x + 1}H".encode())
    cmd(f"a=place:s={name}:c={c}:r={r}:q=2")
if scenario == "check":
    surface("top", "<div class=k><span class=dot></span><span class=fd></span><span class=st></span><span class=cl></span><span>loops</span></div>", 100, 1, 0, 0)
elif scenario == "dot":
    surface("top", "<div class=bar><span class=dot></span><span>agent working</span></div>", 100, 1, 0, 0)
else:
    surface("top", f"<div class=bar><span class=dot></span>{spin}<span>agent working</span><span>main</span></div>", 100, 1, 0, 0)
    surface("bottom", f"<div class=bar>{typing}<span>agent is typing</span></div>", 100, 1, 0, 29)
    minis = "".join(f"<div class=mini><div class=tint></div>pane {i}</div>" for i in range(6))
    surface("side", minis, 24, 26, 0, 2)
if scenario != "check":
    os.write(1, b"\x1b[3;30Hidle terminal")
open(ready, "w").close()
while True:
    r, _, _ = select.select([fd], [], [], 1)
    if r:
        os.read(fd, 4096)
EOF

mkdir -p "$HOME/.config/ghostty"
cputime() { ps -o time= -p "$1" | awk -F'[:.]' '{ s = 0; for (i = 1; i < NF; i++) s = s * 60 + $i; printf "%.2f", s + $NF / 100 }'; }
echo "== displays: $(system_profiler SPDisplaysDataType 2>/dev/null | grep -E 'Resolution|Refresh' | tr -s ' ' | tr '\n' ';')"

run() {
  scenario="$1"; dir="$OUT/$scenario"; mkdir -p "$dir"
  prog=dot; [ "$scenario" = static ] && prog=static; [ "$scenario" = plx ] || [ "$scenario" = hidden ] && prog=plx
  cat > "$HOME/.config/ghostty/config" <<CFG
command = /usr/bin/python3 $OUT/idle.py $prog $dir/ready
font-size = 14
window-width = 100
window-height = 30
confirm-close-surface = false
quit-after-last-window-closed = true
CFG
  open -n -a "$APP"
  for _ in $(seq 1 30); do [ -f "$dir/ready" ] && break; sleep 1; done
  [ -f "$dir/ready" ] || { echo "== $scenario: the program never started"; return; }
  sleep 3
  pid=$(pgrep -n -f "$APP/Contents/MacOS/")
  screencapture -x "$dir/shot.png" 2>&1
  if [ "$scenario" = hidden ]; then
    osascript -e 'tell application "System Events" to keystroke "m" using command down' 2>&1
    sleep 3
  fi
  a=$(cputime "$pid"); sleep "$SECS"; b=$(cputime "$pid")
  echo "== $scenario: $(echo "$a $b $SECS" | awk '{printf "%.2f s over %d s (%.1f%%)", $2 - $1, $3, 100 * ($2 - $1) / $3}')"
  ps -M -p "$pid" > "$dir/threads.txt" 2>&1
  awk 'NR > 1 && $(NF-4) + 0 > 0.5 { print "   thread", $0 }' "$dir/threads.txt" | head -12
  sample "$pid" "$SECS" -mayDie -file "$dir/sample.txt" >/dev/null 2>&1 || echo "   sample failed"
  [ -f "$dir/sample.txt" ] && {
    echo "   heaviest stack frames:"
    sed -n '/Sort by top of stack/,/Binary Images/p' "$dir/sample.txt" | sed -n '2,25p' | sed 's/^/   /'
  }
  kill "$pid" 2>/dev/null; sleep 2
}
for s in static dot plx hidden; do run "$s"; done

# Loops the window server plays against frames hotty-blitz draws (the
# header): shots of each side, then the match.
cat > "$OUT/match.py" <<'EOF'
import os, struct, sys, zlib
def png(path):
    d = open(path, "rb").read()
    i, idat = 8, b""
    while i < len(d):
        n, kind = struct.unpack(">I4s", d[i:i + 8])
        body = d[i + 8:i + 8 + n]
        if kind == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", body[:10])
            assert depth == 8 and ctype in (2, 6), (depth, ctype)
            bpp = 4 if ctype == 6 else 3
        elif kind == b"IDAT":
            idat += body
        i += 12 + n
    raw, stride, rows, prev = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b, c = prev[x], (prev[x - bpp] if x >= bpp else 0)
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(v for k, v in enumerate(line) if k % bpp < 3))
        prev = line
    return rows
def crop(shot, x0, x1): return [r[x0 * 3:x1 * 3] for r in shot]
def off(p, q, cap):
    n = 0
    for r, s in zip(p, q):
        if r == s: continue
        for x in range(0, len(r), 3):
            if max(abs(r[x] - s[x]), abs(r[x + 1] - s[x + 1]), abs(r[x + 2] - s[x + 2])) > 48:
                n += 1
                if n >= cap: return cap
    return n
def nearest(a, side):
    best = 1 << 30
    for b in side:
        best = off(a, b, best)
        if best == 0: break
    return best
def shots(d): return [png(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".png")]
new, base, tol = shots(sys.argv[1]), shots(sys.argv[2]), int(sys.argv[3])
if not new or not base or len({(len(s), len(s[0])) for s in new + base}) != 1:
    print("   match: no shots, or shots of different sizes")
    sys.exit()
# The animated columns, in runs: one run an element, matched on its own,
# since the elements' periods differ and no two shots catch the same
# combination of their phases. The rest must be the same on both sides.
w, first = len(new[0][0]) // 3, new[0]
moving = [any(s[y][x * 3:x * 3 + 3] != first[y][x * 3:x * 3 + 3] for s in new + base for y in range(len(first))) for x in range(w)]
runs, x = [], 0
while x < w:
    if not moving[x]:
        x += 1
        continue
    x0 = x
    while x < w and (moving[x] or any(moving[x:x + 4])): x += 1
    runs.append((x0, x))
still = [x for x in range(w) if not moving[x]]
ok, lines = True, []
for x0, x1 in runs:
    n, b = [crop(s, x0, x1) for s in new], [crop(s, x0, x1) for s in base]
    fwd, back = max(nearest(a, b) for a in n), max(nearest(a, n) for a in b)
    states = len({b"".join(s) for s in n}), len({b"".join(s) for s in b})
    good = fwd <= tol and back <= tol and states[0] > 1
    ok = ok and good
    lines.append(f"   x {x0}-{x1}: {'ok' if good else 'MISMATCH'}, {states[0]} states new, {states[1]} baseline;"
                 f" pixels off in the nearest shot: new to baseline {fwd}, baseline to new {back}")
fixed = sum(1 for y in range(len(first)) for x in still
            if max(abs(first[y][x * 3 + k] - base[0][y][x * 3 + k]) for k in range(3)) > 48)
ok = ok and fixed <= tol and len(runs) > 0
print(f"   match: {'OK' if ok else 'MISMATCH'}: {len(new)} shots against {len(base)}, {len(runs)} animated runs,"
      f" {fixed} pixels off in the rest, tolerance {tol}")
for l in lines: print(l)
EOF
check() {
  app="$1"; dir="$OUT/match/$2"; mkdir -p "$dir"
  cat > "$HOME/.config/ghostty/config" <<CFG
command = /usr/bin/python3 $OUT/idle.py check $dir/ready
font-size = 14
window-width = 100
window-height = 30
window-position-x = 80
window-position-y = 80
confirm-close-surface = false
quit-after-last-window-closed = true
CFG
  open -n -a "$app"
  for _ in $(seq 1 30); do [ -f "$dir/ready" ] && break; sleep 1; done
  [ -f "$dir/ready" ] || { echo "== check $2: the program never started"; return; }
  # Every loop seen whole (the longest is 6 s) and handed over.
  sleep 15
  pid=$(pgrep -n -f "$app/Contents/MacOS/")
  for i in $(seq -w 1 "${CHECK_SHOTS:-40}"); do screencapture -x -R80,80,760,80 "$dir/$i.png"; done
  kill "$pid" 2>/dev/null; sleep 2
}
if [ -n "$BASE" ]; then
  check "$APP" new
  check "$BASE" baseline
  echo "== check: loops played against frames drawn"
  /usr/bin/python3 "$OUT/match.py" "$OUT/match/new" "$OUT/match/baseline" "${CHECK_TOLERANCE:-12}"
fi

# The diagnostics a user runs on their Mac (scripts/diag-macos.sh),
# unattended, over the plx surfaces: its bundle is in the artifact.
dir="$OUT/diag"; mkdir -p "$dir"
sed -i '' "s#idle.py [a-z]* [^ ]*/ready#idle.py plx $dir/ready#" "$HOME/.config/ghostty/config"
open -n -a "$APP"
for _ in $(seq 1 30); do [ -f "$dir/ready" ] && break; sleep 1; done
sleep 3
diag="$(cd "$(dirname "$0")" && pwd)/diag-macos.sh"
(cd "$dir" && DIAG_YES=1 SECS=8 sh "$diag" --trace 2>&1 | sed 's/^/   diag: /')
pkill -f "$APP/Contents/MacOS/" 2>/dev/null
ls "$dir"/hottyterm-diag-*/trace 2>/dev/null | sed 's/^/   diag trace: /'
exit 0
