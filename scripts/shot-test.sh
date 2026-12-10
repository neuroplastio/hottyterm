#!/bin/sh
# The +shot test: hottyterm-shot, the headless runtime, takes the pictures
# its help promises.
#
#   scripts/shot-test.sh
#
# Checks, with a pinned config so the pixels depend on the bytes alone:
#   - `hottyterm +shot --help` exits 0 (how a caller tells +shot is there);
#   - the same bytes give the same PNG, twice;
#   - the end of input waits for a surface placed just before it: the
#     surface's colour is in the shot;
#   - --when seq cuts the stream after each match: two frames in one write
#     give two shots, the first of them the first frame's alone;
#   - --shots past the matches exits 1, with the shots taken still written;
#   - the grid is --size from the first byte: a cell written at the last
#     row and column, by -e and by stdin, lands there;
#   - --serve gives the same PNGs for the same bytes, replies an error's
#     code, lets a second server exit 0, and leaves after --idle
#     (scripts/shot-serve-test.py).
set -eu
HERE="$(cd "$(dirname "$0")/.." && pwd)"
FORK="${HOTTYTERM_GHOSTTY:-$(dirname "$HERE")/ghostty}"
find_dir() {  # find_dir <file inside> <candidates...>
  f=$1; shift
  for d in "$@"; do [ -n "$d" ] && [ -f "$d/$f" ] && { (cd "$d" && pwd); return; }; done
  return 1
}
HOTTY="$(find_dir SPEC.md "${HOTTY_DIR:-}" "$(dirname "$HERE")/../hotty/main")" || { echo "no hotty checkout: set HOTTY_DIR" >&2; exit 1; }
# HOTTYTERM_BIN and HOTTYTERM_SHOT name other builds: on macOS the app's
# executable and the hottyterm-shot beside it.
GTK="${HOTTYTERM_BIN:-$FORK/zig-out/bin/hottyterm}"
SHOT="${HOTTYTERM_SHOT:-$(dirname "$GTK")/hottyterm-shot}"
[ -x "$SHOT" ] || { echo "not built: make build" >&2; exit 1; }

OUT="$HERE/out/shot"; rm -rf "$OUT"; mkdir -p "$OUT"
cat > "$OUT/pinned.conf" <<'EOF'
theme =
background = #101010
foreground = #e0e0e0
font-size = 12
window-padding-x = 2
window-padding-y = 2
cursor-style = block
EOF
run() { "$SHOT" --config-default-files=false --config "$OUT/pinned.conf" --timeout 20s "$@" 2>>"$OUT/stderr.log"; }

# The frames, made with hotty's own client: a surface whose background is
# pure magenta, placed last, the input ending right after.
python3 - "$HOTTY/clients/python" "$OUT" <<'EOF'
import sys, os
sys.path.insert(0, sys.argv[1])
import hotty
out = sys.argv[2]
html = '<body style="margin:0;background:#ff00ff;height:100vh">' + "<p>x</p>" * 40 + "</body>"
surface = "\x1b[?2026h\x1b[2J\x1b[Hshot test\r\n" + hotty.doc("m", html) + \
    hotty.encode([("a", "place"), ("s", "m"), ("c", "20"), ("r", "4")]) + "\x1b[?2026l"
open(os.path.join(out, "surface.bin"), "wb").write(surface.encode())
two = "\x1b[?2026h\x1b[2J\x1b[HFRAME ONE\x1b[?2026l\x1b[?2026h\x1b[2J\x1b[HFRAME TWO\x1b[?2026l"
open(os.path.join(out, "two.bin"), "wb").write(two.encode())
open(os.path.join(out, "one.bin"), "wb").write(two[: two.index("\x1b[?2026l") + 8].encode())
red = "\x1b[48;2;255;0;0m \x1b[0m"
grid = "\x1b[H\x1b[2J" + "".join(f"\x1b[{r};1Hrow {r}" for r in range(1, 52)) + \
    f"\x1b[1;85H{red}\x1b[51;85H{red}\x1b[51;1H"
open(os.path.join(out, "grid.bin"), "wb").write(grid.encode())
EOF

# pixel <png> <x> <y>: the pixel's colour as rrggbb.
pixel() {
  python3 - "$1" "$2" "$3" <<'EOF'
import sys, struct, zlib
d = open(sys.argv[1], "rb").read(); i = 8; idat = b""
while i < len(d):
    n, t = struct.unpack(">I", d[i:i+4])[0], d[i+4:i+8]
    if t == b"IHDR": w, h = struct.unpack(">II", d[i+8:i+16])
    if t == b"IDAT": idat += d[i+8:i+8+n]
    i += 12 + n
raw = zlib.decompress(idat); x, y = int(sys.argv[2]), int(sys.argv[3])
p = raw[y * (w * 4 + 1) + 1 + x * 4:][:3]
print("%02x%02x%02x" % tuple(p))
EOF
}

