#!/usr/bin/env python3
"""Panes that are on the screen, moved by a motion stage (hotty's `parts`).

    parts.py run <dir>      in the terminal: shows one step after another
    parts.py check <dir>    reads the steps' screenshots and says what is wrong

`run` writes <dir>/<step>.ready and waits for <dir>/<step>.done, so whoever
runs it takes <dir>/<step>.png in between. A step stands still: a route is
scrubbed to its middle, or views stay in place for the two seconds of their
move. So what each point must show doesn't depend on when the shot is taken.
The first step fills the terminal with one colour, by which `check` finds its
cells in the picture. Python's standard library only.
"""
import base64
import json
import os
from pathlib import Path
import re
import select
import struct
import sys
import time
import zlib

COLS, ROWS = 60, 20
# The stage: its corner and size, and the rows of its header.
X, Y, W, H, HEAD = 10, 2, 40, 16, 2
HALF = W // 2
PALETTE = {
    "red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0),
    "cyan": (0, 255, 255), "magenta": (255, 0, 255), "white": (255, 255, 255), "black": (0, 0, 0),
}

# What each step shows, by points in cells of the stage.
AROUND = {(-5, 8): "cyan", (45, 8): "cyan", (20, -1): "cyan"}
REST = {(10, 5): "red", (10, 12): "yellow", (30, 5): "green", (30, 12): "magenta", (20, 1): "blue"}
MIDDLE = {
    # The left pane, half way out.
    (5, 5): "red", (5, 12): "yellow",
    # The right one gets wider and lower. Its text stands on its last row,
    # and its fill is beside it.
    (20, 7): "green", (20, 12): "magenta", (35, 12): "blue", (28, 7): "green",
    # The ground, where neither is, and the header.
    (25, 4): "white", (20, 1): "blue",
}
STEPS = {
    "rest": REST,
    "middle": MIDDLE,
    # The same, although the cells and the header are others by now.
    "still": MIDDLE,
    # The left pane shows its picture, and the one that arrives what is live.
    "arrive": {(10, 5): "red", (10, 12): "yellow", (30, 5): "blue", (30, 12): "blue", (20, 1): "yellow"},
    # The same move: the program printed in the pane that is live.
    "prints": {(10, 5): "red", (10, 12): "yellow", (30, 5): "green", (30, 12): "green"},
    # The left pane's text is ready (`a=live`).
    "flood": {(10, 5): "red", (10, 12): "yellow", (30, 5): "green", (30, 12): "green"},
    # The left pane's text is ready (`a=live`).
    "ready": {(10, 5): "magenta", (10, 12): "magenta", (30, 5): "green"},
    "landed": {(10, 5): "magenta", (10, 12): "magenta", (30, 5): "green", (30, 12): "green", (20, 1): "yellow"},
}
for points in STEPS.values():
    points.update(AROUND)
# Moves of 100 ms, each with its cells ready at once. A host that is not told
# what is on the screen waits a second more.
QUICK, QUICK_MS, QUICK_MAX = 5, 100, 700


def pack(v):
    if isinstance(v, bool):
        return b"\xc3" if v else b"\xc2"
    if isinstance(v, int):
        return struct.pack(">Bi", 0xD2, v)
    if isinstance(v, float):
        return struct.pack(">Bd", 0xCB, v)
    if isinstance(v, str):
        b = v.encode()
        return struct.pack(">BH", 0xDA, len(b)) + b
    if isinstance(v, (list, tuple)):
        return struct.pack(">BH", 0xDC, len(v)) + b"".join(map(pack, v))
    return struct.pack(">BH", 0xDE, len(v)) + b"".join(pack(k) + pack(x) for k, x in v.items())


def command(head, payload=b""):
    if isinstance(payload, str):
        payload = payload.encode()
    tail = ";" + base64.b64encode(payload).decode() if payload else ""
    return f"\x1b]7279;{head}{tail}\x1b\\"


def fill(x, y, w, h, colour):
    r, g, b = PALETTE[colour]
    rows = "".join(f"\x1b[{y + i + 1};{x + 1}H" + " " * w for i in range(h))
    return f"\x1b[48;2;{r};{g};{b}m{rows}\x1b[0m"


