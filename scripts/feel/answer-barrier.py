#!/usr/bin/env python3
"""Capture the GTK answer handoff against fresh CPU paints on private sway."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

from blackbox import Fatal, Rig, fixed, ms_clock, now, u32


WIDTH, HEIGHT = 320, 200
SURFACE = "feedback-proof"
OVERLAY = os.environ.get("ANSWER_OVERLAY") == "1"
STATES = {"initial": 30, "held-a": 18, "held-b": 6}
if OVERLAY:
    STATES["held-b-updated"] = 6
STATES.update({"held-c": -6, "answer": 45})
TOLERANCE = 1
CORNER_TOLERANCE = 2
TOOLBAR = (61, 72, 111, 36, 5)
MARKER = bytes((0x31, 0xDD, 0x69))
CHART = ("1,12 8,4 16,10", "1,3 8,11 16,4")


def document(state):
    travel = "".join(
        f'@property --hotty-{prop}{{syntax:"*";inherits:false}}'
        for prop in ("translate-x", "translate-y", "origin-x", "origin-y", "scale", "rotate")
    )
    inherited = "".join(
        f"--hotty-{prop}:inherit;"
        for prop in ("translate-x", "translate-y", "origin-x", "origin-y", "scale")
    )
    translate = " ".join(
        f"calc((var(--hotty-origin-{axis},0) + var(--hotty-translate-{axis},0) + "
        f"var(--hotty-scale,1) * (var(--canvas-{axis}) - var(--hotty-origin-{axis},0))) * 1px)"
        for axis in ("x", "y")
    )
    toolbar = "#b8651bd3" if state == "answer" else "#2c7098c4"
    chart = ""
    background = "linear-gradient(90deg,#203f61,#51394a)"
    pointer_events = "auto"
    if OVERLAY:
        background = "#203f61"
        pointer_events = "none"
        updated = state in ("held-b-updated", "held-c", "answer")
        chart = (
            '<svg width="20" height="16" style="position:absolute;left:8px;top:6px">'
            f'<polyline id="chart" fill="none" stroke="white" points="{CHART[updated]}"/>'
            '</svg><span id="label" style="position:absolute;left:34px;top:6px;'
            f'color:white">{"12" if updated else "1"}</span>'
        )
    left, top, width, height, radius = TOOLBAR
    if os.environ.get("ANSWER_RECTANGULAR_TOOLBAR") == "1":
        radius = 0
    return f"""<style>{travel}
    html,body{{margin:0;overflow:hidden;background:#18222c}}
    #shell{{position:absolute;inset:0;overflow:hidden}}
    #board{{position:absolute;left:8px;top:8px;width:300px;height:176px;overflow:hidden;
            background:{background};--canvas-zoom:1}}
    #world{{position:absolute;left:0;top:0;width:0;height:0;transform-origin:0 0;
            {inherited}translate:{translate};scale:calc(var(--canvas-zoom) * var(--hotty-scale,1))}}
    #world i{{position:absolute;width:72px;height:73px;top:50px;border-radius:7px}}
    #marker{{position:absolute;left:1px;top:1px;width:6px;height:6px;background:#31dd69}}
    #toolbar{{position:absolute;left:{left}px;top:{top}px;width:{width}px;height:{height}px;
              z-index:2;pointer-events:{pointer_events};border-radius:{radius}px}}
    </style><div id=shell><div id=marker></div>
      <div id=board data-on="wheel wheelend" data-wheel="move hold" data-release=stay>
        <div id=world style="--canvas-x:{STATES[state]};--canvas-y:0">
          <i style="left:-16px;background:#e75f9ab9"></i>
          <i style="left:42px;background:#85d248bb"></i>
          <i style="left:102px;background:#d7ac4fb5"></i>
          <i style="left:169px;background:#7469ecb9"></i>
        </div>
      </div>
      <div id=toolbar style="background:{toolbar}">{chart}</div>
    </div>"""


def app(state, log_path):
    sdk = Path(os.environ["HOTTY_DIR"]) / "clients/python"
    sys.path.insert(0, str(sdk))
    from hotty import Hotty, attr, text, var

    host = Hotty()
    with Hotty.raw(), log_path.open("w", buffering=1) as log:
        def log_event(name, **values):
            print(json.dumps({"t": now(), "event": name, **values}), file=log)

        caps = host.query(2)
        if caps is None or caps.v != "0.12":
            raise Fatal("the fixture needs a hotty 0.12 terminal and Python SDK")
        size = os.get_terminal_size(0)
        host.write("\x1b[?1049h\x1b[H\x1b[?25l")
        initial = "initial" if state == "live" else state
        host.doc(SURFACE, document(initial))
        host.place(SURFACE, size.columns, size.lines, move_cursor=False, pace=True)
        log_event("placed", state=initial)
        wheels = 0
        while True:
            if not host.read(.5):
                continue
            messages, keys = host.take()
            if b"\x03" in keys or b"q" in keys:
                return
            for msg in messages:
                if msg["a"] == "err":
                    raise Fatal(f"fixture command rejected: {msg}")
                if msg["a"] != "ev" or msg["s"] != SURFACE:
                    continue
                if msg["e"] == "wheel":
                    log_event("wheel", detail=msg.body)
                    wheels += 1
                    if OVERLAY and state == "live" and wheels == 2:
                        log_event("overlay")
                        host.delta(SURFACE, attr("chart", "points", CHART[1]), text("label", "12"))
                if state == "live" and msg["e"] == "wheelend":
                    log_event("wheelend", detail=msg.body)
                    time.sleep(.25)
                    log_event("answer")
                    host.delta(SURFACE, var("world", "--canvas-x", STATES["answer"]),
                               attr("toolbar", "style", "background:#b8651bd3"))
            host.ready()


def max_difference(a, b):
    if len(a) != len(b):
        raise Fatal("screencopy size changed between compared frames")
    if a == b:
        return 0
    return max(abs(x - y) for x, y in zip(a, b))


class Capture(Rig):
    def __init__(self):
        self.rgb = None
        self.samples = None
        self.count = 0
        super().__init__(SimpleNamespace(
            settle_ms=90, timeout_ms=7000, hold_ms=0, seed=22, jitter_ms=0,
            output=None, any_display=False, builtin_keymap=True, on_demand=False,
        ))

    def on_frame(self, frame, ts, received):
        super().on_frame(frame, ts, received)
        if self.rgb is None or self.last_change == ts:
            fmt, w, h, stride = frame["shm"]
            # wl_shm ARGB/XRGB and DRM AR24/XR24 store bytes in BGR order.
            if fmt in (0, 1, 0x34325241, 0x34325258):
                red, blue = 2, 0
            elif fmt in (0x34324241, 0x34324258):  # AB24/XB24
                red, blue = 0, 2
            else:
                raise Fatal(f"unexpected capture format {fmt:#x}")
            if (w, h) != (WIDTH, HEIGHT):
                raise Fatal(f"unexpected capture buffer {frame['shm']}")
            start = frame["buf"] * self.alloc["size"]
            src = self.alloc["mm"]
            rgb = bytearray(w * h * 3)
            for y in range(h):
                row = src[start + y * stride:start + y * stride + w * 4]
                base = y * w * 3
                rgb[base:base + w * 3:3] = row[red::4]
                rgb[base + 1:base + w * 3:3] = row[1::4]
                rgb[base + 2:base + w * 3:3] = row[blue::4]
            self.rgb = bytes(rgb)
            if self.samples is not None:
                self.samples.append((ts, self.rgb))
        if self.samples is not None:
            self.count += 1

    def prepare(self):
        w, h, _ = self.out["mode"]
        if (w, h) != self.out["logical"] or w < WIDTH or h < HEIGHT:
            raise Fatal("the answer capture needs a scale-1 output containing the ROI")
        self.warm_keyboard()
        self.wl.send_timed(self.motion(270, 155))
        self.use_roi((0, 0, WIDTH, HEIGHT))
        deadline = now() + self.timeout
        offset = (3 * WIDTH + 3) * 3
        while now() < deadline:
            if max_difference(self.rgb[offset:offset + 3], MARKER) <= 1:
                if self.wait_quiet(cap=deadline):
                    return
            self.poll(20_000_000)
        raise Fatal("the fixture marker never appeared at the expected terminal origin")

    def axis(self, dx=None):
        stamp = ms_clock()
        message = self.wl.msg(self.ptr, 6, u32(stamp, 1)) if dx is None else self.wl.msg(
            self.ptr, 3, u32(stamp, 1) + fixed(dx))
        return self.wl.send_timed([self.wl.msg(self.ptr, 5, u32(1)), message, self.wl.msg(self.ptr, 4)])


def snapshot(path):
    rig = Capture()
    try:
        rig.prepare()
        path.write_bytes(rig.rgb)
    finally:
        rig.close()


def replay(out):
    rig = Capture()
    try:
        rig.prepare()
        rig.samples = [(now(), rig.rgb)]
        # Move again after mapping, so the scroll uses a pointer position
        # received by the terminal rather than the pre-map compositor position.
        rig.wl.send_timed(rig.motion(272, 155))
        rig.pump_until(now() + 50_000_000)
        for _ in range(3):
            rig.axis(12)
            rig.pump_until(now() + 85_000_000)
        stop = rig.axis()
        rig.pump_until(stop + 1_100_000_000)
        (out / "live-final.rgb").write_bytes(rig.rgb)
        frames = out / "frames"
        frames.mkdir()
        for i, (ts, rgb) in enumerate(rig.samples):
            (frames / f"{i:03d}-{ts}.rgb").write_bytes(rgb)
        intervals = [b - a for a, b in zip(rig.frame_times, rig.frame_times[1:])
                     if a >= rig.samples[0][0]]
        (out / "capture.json").write_text(json.dumps({
            "samples": rig.count, "stop": stop,
            "max_screencopy_gap_ms": round(max(intervals, default=0) / 1e6, 2),
        }))
    finally:
        rig.close()


def toolbar_edge(x, y):
    """Whether the circular toolbar edge passes through this device pixel."""
    l, t, w, h, radius = TOOLBAR
    r, b = l + w, t + h
    if not (l <= x < r and t <= y < b):
        return False
    if x < l + radius:
        cx = l + radius
    elif x >= r - radius:
        cx = r - radius
    else:
        return False
    if y < t + radius:
        cy = t + radius
    elif y >= b - radius:
        cy = b - radius
    else:
        return False
    distances = [(ex - cx) ** 2 + (ey - cy) ** 2 for ex in (x, x + 1) for ey in (y, y + 1)]
    return min(distances) < radius ** 2 < max(distances)


def verify(out, flat):
    rounded = os.environ.get("ANSWER_RECTANGULAR_TOOLBAR") != "1"
    references = {state: (out / f"{state}.rgb").read_bytes() for state in STATES}
    if len(set(references.values())) != len(references):
        raise Fatal("the CPU reference scenes must be distinguishable")
    log = [json.loads(line) for line in (out / "live.events.jsonl").read_text().splitlines()]
    ended = [e for e in log if e["event"] == "wheelend"]
    answers = [e for e in log if e["event"] == "answer"]
    if len(ended) != 1 or len(answers) != 1 or ended[0]["detail"]["translation"] != [-36, 0]:
        raise Fatal(f"fixture did not complete the expected single held pan: {ended}, {answers}")
    counts = Counter()
    failures = []
    largest = 0
    previous = -1
    errors = {}
    outside = Counter()
    rounded_channels = []
    for path in sorted((out / "frames").glob("*.rgb")):
        rgb = path.read_bytes()
        differences = {state: max_difference(rgb, ref) for state, ref in references.items()}
        state = min(differences, key=differences.get)
        difference = differences[state]
        largest = max(largest, difference)
        counts[state] += 1
        errors[state] = max(errors.get(state, 0), difference)
        ts = int(path.stem.split("-", 1)[1])
        order = list(STATES).index(state)
        channels = []
        count = 0
        rounded_errors = []
        tolerance = 0 if state == "answer" else TOLERANCE
        if difference > tolerance:
            for i, (actual, expected) in enumerate(zip(rgb, references[state])):
                delta = abs(actual - expected)
                if delta <= tolerance:
                    continue
                pixel, channel = divmod(i, 3)
                y, x = divmod(pixel, WIDTH)
                name = "RGB"[channel]
                detail = {"x": x, "y": y, "channel": name, "shown": actual, "cpu": expected}
                if (rounded and not flat and state.startswith("held-")
                        and delta <= CORNER_TOLERANCE and toolbar_edge(x, y)):
                    rounded_errors.append(detail)
                    continue
                outside[name] += 1
                count += 1
                if len(channels) < 16:
                    channels.append(detail)
        if rounded_errors:
            rounded_channels.append({"frame": path.name, "channels": rounded_errors})
        if count or order < previous or (state == "answer" and ts < answers[0]["t"]):
            failures.append({"frame": path.name, "closest": state, "channel_delta": difference,
                             "channels_outside_tolerance": count, "first_channels": channels})
        previous = order
    final = (out / "live-final.rgb").read_bytes() == references["answer"]
    capture = json.loads((out / "capture.json").read_text())
    presented = Counter()
    uploads = Counter()
    promoted_at = None
    flats = []
    for path in (out / "trace").glob("hottyterm-*.jsonl"):
        for line in path.read_text().splitlines():
            event = json.loads(line)
            if event.get("n") == "term.layer.pose":
                presented[event["a"]["phase"]] += 1
                if event["a"]["phase"] == "promote" and promoted_at is None:
                    promoted_at = event["t"]
            elif event.get("n") == "term.layer.upload" and event["a"]["phase"] in ("tiles", "patch-runs"):
                uploads[event["a"]["run"]] += event["a"]["bytes"]
            elif event.get("n") == "term.layer.upload" and event["a"]["phase"] == "flat":
                flats.append(event["t"])
    held_flats = sum(promoted_at < stamp < capture["stop"] for stamp in flats) if promoted_at else 0
    report = {**capture, "roi": [0, 0, WIDTH, HEIGHT],
              "matched_states": counts, "max_channel_delta": largest, "state_channel_delta": errors,
              "channel_tolerance": TOLERANCE,
              "rounded_toolbar_edge_tolerance": CORNER_TOLERANCE if rounded and not flat else TOLERANCE,
              "rounded_toolbar_edge_differences": rounded_channels,
              "exact_final_rgb": final, "channels_outside_tolerance": outside,
              "gtk_presentations": presented, "tile_upload_bytes": uploads, "held_flat_uploads": held_flats,
              "flat_control": flat, "invalid_frames": failures}
    print(json.dumps(report, indent=2))
    required = set(STATES)
    if OVERLAY:
        # GTK may combine the second wheel step and its overlay update.
        required.remove("held-b")
    if failures or not final or not required.issubset(counts):
        raise Fatal("the captured frames do not match a complete ordered handoff within tolerance")
    if flat:
        if presented:
            raise Fatal("the flat GTK control unexpectedly presented retained runs")
    elif not presented["promote"] or not presented["pose"]:
        raise Fatal("the capture never showed both promotion and a retained pose in GTK")
    elif OVERLAY and (presented["promote"] != 1 or held_flats or set(uploads) != {2} or not uploads[2]):
        raise Fatal("the toolbar delta must update only the above run in the same generation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    child = subs.add_parser("app")
    child.add_argument("state", choices=(*STATES, "live"))
    child.add_argument("log", type=Path)
    for action in ("snapshot", "replay", "verify"):
        sub = subs.add_parser(action)
        sub.add_argument("path", type=Path)
        if action == "verify":
            sub.add_argument("--flat", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "app":
            app(args.state, args.log)
        elif args.action == "verify":
            verify(args.path, args.flat)
        else:
            {"snapshot": snapshot, "replay": replay}[args.action](args.path)
    except (Fatal, OSError, EOFError) as err:
        print(f"answer-barrier: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