# near <rrggbb> <rrggbb>: within 4 per channel (macOS draws in Display P3,
# turned back to sRGB for the PNG).
near() {
  python3 -c "import sys; a, b = bytes.fromhex(sys.argv[1]), bytes.fromhex(sys.argv[2]); sys.exit(max(abs(x - y) for x, y in zip(a, b)) > 4)" "$1" "$2"
}

fail=0
ok() { echo "ok   $*"; }
bad() { echo "FAIL $*"; fail=1; }

if [ -x "$GTK" ] && "$GTK" +shot --help >/dev/null 2>&1; then ok "+shot --help exits 0"; else bad "+shot --help did not exit 0"; fi

run --size 40x8 -o "$OUT/a.png" - <"$OUT/surface.bin" >/dev/null || bad "the surface shot exited $?"
# Verbose, so a log line that reached the pty would show in the picture.
HOTTYTERM_SHOT_VERBOSE=1 run --size 40x8 -o "$OUT/b.png" --replay "$OUT/surface.bin" >/dev/null || bad "the replayed shot exited $?"
if cmp -s "$OUT/a.png" "$OUT/b.png"; then ok "the same bytes give the same PNG, verbose or not"; else bad "two shots of the same bytes differ"; fi

# The placement is rows 1-4, columns 0-19: column 6, row 3.5 is magenta.
cw=$(python3 -c "import struct;d=open('$OUT/a.png','rb').read();w,h=struct.unpack('>II',d[16:24]);print(w,h)")
w=${cw% *}; h=${cw#* }
px=$(pixel "$OUT/a.png" $((w * 6 / 40)) $((h * 7 / 16)))
if near "$px" ff00ff; then ok "the end of input waited for the surface's paint"; else bad "no surface at the end of input (pixel $px)"; fi

run --size 20x3 --when seq --shots 2 --dir "$OUT" - <"$OUT/two.bin" >/dev/null || bad "the seq run exited $?"
run --size 20x3 -o "$OUT/one.png" - <"$OUT/one.bin" >/dev/null || true
if cmp -s "$OUT/shot-1.png" "$OUT/one.png"; then ok "the first seq shot is the first frame alone"; else bad "the first seq shot is not the first frame"; fi
if ! cmp -s "$OUT/shot-1.png" "$OUT/shot-2.png"; then ok "the second seq shot is the second frame"; else bad "the seq shots are the same"; fi

set +e
run --size 20x3 --when seq --shots 5 --dir "$OUT/more" - <"$OUT/two.bin" >/dev/null 2>&1
code=$?
set -e
if [ "$code" = 1 ]; then ok "fewer shots than asked exits 1"; else bad "fewer shots than asked exited $code"; fi

# The last column of rows 1 and 51 at 85x51: the PNG is the grid plus the
# pinned 2px padding, so a cell's middle is 2 + (i + 0.5) * cell.
corners() {
  sz=$(python3 -c "import struct;d=open('$1','rb').read();w,h=struct.unpack('>II',d[16:24]);print(w,h)")
  w=${sz% *}; h=${sz#* }
  cx=$(( 2 + (w - 4) * 169 / 170 )); top=$(( 2 + (h - 4) / 102 )); bottom=$(( 2 + (h - 4) * 101 / 102 ))
  echo "$(pixel "$1" $cx $top) $(pixel "$1" $cx $bottom)"
}
run --size 85x51 --json -o "$OUT/grid-stdin.png" - <"$OUT/grid.bin" >"$OUT/grid-stdin.json" || bad "the 85x51 stdin shot exited $?"
run --size 85x51 --json -o "$OUT/grid-exec.png" -e cat "$OUT/grid.bin" >"$OUT/grid-exec.json" || bad "the 85x51 -e shot exited $?"
for f in stdin exec; do
  got=$(corners "$OUT/grid-$f.png")
  if near "${got% *}" ff0000 && near "${got#* }" ff0000; then ok "the grid is 85x51 from the first byte ($f)"; else bad "85x51 by $f: last cells of rows 1 and 51 are $got"; fi
done

# --serve: the same bytes over the socket give the same PNGs.
python3 -I "$HERE/scripts/shot-serve-test.py" "$SHOT" "$OUT" || fail=1

exit $fail