class Program:
    def __init__(self, out):
        self.out, self.buf, self.rev, self.heard = out, b"", 0, []
        self.log = (out / "program.log").open("w", buffering=1)
        self.times = []

    def send(self, *parts):
        data = "".join(("\x1b[?2026h", *parts, "\x1b[?2026l")).encode()
        while data:
            data = data[os.write(1, data):]

    def pump(self, seconds, until=None):
        """Reads replies and events for so long, or until one has `until`."""
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            if not select.select([0], [], [], left)[0]:
                break
            self.buf += os.read(0, 65536)
            while m := re.search(rb"\x1b\]7279;([^;\x07\x1b]*);?([^\x07\x1b]*)(\x07|\x1b\\)", self.buf):
                self.buf = self.buf[m.end():]
                head, body = m[1].decode(), base64.b64decode(m[2] + b"=" * (-len(m[2]) % 4))
                print(head, body, file=self.log)
                self.heard.append((time.monotonic(), head, body))
                if until and until(head, body):
                    return body
        return None

    def step(self, name, moving=False):
        """Waits for the step's picture. While something moves, one taken
        after the move's end shows nothing of it."""
        (self.out / f"{name}.ready").touch()
        before = len(self.heard)
        while not (self.out / f"{name}.done").exists():
            self.pump(0.02)
        if moving and any("e=landed" in head for _, head, _ in self.heard[before:]):
            (self.out / f"{name}.late").touch()

    def head(self, colour):
        page = f"<body style='margin:0'><div style='height:100vh;background:{colour}'></div></body>"
        return command("a=doc:s=head", page) + f"\x1b[{Y + 1};{X + 1}H" + command(f"a=place:s=head:c={W}:r={HEAD}:z=1:C=1")

    def plan(self, ms, views, **more):
        self.rev += 1
        body = pack({"rev": self.rev, "ms": ms, "views": views, **more})
        return f"\x1b[{Y + 1};{X + 1}H" + command(f"a=place:s=stage:c={W}:r={H}:z=20:C=1:motion=1", body)

    def lands(self, seconds):
        rev = self.rev
        found = lambda head, body: "e=landed" in head and body.startswith(b"\x81\xa3rev") and body[-1] == rev & 0xFF
        return self.pump(seconds, found) is not None

    def run(self):
        import tty
        tty.setraw(0)
        self.pump(0.5)
        # A stage's ground is the terminal's background.
        self.send("\x1b[?1049h\x1b[?25l\x1b]11;#ffffff\x1b\\", fill(0, 0, COLS, ROWS, "magenta"))
        self.pump(1)
        self.step("where")
        self.send(command("a=q:n=1:v=0.13"))
        caps = self.pump(5, lambda head, body: "re=q" in head) or b""
        cell = re.search(rb"cellcss\x82\xa1w\xcb(.{8})\xa1h\xcb(.{8})", caps, re.S)
        if b"\xa5parts" not in caps or not cell:
            raise SystemExit("the terminal has no parts")
        cw, ch = (struct.unpack(">d", c)[0] for c in cell.groups())
        at = lambda c, r, w, h: [float(c * cw), float(r * ch), float(w * cw), float(h * ch)]
        pane = lambda name, x, **more: {"id": name, "cells": "grid", "part": [x, HEAD, HALF, H - HEAD], **more}
        header = {"id": "head", "held": "head"}
        two = [pane("left", 0), pane("right", HALF), header]
        top, low = Y + HEAD, (H - HEAD) // 2
        colours = lambda *c: "".join(
            fill(X + x, y, HALF, low, k)
            for (x, y), k in zip([(0, top), (0, top + low), (HALF, top), (HALF, top + low)], c)
        )
        old = colours("red", "yellow", "green", "magenta")

        # A route: the left pane leaves, and the right one takes the lower
        # half of the stage.
        go = {"views": [
            {"id": "left", "r": at(-HALF, HEAD, HALF, H - HEAD)},
            {"id": "right", "r": at(0, HEAD + low, W, low), "pin": "bl", "fill": "#0000ff"},
            {"id": "head", "r": at(0, 0, W, HEAD)},
        ]}
        self.send(
            fill(0, 0, COLS, ROWS, "cyan"), old, self.head("#00f"),
            command("a=doc:s=stage", "<body></body>"), command("a=cells:s=grid"),
            f"\x1b[{Y + 1};{X + 1}H", command(f"a=place:s=grid:c={W}:r={H}:C=1"),
            self.plan(0, two, routes={"go": go}),
        )
        self.pump(2)  # the first that is drawn at all
        self.step("rest")
        for i in range(1, 11):
            self.send(command("a=scrub:s=stage:t=go", pack({"at": i / 20})))
            self.pump(0.03)
        self.step("middle")
        self.send(colours("cyan", "cyan", "cyan", "cyan"), self.head("#ff0"))
        self.pump(0.3)
        self.step("still")

        # Back at rest with the first cells. Then a move in which nothing
        # moves, so that it stands still for two seconds.
        self.send(old, self.plan(0, two))
        self.pump(0.5)
        new = [pane("left", 0), pane("new", HALF, **{"from": {}}), header]
        self.send(colours("magenta", "magenta", "blue", "blue"), self.plan(2000, new))
        self.pump(0.3)
        self.step("arrive", moving=True)
        self.lands(4)
        self.send(old, self.plan(0, two))
        self.pump(0.5)
        self.send(colours("magenta", "magenta", "blue", "blue"), self.plan(2000, new))
        self.pump(0.2)
        self.send(colours("magenta", "magenta", "green", "green"))
        self.pump(0.2)
        self.step("prints", moving=True)
        self.lands(4)
        self.send(old, self.plan(0, two))
        self.pump(0.5)
        # Many frames of the terminal before the window's next: the picture
        # is of the one that was on the screen.
        self.send(colours("magenta", "magenta", "blue", "blue"), self.plan(2000, new))
        for i in range(15):
            time.sleep(0.002)
            self.send(colours(*(("blue", "blue") if i % 2 == 0 else ("magenta", "magenta")), "green", "green"))
        self.pump(0.2)
        self.step("flood", moving=True)
        self.lands(4)
        self.send(old, self.plan(0, two))
        self.pump(0.5)
        self.send(colours("magenta", "magenta", "green", "green"), self.plan(2000, new))
        self.pump(0.2)
        self.send(command("a=live:s=stage:t=left"))
        self.pump(0.2)
        self.step("ready", moving=True)
        if not self.lands(4):
            print("no landed", file=self.log)
        self.pump(0.3)
        self.step("landed")

        for i in range(QUICK):
            self.send(old, self.plan(0, two))
            self.pump(0.5)
            start = time.monotonic()
            self.send(colours("magenta", "magenta", "green", "green"), self.plan(QUICK_MS, new), command("a=live:s=stage"))
            self.times.append(round((time.monotonic() - start) * 1000) if self.lands(4) else None)
        errors = [f"{h} {b!r}" for _, h, b in self.heard if h.startswith("a=err")]
        (self.out / "program.json").write_text(json.dumps({"landed_ms": self.times, "refused": errors}))


