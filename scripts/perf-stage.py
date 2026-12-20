#!/usr/bin/env python3
"""A local 25-card camera transition for PERF_EXAMPLE=stage scripts/perf.sh."""
import shutil
import time

from hotty import Hotty


def run(term):
    caps = term.query()
    if not caps or not caps.cell_css or "motion" not in caps.features:
        raise RuntimeError("The stage benchmark needs Hotty motion and cellcss")
    size = shutil.get_terminal_size()
    cols, rows = min(size.columns, 120), min(size.lines, 45)
    w, h = cols * caps.cell_css.w, rows * caps.cell_css.h
    term.write("\033[?1049h\033[?25l\033[H")
    try:
        term.doc("stage", "<body></body>")
        views = []
        for i in range(25):
            name = f"card{i}"
            text = "".join(f"<div>line {j:02} ready</div>" for j in range(9))
            color = ("#273d50", "#235854")[i % 2]
            term.source(name, "stage", 22, 10,
                        f'<body style="background:{color};color:white">'
                        f'<b>Card {i}</b>{text}</body>')
            views.append(dict(id=name, src=name, world=True,
                              r=[i % 5 * w / 5, i // 5 * h / 5, w * .19, h * .19]))
        start = time.monotonic()
        rev = 1
        while True:
            # One command per second. The host supplies intermediate poses.
            camera = [0, 0, 1] if rev % 2 else [-.27 * w, -.35 * h, 1.45]
            term.motion("stage", cols, rows, dict(rev=rev, views=views,
                                                   camera=camera, ms=1000))
            until = start + rev
            rev += 1
            while (wait := until - time.monotonic()) > 0:
                if term.read(wait):
                    messages, keys = term.take()
                    if b"q" in keys or b"\003" in keys:
                        return
                    for message in messages:
                        reply = message.reply()
                        if reply and not reply.ok:
                            raise RuntimeError(f"{reply.re} failed with {reply.code}")
    finally:
        term.delete("stage")
        term.write("\033[?25h\033[?1049l")


if __name__ == "__main__":
    with Hotty.raw():
        run(Hotty())
