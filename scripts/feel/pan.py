#!/usr/bin/env python3
"""Send a sustained finger-axis pan and read displayed poses on private sway."""

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import sys

from blackbox import Fatal, Rig, fixed, ms_clock, now, parse_roi, pct, r2, u32


# Quantize a colour channel for matching the same moving ink across rasterizers.
# Match two distinct textured rows to measure camera motion independently
# of overlays and clock updates.
LEVELS = bytes(sum(value >= edge for edge in (52, 94, 135, 174, 215, 243))
               for value in range(256))
LAYER_KINDS = {1: "promote", 2: "pose", 3: "tiles", 4: "patch-runs"}
PAINT_RUNS = {-1: "flat", 0: "below", 1: "moving", 2: "above"}


class Ink:
    def __init__(self, maximum):
        self.maximum = maximum
        self.templates = []

    @staticmethod
    def row(alloc, buf, y):
        _, width, _, stride = alloc["shm"]
        at = buf * alloc["size"] + y * stride
        return alloc["mm"][at:at + width * 4:4].translate(LEVELS)

    def reset(self, alloc, buf):
        _, width, height, _ = alloc["shm"]
        if width < self.maximum * 2 + 96:
            raise Fatal("the capture ROI is too narrow for the requested pan")
        choices = []
        for y in range(0, height, max(1, height // 40)):
            row = self.row(alloc, buf, y)
            for x in range(self.maximum, width - self.maximum - 95, 32):
                strip = row[x:x + 96]
                transitions = sum(a != b for a, b in zip(strip, strip[1:]))
                if transitions >= 6 and len(set(strip)) >= 3 and row.count(strip) == 1:
                    choices.append((transitions, y, x, strip))
        self.templates = []
        for _, y, x, strip in sorted(choices, reverse=True):
            if all(abs(y - previous) >= 3 for previous, _, _ in self.templates):
                self.templates.append((y, x, strip))
            if len(self.templates) == 8:
                break
        return len(self.templates) >= 2

    def pose(self, alloc, buf):
        votes = Counter()
        for y, x, strip in self.templates:
            row = self.row(alloc, buf, y)
            search = row[x - self.maximum:x + self.maximum + len(strip)]
            at = search.find(strip)
            if at >= 0 and search.find(strip, at + 1) == -1:
                votes[at - self.maximum] += 1
        order = votes.most_common(2)
        if not order or order[0][1] < 2 or (len(order) == 2 and order[0][1] == order[1][1]):
            return None
        return order[0][0]


class Pan(Rig):
    def __init__(self, args):
        self.started = now()
        self.tracker = None
        self.samples = []
        self.pose = None
        self.initial_pixels = None
        super().__init__(args)

    def pixels_hash(self):
        at = self.ref * self.alloc["size"]
        return hashlib.sha256(self.alloc["mm"][at:at + self.alloc["size"]]).hexdigest()

    def on_frame(self, frame, ts, received):
        super().on_frame(frame, ts, received)
        if self.tracker:
            changed = self.last_change == ts
            if changed:
                self.pose = self.tracker.pose(self.alloc, self.ref)
            self.samples.append((ts, self.pose, changed))

    def send_axis(self, dx=None):
        axis = 1  # horizontal scrolling
        stamp = ms_clock()
        msg = self.wl.msg(self.ptr, 6, u32(stamp, axis)) if dx is None else self.wl.msg(
            self.ptr, 3, u32(stamp, axis) + fixed(dx))
        return self.wl.send_timed([
            self.wl.msg(self.ptr, 5, u32(1)),  # axis_source(finger)
            msg,
            self.wl.msg(self.ptr, 4),  # frame
        ])

    def prepare(self):
        width, height, refresh = self.out["mode"]
        if (width, height, refresh) != (3440, 1440, self.args.refresh * 1000):
            raise Fatal(f"expected 3440x1440 at {self.args.refresh} Hz, got {self.out['mode']}")
        if self.out["logical"] != (3440, 1440):
            raise Fatal(f"the output must have scale 1, got {self.out['logical']}")
        self.warm_keyboard()
        self.wl.send_timed(self.motion(*self.args.at))
        self.use_roi(self.box(self.args.roi))
        deadline = now() + self.timeout
        tracker = Ink(math.ceil(self.args.step * self.args.leg_steps) + 10)
        while now() < deadline:
            if self.wait_quiet(cap=deadline) and tracker.reset(self.alloc, self.ref):
                self.tracker = tracker
                self.pose = 0
                self.initial_pixels = self.pixels_hash()
                return
            self.pump_until(min(deadline, now() + self.settle))
        raise Fatal("no quiet, textured canvas in the capture ROI")

    def replay(self):
        a = self.args
        inputs = []
        count = a.cycles * a.leg_steps * 2
        target = now() + 50_000_000
        for i in range(count):
            due = target + round(i * 1e9 / a.hz)
            self.pump_until(due)
            dx = a.step if i // a.leg_steps % 2 == 0 else -a.step
            ts = self.send_axis(dx)
            inputs.append(ts)
            self.stamp(ts, "rig.pan.input", {"i": i, "dx": dx, "late_ns": ts - due})
        self.pump_until(target + round(count * 1e9 / a.hz))
        release = self.send_axis()
        self.stamp(release, "rig.pan.release", {})
        self.pump_until(release + 400_000_000)
        return inputs, release


def milliseconds(ns):
    return r2(ns / 1e6)


def spread(samples):
    return {f"p{int(q * 100)}_ms": milliseconds(pct(samples, q)) if samples else None
            for q in (.5, .95)}


def intervals(samples):
    return [b - a for a, b in zip(samples, samples[1:])]


def report(rig, inputs, release):
    start = inputs[0]
    display = []
    poses = []
    sampled = []
    unrecognized = changed = visible_nonmoving = 0
    previous = 0
    for ts, x, pixels_changed in rig.samples:
        if not start <= ts < release:
            continue
        sampled.append(ts)
        if pixels_changed:
            changed += 1
        if x is None:
            unrecognized += 1
        elif x != previous:
            rig.stamp(ts, "rig.pan.pose", {"dx": x})
            previous = x
            display.append(ts)
            poses.append(x)
        elif pixels_changed:
            visible_nonmoving += 1
    duration = (release - start) / 1e9
    capture = rig.summary(False)
    final_pixels = rig.pixels_hash()
    last_frame = max((t for t, _, _ in rig.samples), default=release)
    summary = {
        "window_ns": [start, release], "inputs": len(inputs), "input_hz": len(inputs) / duration,
        "motion_seconds": round(duration, 3), "probe_wall_seconds": round((now() - rig.started) / 1e9, 3),
        "release_window_ns": [release, last_frame], "release_seconds": round((last_frame - release) / 1e9, 3),
        "input_interval": spread(intervals(inputs)),
        "displayed_poses": len(display), "displayed_poses_hz": len(display) / duration,
        "pose_interval": spread(intervals(display)),
        "pose_range_device_px": [min(poses, default=None), max(poses, default=None)],
        "sampled_frames": len(sampled), "capture_interval": spread(intervals(sampled)),
        "changed_frames": changed, "unrecognized_frames": unrecognized,
        "changed_at_same_pose": visible_nonmoving,
        "copy": capture["copies"], "output": rig.out["mode"], "load": capture["load"],
        "initial_pixels_sha256": rig.initial_pixels, "rest_pixels_sha256": final_pixels,
        "rest_matches_initial_roi": final_pixels == rig.initial_pixels,
    }
    for ts in sampled:
        rig.stamp(ts, "rig.pan.frame", {})
    if not display:
        raise Fatal("finger input never moved identifiable canvas ink")
    return summary


def presented_layers(events):
    # These timestamps are compositor presentation times, matched to the
    # frame in which GTK snapped the specific layer generation and pose.
    presented = {v["a"]["frame"]: v["t"] for v in events.get("term.presented", ())}
    poses = [(presented[v["a"]["frame"]], v["a"]) for v in events.get("term.layer.pose", ())
             if v["a"]["frame"] in presented]
    return sorted(poses, key=lambda pose: pose[0])


def covered_intervals(events, pending_updates):
    poses = presented_layers(events)
    # Program changes separate the gesture from surrounding document work.
    # Uploads are measured inside these intervals, including unexpected ones.
    barriers = sorted(v["t"] for v in events.get("blitz.handle", ()) if v["a"]["a"] != "ready")
    for (before, a), (after, b) in zip(poses, poses[1:]):
        if a["phase"] != "pose" or b["phase"] != "pose" or before >= after:
            continue
        if a["image"] != b["image"] or a["generation"] != b["generation"]:
            continue
        if any(before < end and start < after for start, end in pending_updates):
            continue
        if bisect_left(barriers, before) == bisect_left(barriers, after):
            yield before, after


def upload_bytes_by_run(events):
    phases = {}
    for event in events:
        a = event["a"]
        run = PAINT_RUNS.get(a["run"], a["run"])
        phases.setdefault(a["phase"], Counter())[run] += a["bytes"]
    return phases


def captured_intervals(poses, covered):
    # A sampled pose interval can span several adjacent presented frames.
    segments = []
    for start, end in covered:
        if segments and segments[-1][1] == start:
            segments[-1] = (segments[-1][0], end)
        else:
            segments.append((start, end))
    starts = [start for start, _ in segments]
    for before, after in zip(poses, poses[1:]):
        i = bisect_right(starts, before) - 1
        if i >= 0 and after <= segments[i][1]:
            yield before, after


def direction_intervals(pairs, reversals, capture_period):
    adjacent = []
    preserving = []
    for before, after in pairs:
        # A reversal inside the interval or within one sampled frame of it.
        i = bisect_left(reversals, before - capture_period)
        target = adjacent if i < len(reversals) and reversals[i] <= after + capture_period else preserving
        target.append(after - before)
    return {
        "adjacency_margin_ms": milliseconds(capture_period),
        "reversal_adjacent": {"intervals": len(adjacent), **spread(adjacent)},
        "direction_preserving": {"intervals": len(preserving), **spread(preserving)},
    }


def motion_work(events, windows):
    starts = [a for a, _ in windows]

    def during(name):
        for event in events.get(name, ()):
            i = bisect_right(starts, event["t"]) - 1
            if i >= 0 and event["t"] < windows[i][1]:
                yield event

    uploads = Counter()
    for event in during("term.layer.upload"):
        uploads[event["a"]["phase"]] += event["a"]["bytes"]
    raster = [event["dur"] for event in during("blitz.feedback.run_raster")]
    return {
        "intervals": len(windows),
        "wall_ms": milliseconds(sum(b - a for a, b in windows)),
        "blitz_resolves": sum(1 for _ in during("blitz.resolve")),
        "blitz_paints": sum(1 for _ in during("blitz.paint")),
        "blitz_run_rasters": len(raster),
        "blitz_run_raster_duration": spread(raster),
        "terminal_draw_entries": sum(1 for _ in during("term.draw")),
        "terminal_redraw_path_calls": sum(1 for _ in during("term.upload")),
        "terminal_frame_imports": sum(1 for _ in during("term.snapshot")),
        "store_bytes": sum(event["a"]["n"] for kind in (
            "term.layer.store_copy", "term.layer.store_flat_copy") for event in during(kind)),
        "gl_upload_bytes": sum(uploads.values()),
        "gl_upload_bytes_by_phase": dict(uploads),
    }


def document_updates(events, start, end, poses):
    deltas = sorted(v["t"] for v in events.get("blitz.handle", ()) if v["a"]["a"] == "delta")
    if not any(start <= t < end for t in deltas):
        return None, []
    stages = sorted((v for v in events.get("term.feedback", ()) if v["a"]["kind"] != 2),
                    key=lambda v: v["t"])
    presented = presented_layers(events)
    wheel_ends = sorted(v["t"] for v in events.get("prog.wheel", ()) if v["a"].get("end"))
    next_wheel_end = next((t for t in wheel_ends if t >= end), end)
    details = []
    windows = []
    pending = []
    response = []
    publication = []
    presentation = []
    for at, following in zip(deltas, deltas[1:] + [next_wheel_end]):
        if not start <= at < end:
            continue
        until = min(following, next_wheel_end)
        j = bisect_right(poses, at)
        next_pose = poses[j] if j < len(poses) else None
        if next_pose is not None:
            response.append(next_pose - at)
        stage = next((v for v in stages if at <= v["t"] < until), None)
        detail = {
            "at_ms": milliseconds(at - start),
            "next_captured_pose_ms": milliseconds(next_pose - at) if next_pose is not None else None,
        }
        visible = None
        if stage is not None:
            a = stage["a"]
            delay = stage["t"] - at
            publication.append(delay)
            visible = next((t for t, pose in presented if stage["t"] <= t < until
                            and pose["generation"] == a["generation"]
                            and pose["sequence"] >= a["sequence"]), None)
            if visible is not None:
                presentation.append(visible - at)
            # The prior poses can still present while the delta is being applied.
            # If GTK did not report its presentation, end at the next command.
            pending.append((at, min(end, visible if visible is not None else until)))
            detail.update(
                feedback=LAYER_KINDS.get(a["kind"], a["kind"]), generation=a["generation"],
                sequence=a["sequence"], publication_ms=milliseconds(delay),
                presentation_ms=milliseconds(visible - at) if visible is not None else None,
            )
        details.append(detail)
        windows.append((at, max(at, next_pose or at, visible or at)))
    # Include the captured interval crossing a command and all intervals up
    # to the presentation that first includes the corresponding change.
    nearby = [after - before for before, after in zip(poses, poses[1:])
              if any(before < end and start < after for start, end in windows)]
    return {
        "count": len(details),
        "next_captured_pose": spread(response),
        "feedback_publications": len(publication), "feedback_publication": spread(publication),
        "feedback_presentations": len(presentation), "feedback_presentation": spread(presentation),
        "nearby_pose_intervals": len(nearby), "nearby_pose_interval": spread(nearby),
        "longest_nearby_interval_ms": milliseconds(max(nearby)) if nearby else None,
        "updates": details,
    }, pending


def release_presentation(events, end):
    wheel_ends = sorted(v["t"] for v in events.get("prog.wheel", ()) if v["a"].get("end") and v["t"] >= end)
    retained = presented_layers(events)
    if not wheel_ends:
        return None
    last_retained = retained[-1][0] if retained else None
    wheel_end = wheel_ends[0]
    presented = {v["a"]["frame"]: v["t"] for v in events.get("term.presented", ())}
    flat_uploads = [v for v in events.get("term.layer.upload", ()) if v["a"]["phase"] == "flat"]
    flats = sorted(presented[v["a"]["frame"]] for v in flat_uploads if v["a"]["frame"] in presented)
    # The terminal can submit the full frame before the application sees wheelend.
    settled = next((t for t in flats if last_retained is not None and t > max(end, last_retained)), None)
    after_wheelend = next((t for t in flats if t >= wheel_end), None)
    submitted = min((v["t"] for v in flat_uploads if v["t"] >= end), default=None)
    return {
        "wheelend_ms": milliseconds(wheel_end - end),
        "last_retained_frame_ms": milliseconds(last_retained - end) if last_retained is not None else None,
        "first_flat_upload_ms": milliseconds(submitted - end) if submitted is not None else None,
        "first_flat_after_retained_ms": milliseconds(settled - end) if settled is not None else None,
        "first_flat_after_wheelend_ms": milliseconds(after_wheelend - wheel_end) if after_wheelend is not None else None,
    }


def summarize(round_dir):
    with (round_dir / "pan.jsonl").open() as stream:
        summary = next(record["summary"] for line in stream if "summary" in (record := json.loads(line)))
    start, end = summary["window_ns"]
    events = {}
    release_events = Counter()
    release_records = {}
    wheel_ends = 0
    peak_gl = None
    peak_store = None
    release_end = summary.get("release_window_ns", [end, end])[1]
    summary.setdefault("motion_seconds", round((end - start) / 1e9, 3))
    summary.setdefault("release_seconds", round((release_end - end) / 1e9, 3))
    for path in (round_dir / "trace").glob("*.jsonl"):
        with path.open() as stream:
            for line in stream:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue  # the writer may be stopped during its last line
                if event.get("n") == "term.layer.gl_memory":
                    peak_gl = max(peak_gl or 0, event["a"]["resident_bytes"])
                elif event.get("n") == "term.layer.store_peak_bytes":
                    peak_store = max(peak_store or 0, event["a"]["n"])
                if "t" in event and event["t"] < end and event["t"] + event.get("dur", 0) >= start:
                    events.setdefault(event["n"], []).append(event)
                elif end <= event.get("t", 0) <= release_end:
                    release_events[event["n"]] += 1
                    release_records.setdefault(event["n"], []).append(event)
                    if event["n"] == "prog.wheel" and event.get("a", {}).get("end"):
                        wheel_ends += 1

    def durations(name):
        return [v["dur"] for v in events.get(name, ()) if "dur" in v]

    def counter(name, field):
        return [v["a"][field] for v in events.get(name, ()) if field in v.get("a", {})]

    renders = sorted((v["t"], v["t"] + v.get("dur", 0)) for v in events.get("term.render", ()))
    def render_work(stamp):
        frames = [start] + sorted({v["t"] for v in events.get(stamp, ()) if v["t"] > start})
        return [sum(max(0, min(stop, after) - max(begin, before)) for begin, stop in renders)
                for before, after in zip(frames, frames[1:])]

    work = render_work("rig.pan.frame")
    pose_work = render_work("rig.pan.pose")
    display = summary["displayed_poses"]
    uploads = counter("term.layer.upload", "bytes")
    gpu_copies = counter("term.layer.upload", "gpu_copy_bytes")
    uploads_by_phase = Counter()
    for event in events.get("term.layer.upload", ()):
        args = event.get("a", {})
        uploads_by_phase[args.get("phase", "unknown")] += args.get("bytes", 0)
    store = counter("term.layer.store_copy", "n")
    store_flat = counter("term.layer.store_flat_copy", "n")
    poses = sorted(v["t"] for v in events.get("rig.pan.pose", ()))
    inputs = sorted((v["t"], v["a"]["dx"]) for v in events.get("rig.pan.input", ()))
    reversals = [t for (_, prior), (t, dx) in zip(inputs, inputs[1:]) if (prior < 0) != (dx < 0)]
    captures = intervals(sorted(v["t"] for v in events.get("rig.pan.frame", ())))
    capture_period = pct(captures, .5) if captures else None
    timing_events = {name: [*events.get(name, ()), *release_records.get(name, ())]
                     for name in ("blitz.handle", "prog.wheel", "term.feedback", "term.layer.pose",
                                  "term.layer.upload", "term.presented")}
    updates, pending_updates = document_updates(timing_events, start, end, poses)
    covered = list(covered_intervals(events, pending_updates))

    hwm = round_dir / "peak-rss.txt"
    summary["traces"] = {
        "term_render_calls": len(renders),
        "term_render_per_call": spread(durations("term.render")),
        "term_render_per_sampled_frame": spread(work),
        "samples_with_zero_render": work.count(0),
        "term_render_per_pose_interval": spread(pose_work),
        "pose_intervals_with_zero_render": pose_work.count(0),
        "terminal_draw_entries": len(events.get("term.draw", ())),
        "terminal_redraw_path_calls": len(events.get("term.upload", ())),
        "terminal_frame_imports": len(events.get("term.snapshot", ())),
        "blitz_wheel_batches": len(events.get("blitz.wheel", ())),
        "terminal_lock_waits": len(durations("term.lock")),
        "terminal_lock_wait": spread(durations("term.lock")),
        "terminal_lock_total_ms": milliseconds(sum(durations("term.lock"))),
        "blitz_resolves": len(events.get("blitz.resolve", ())),
        "blitz_paints": len(events.get("blitz.paint", ())),
        "blitz_run_rasters": len(events.get("blitz.feedback.run_raster", ())),
        "blitz_run_raster_duration": spread(durations("blitz.feedback.run_raster")),
        "producer_events": dict(Counter(LAYER_KINDS.get(kind, kind) for kind in counter("term.feedback", "kind"))),
        "presenter_events": dict(Counter(counter("term.layer.pose", "phase"))),
        "store_copy_bytes": sum(store + store_flat) if store or store_flat else None,
        "store_flat_copy_bytes": sum(store_flat) if store_flat else None,
        "store_feedback_copy_bytes": sum(store) if store else None,
        "gl_upload_bytes": sum(uploads) if uploads else None,
        "gl_upload_bytes_by_phase": dict(uploads_by_phase),
        "gl_upload_bytes_by_phase_and_run": upload_bytes_by_run(events.get("term.layer.upload", ())),
        "gl_upload_bytes_per_pose": sum(uploads) / display if uploads else None,
        "gl_gpu_copy_bytes": sum(gpu_copies) if gpu_copies else None,
        "peak_gl_resident_bytes": peak_gl,
        "peak_feedback_store_bytes": peak_store,
        "peak_terminal_rss_bytes": int(hwm.read_text()) * 1024 if hwm.is_file() else None,
    }
    summary["release_trace_calls"] = {key: release_events[key] for key in (
        "term.render", "term.draw", "term.upload", "term.snapshot", "blitz.resolve", "blitz.paint", "term.feedback",
        "term.layer.store_copy", "term.layer.store_flat_copy", "term.layer.upload", "term.layer.pose",
    )}
    summary["release_wheelends"] = wheel_ends
    summary["release_gl_upload_bytes_by_phase_and_run"] = upload_bytes_by_run(
        release_records.get("term.layer.upload", ()))
    if updates:
        summary["document_update_timing"] = updates
    if pending_updates:
        summary["document_update_work"] = motion_work(events, pending_updates)
    release = release_presentation(timing_events, end)
    if release:
        summary["release_presentation"] = release
    if capture_period is not None:
        summary["pose_intervals_by_direction"] = direction_intervals(zip(poses, poses[1:]), reversals, capture_period)
    if covered:
        shown = list(captured_intervals(poses, covered))
        summary["covered_motion"] = {
            **motion_work(events, covered),
            "captured_pose_intervals": len(shown),
            "captured_pose_interval": spread([b - a for a, b in shown]),
        }
        if capture_period is not None:
            summary["covered_motion"]["pose_intervals_by_direction"] = direction_intervals(
                shown, reversals, capture_period)
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--at", type=float, nargs=2, default=(1720, 720))
    p.add_argument("--roi", type=parse_roi, default=parse_roi("900,450,640,220"))
    p.add_argument("--refresh", type=int, default=144)
    p.add_argument("--hz", type=int, default=240)
    p.add_argument("--step", type=float, default=3)
    p.add_argument("--leg-steps", type=int, default=16)
    p.add_argument("--cycles", type=int, default=45)
    p.add_argument("--summarize", type=Path, help="combine a round's captured poses with its traces")
    p.set_defaults(settle_ms=250, timeout_ms=10000, hold_ms=30, seed=22, jitter_ms=0,
                   output=None, any_display=False, builtin_keymap=True, on_demand=False,
                   scenario="feedback-pan", json=True)
    args = p.parse_args()
    if args.summarize:
        print(json.dumps(summarize(args.summarize), indent=2))
        return 0
    if not math.isfinite(args.step) or min(args.hz, args.step, args.leg_steps, args.cycles, args.refresh) <= 0:
        p.error("refresh, input rate, step, leg steps and cycle count must be positive")
    if not os.environ.get("WAYLAND_DISPLAY"):
        p.error("set WAYLAND_DISPLAY to the private headless display")
    rig = None
    try:
        rig = Pan(args)
        rig.prepare()
        inputs, release = rig.replay()
        print(json.dumps({"summary": report(rig, inputs, release)}), flush=True)
    except (Fatal, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr, flush=True)
        return 2
    finally:
        if rig:
            rig.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