def png(path):
    """The picture's size, and a function from a pixel to its colour."""
    data = Path(path).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    at, idat, head = 8, b"", None
    while at < len(data):
        n, kind = struct.unpack(">I4s", data[at:at + 8])
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", data[at + 8:at + 21])
        elif kind == b"IDAT":
            idat += data[at + 8:at + 8 + n]
        at += n + 12
    w, h, depth, colour, _, _, interlaced = head
    assert depth in (8, 16) and colour in (2, 6) and not interlaced, head
    size = depth // 8
    bpp = size * (4 if colour == 6 else 3)
    raw, stride, rows, last = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp)
    for y in range(h):
        kind, row = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if kind == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 255
        elif kind == 2:
            row = bytearray((a + b) & 255 for a, b in zip(row, last))
        elif kind == 3:
            for i in range(stride):
                row[i] = (row[i] + ((row[i - bpp] if i >= bpp else 0) + last[i]) // 2) & 255
        elif kind == 4:
            for i in range(stride):
                a, c = (row[i - bpp], last[i - bpp]) if i >= bpp else (0, 0)
                b = last[i]
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(row)
        last = row
    return w, h, lambda x, y: tuple(rows[y][x * bpp + k * size] for k in range(3))


def named(pixel):
    near = lambda c: sum((a - b) ** 2 for a, b in zip(pixel, PALETTE[c]))
    return min(PALETTE, key=near)


def cells_of(path):
    """Where the terminal's cells are: all that the first step filled."""
    w, h, px = png(path)
    spans = {}
    for y in range(h):
        xs = [x for x in range(0, w, 2) if named(px(x, y)) == "magenta"]
        if len(xs) > w // 20:
            spans[y] = (xs[0], xs[-1])
    assert spans, f"{path}: the terminal is not there"
    x0, x1 = (sorted(s[k] for s in spans.values())[len(spans) // 2] for k in (0, 1))
    y0, y1 = min(spans), max(spans)
    return x0, y0, (x1 + 2 - x0) / COLS, (y1 + 1 - y0) / ROWS


def check(out):
    wrong = []
    x0, y0, cw, ch = cells_of(out / "where.png")
    print(f"cells from {x0},{y0}, each {cw:.2f} by {ch:.2f} pixels")
    for name, points in STEPS.items():
        w, h, px = png(out / f"{name}.png")
        bad = ["the picture was taken after the move"] if (out / f"{name}.late").exists() else []
        for (c, r), want in points.items():
            x, y = round(x0 + (X + c) * cw), round(y0 + (Y + r) * ch)
            seen = [named(px(min(max(x + dx, 0), w - 1), min(max(y + dy, 0), h - 1))) for dx in (-2, 0, 2) for dy in (-2, 0, 2)]
            got = max(set(seen), key=seen.count)
            if got != want:
                bad.append(f"({c}, {r}) is {got}, not {want}")
        print(f"{name}: {'ok' if not bad else '; '.join(bad)}")
        wrong += bad
    try:
        said = json.loads((out / "program.json").read_text())
    except FileNotFoundError:
        said = {"landed_ms": [], "refused": ["the program did not finish"]}
    times = said["landed_ms"]
    late = not times or None in times or sorted(times)[len(times) // 2] > QUICK_MAX
    print(f"moves of {QUICK_MS} ms landed after {times} ms: {'LATE' if late else 'ok'}")
    print(f"refused: {said['refused'] or 'nothing'}")
    print("parts:", "WRONG" if wrong or late or said["refused"] else "ok")
    return bool(wrong or late or said["refused"])


if __name__ == "__main__":
    mode, out = sys.argv[1], Path(sys.argv[2])
    if mode == "check":
        sys.exit(check(out))
    try:
        Program(out).run()
    except BaseException as e:
        (out / "failed").write_text(repr(e))
        raise
    finally:
        (out / "over").touch()
