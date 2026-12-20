#!/usr/bin/env python3
"""A clipped, reversing two-pane overlay for PERF_EXAMPLE=overlay scripts/perf.sh."""
import os
import shutil
import time

from hotty import Hotty, attr, delta

STYLE = """<style>
body { margin:0; overflow:hidden; background:#152435 }
section { position:absolute; top:0; left:0; height:100%; overflow:hidden;
          background:#273d50; color:white; font:16px monospace }
#next { background:#235854 }
h2 { padding:1ch; background:#0003 }
</style>"""


def run(term):
    caps = term.query()
    if not caps or not caps.cell_css:
        raise RuntimeError("The overlay benchmark needs a Hotty host with cellcss")
    size = shutil.get_terminal_size()
    cols, rows = min(size.columns, 88), min(size.lines, 33)
    width = cols * caps.cell_css.w
    hz = int(os.getenv("OVERLAY_HZ", "60"))
    wire = os.getenv("OVERLAY_WIRE", "sdk")
    if wire not in ("sdk", "plain"):
        raise ValueError("OVERLAY_WIRE must be sdk or plain")
    if not 1 <= hz <= 240:
        raise ValueError("OVERLAY_HZ must be between 1 and 240")
    text = "".join(f"<div>line {i:02}   ready</div>" for i in range(32))
    html = "".join(f'<section id="{name}"><h2>{name}</h2>{text}</section>'
                   for name in ("current", "next"))

    def move(name, x):
        return attr(name, "style", f"width:{width}px;transform:translateX({x:.2f}px)")

    term.write("\033[?1049h\033[?25l\033[H")
    try:
        term.doc("overlay", STYLE + html)
        term.place("overlay", cols, rows, move_cursor=False)
        start = time.monotonic()
        tick = 0
        while True:
            wait = start + tick / hz - time.monotonic()
            if wait > 0:
                if term.read(wait):
                    messages, keys = term.take()
                    if b"q" in keys or b"\003" in keys:
                        break
                    for message in messages:
                        reply = message.reply()
                        if reply and not reply.ok:
                            raise RuntimeError(f"{reply.re} failed with {reply.code}")
                continue
            tick = max(tick, int((time.monotonic() - start) * hz))
            offset = width * (1 - abs(tick % (2 * hz) / hz - 1))
            ops = move("current", -offset), move("next", width - offset)
            if wire == "plain":
                # This overlay never requests pacing. Match a sender that
                # emits the encoded command without the SDK's ack stamp.
                term.out.write(delta("overlay", *ops).encode())
                term.out.flush()
            else:
                term.delta("overlay", *ops)
            tick += 1
    finally:
        term.delete("overlay")
        term.write("\033[?25h\033[?1049l")


if __name__ == "__main__":
    with Hotty.raw():
        run(Hotty())
