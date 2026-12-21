# Performance

This page covers what a hotty surface costs hottyterm in CPU, the changes of
2026-10-10 that lowered that cost, what was tried and dropped, and how to
measure it again. The work spans this fork and
[hotty-blitz](https://github.com/neuroplastio/hotty-blitz), whose changes
reach a release through [`hotty-blitz-ref`](../hotty-blitz-ref). The research
behind it, which also weighed GPU rendering, is neuroplastio's research note
R-5. How long an input takes to reach the screen is
[feel.md](feel.md).

## Transition performance plan

Aim for one distinct pose per refresh during continuous movement. At 60 Hz
the budget is 16.67 ms, at 120 Hz it is 8.33 ms. On a real display, target
fewer than 1% missed refreshes and p95 input-to-presentation below two
refresh intervals. Track first movement, steady motion and settling
separately. A GTK snapshot counts work submitted by the host. Only
presentation feedback or a display recording can confirm what was shown.

The desktop swipe moves two panes by sending HTML deltas. GTK can reuse
textures for a pair of sliding panes. Resizing and reflow still need CPU
painting. A 0.13 motion stage uses a separate path with host-local timing
and retained GTK textures. Its software compositor remains available.

### Order of work

1. **Remove redundant pixel copies** (patch 0051, results below). Keep the
   buffer that the presenter holds immutable. Skip a stale rectangle only
   when a single new write covers all of it. This applies to the layer store
   and to the Wayland shared-memory buffers.
2. **Trace and coalesce burst paints** (patch 0052). Correlate input, application
   output, PTY arrival, layout, paint, copy, upload and presentation by pose.
   Compare a live swipe with replay of the same deltas. If input or the app
   is late, address that before tuning rasterization. For superseded work,
   apply deltas in order and paint the latest pose when timing permits. Keep
   start, release, cancellation, final state and replies. Verify a reversal
   through zero, a hold and a single commit on release.
3. **Move translation to the GPU** (patch 0056 for GTK translations).
   Extend the existing retained feedback
   layers to two independently moving panes. Cache their pixels once, then
   send fractional transforms, clips, opacity and stacking order to the
   presenter. Start with simple clipped translations in GTK. Compare with
   the flat path and keep it for unsupported effects. Invalidate on content,
   geometry, font, theme or scale change. Bound cache memory and release
   unused textures. The steady-state target is zero full-pane rasterizations,
   copies or uploads for a transform alone.
4. **Reuse those layers for local motion stages and native cells** (0057 on GTK). Capture
   visible cells once on the GPU, animate the snapshot and return to the
   live grid at rest without resizing the PTY. Keep live docks outside the
   moving region interactive. Verify paint bounds, hit testing, focus and
   cancellation before using stages over an inset desktop. Track any new
   containment semantics separately from renderer optimizations. Verify
   the same cases on Metal.

Ship each improvement separately after `make check`, visual comparisons
and alternating runs against the prior build. Record p50/p95 times, bytes
copied, per-thread counters, display rate, scale and load. Include 1× and
2×, horizontal and vertical reversals, small dashboard updates and a busy
terminal behind the overlay. Keep a fallback or revert the individual
patch if it changes pixels, drops gesture boundaries or regresses cadence.

### Docked overview on GTK

The inset overview is a regular HTML surface. A style delta with translation
and uniform scale identifies a possible camera. Blitz compares the paint
commands at a common transform. It keeps visible 512-pixel tiles, gives
each an extra pixel for linear sampling and clips their edges to disjoint
rectangles. The compositor transforms those tiles while the document stays
at the current pose for hit testing. A repeating gradient can use one
interior block across the background. Fixed controls have separate images.

At rest a 120 ms timer requests a fresh flat paint at the final scale.
Unsupported effects, a rejected scene, moving beyond the recorded margin
or the memory limit also return to a full paint. During motion scaled text
can soften and repeated dots can round to adjacent pixels. Set
`HOTTY_CAMERA_LAYERS=0` to compare with flat rendering. This needs the
v4 presenter and makes no change to PLX input, pacing or the 0.13 wire.

Three alternating pairs on Yaga used PLX desktop ee4a66cba, 25 coloured
pods, a visible navigation stripe and the same four 1.5 s pan and pinch
gestures as the stage experiment below. At 2400×1500, scale 2, 60 Hz,
load 1.4–2.5, the table gives mean process counts over the trial, total
layer-store copies over twelve gesture windows and pooled p50 / p95 times
in ms. Render calls under 50 µs are excluded. The output interval measures
damage in the headless compositor. It cannot count distinct visible poses.

| Camera | Instructions | CPU time | Copies | Host render | Output interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Flat | 55.55 billion | 7.47 s | 12.03 GB | 3.27 / 11.19 | 16.17 / 16.49 |
| Tiled | 9.76 billion | 2.17 s | 0.95 GB | 2.49 / 7.56 | 16.14 / 16.31 |

The flat case already sustained the headless display rate. Two tiled pan
intervals out of 1,100 output intervals exceeded 25 ms (50 and 62 ms).
First-use uploads and switching back to flat paint still cost time.
A separate GTK fixture compared a pan, zoom and reversal with the flat
path. The settled PNGs were byte-identical.

At 1200×750, scale 1, a single pair had 1.08 GB / 106 MB copied.
Render p50 rose from 0.68 to 2.39 ms and p95 fell from 8.15 to 5.61 ms.
The flat path includes cheap calls to drain queued work. The tiled path
does its recording and presentation together. The p95 presentation
interval stayed at 16.3 ms.

### Retained views on Metal

Patch 0058 uses the v4 presenter on macOS. A complete snapshot from the
layer store pins its source buffers. The presenter uploads each unique
visible buffer once to an sRGB IOSurface and shares it between views.
Core Animation positions the images inside clipped layers. A pose alone
changes layer geometry and opacity. Changed buffers still cost a CPU
format conversion and upload. The terminal requests a flat frame if a
scene cannot be installed.

At rest a transparent rectangle exposes native cells. On the first moving
frame a Metal blit takes the bound rectangle from the presented terminal
texture into its own Display P3 target. The presenter waits for that
one blit, then reuses the result, including across a switch to an HTML
source during a reversible drag. Returning to live cells drops the
snapshot. This does not resize the PTY or change how programs write text.

`HOTTY_TRACE` records `term.metal.pose` (layer count),
`term.metal.upload` and `term.metal.freeze` (bytes), and
`term.metal.reject` (image ID). Use `HOTTY_STAGE_LAYERS=0` to compare
with software composition. `HOTTY_NATIVE_CELLS=0` disables the cells
capability independently. The PLX gesture zones on GTK are separate.

### Retained stage textures on GTK

Patch 0057 negotiates version 4 of the hotty-blitz feedback presenter.
This is a host interface change. Applications still use Hotty 0.13.
Set `HOTTY_STAGE_LAYERS=0` at launch to compare with the software path.

GTK keeps a texture per visible source revision. Camera movement,
clipping, scaling, opacity and reordering can all reuse it. Repeated
views share the texture. A source leaving the viewport can stay cached
for up to 192 updates within 32 MiB of the 192 MiB feedback store.
Newly visible sources and changed revisions can still cost a paint,
copy and upload. Initial placement, live cell holes, older libraries
and rejected updates use complete frames.

The terminal already took a GPU snapshot on the first moving frame.
GTK now draws it in the same list as the document views and retains
it through the switch to a document at 65% progress. Reversing restores
the original snapshot even if the PTY kept writing. At rest the live
grid reappears. No PTY resize is needed.

This applies to `motion=1`. A regular HTML surface with CSS pan and
zoom, including the docked PLX overview, takes a different path.
Patch 0057 leaves input routing, inset containment and Metal unchanged.

#### Stage measurements on 2026-12-20 and 2026-12-21

To repeat the camera test with the Python SDK, unpack the previous
release and run this against the new build on the same machine.

```sh
PERF_EXAMPLE=stage PERF_WARMUP=2 PERF_SECS=6 scripts/perf.sh 3 \
    before=/path/to/unpacked/hottyterm after=/path/to/build
```

The program shows 25 source documents and sends a new camera target
once a second. The host interpolates for one second. In three alternating
pairs at load 20–24, process instructions fell from 57–113 billion per
six seconds on db40469 to 572–581 million. On the new path the main GTK
thread accounted for 464–477 million. The amount of work the old build
could finish varied with load. These counts measure CPU work over time,
not frames displayed. A separate trace found one upload per card and no
further uploads over 189 stage updates.

For the gesture test on Yaga, a disposable PLX desktop trial client
forced a full-screen stage in a 25-pod forest with coloured terminal
output. Each trial panned out and back, pinched to 58% of the starting
scale and back, then repeated both. Each gesture lasted 1.5 s at 100
input samples/s. The headless Wayland display ran at 60 Hz. Host render
times exclude calls under 50 µs. The frame intervals come from headless
compositor output damage. GTK's presentation log alone missed some
partial redraws during pan. Neither measure proves distinct images on
a physical screen. Copies count bytes in the terminal layer store.

Three alternating pairs at 2400×1500, scale 2, load 7–13. Times are
pooled p50 / p95 in ms across all twelve gesture windows per build.

| Build | Host render | Output interval | Layer copies | Texture uploads |
| --- | --- | --- | ---: | ---: |
| db40469 | 12.95 / 18.27 | 16.22 / 18.09 | 17.64 GB | 0 |
| 0057 | 0.08 / 0.57 | 16.03 / 16.06 | 57.78 MB | 57.78 MB |

The old path used Wayland shared memory. The new path painted and
uploaded newly visible and updated sources. The second pan in each
trial needed zero paints, copies or uploads, down from 4.22 GB of
layer copies across those three pans. For the ten seconds from the
first pan, terminal instructions fell from 516–597 billion to 892–955
million. Most of the old cost was on the painting workers. A separate
1× pair at 1200×750 on the development machine gave host render times
of 5.86 / 10.30 and 0.12 / 0.36 ms respectively.

A separate 2× native-grid drag crossed into a replacement document,
reversed and released while the shell changed colour. Layer copies fell
from 661.5 to 13.7 MB and uploads from 544.8 to 13.7 MB including the
return to a live grid. At both scales, the capture before the PTY update
matched the capture after it and the one at the same pose on reversal. The new colour appeared on
release. Five solid-colour captures with clips, overlapping views, a
shared source and opacity matched software pixel for pixel. Scaled
text edges can differ with GPU sampling. Both mixed combinations of
old and new libraries and terminals reproduced the old flat captures.

### Retained pane textures on GTK

Patch 0056 asks hotty-blitz for version 3 of its feedback presenter.
Version 2 and version 1 remain available. Set `HOTTY_PANE_LAYERS=0`
before launching a new process to compare with the flat path.

Two style changes can move adjacent, clipped siblings the size of their
surface. Blitz resolves the document, records both panes at the origin
and restores their actual positions for hit testing. It verifies the
paint order and compares the commands with the previous frame. GTK
receives a background and two textures on promotion. Subsequent poses
carry two absolute offsets in device pixels. The placement clips all
three textures. At 646×1320 the initial three RGBA8 images cost 10.23 MB.
Blitz limits the three images together to 128 MiB before allocation.
The presenter also checks its store and device limits.

Changing content or geometry, a shared effect, an extra foreground
element or a rejected pose returns to a full frame. In particular,
entering a level can resize the panes and move the controls. That case
still paints on the CPU. The application still sends the deltas.
Camera zoom, stage composition and native cell snapshots are separate.

#### Measurements on 2026-12-20

Compared the published `8c37bee` with 0056 in three alternating pairs
on headless Wayland at 2400×1500, scale 2, nominally 60 Hz. Replayed
the same 646×1320 child transition for three seconds per input rate per
run, after promotion. Times are pooled p50 / p95 in ms. Render times
exclude calls shorter than 50 µs. A GTK presentation can repeat a pose.

| Updates/s | Build | Deltas | CPU paints | Layer store copies | Host render | GTK presentation interval |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 60 | 8c37bee | 540 | 535 | 1.79 GB | 2.48 / 10.12 | 16.29 / 32.45 |
| 60 | 0056 | 540 | 0 | 0 | 0.90 / 2.01 | 16.05 / 16.12 |
| 120 | 8c37bee | 1,080 | 651 | 2.02 GB | 2.31 / 18.84 | 16.25 / 33.16 |
| 120 | 0056 | 1,080 | 0 | 0 | 0.67 / 1.45 | 16.04 / 16.11 |

No texture uploads during steady movement. The previous path could use
Wayland shared memory, so its cost appears under copies. Load varied
during replay. Each of 30 held screenshot comparisons differed by at
most one level per 8-bit channel, including the final frame after a
burst. The query after the burst got its reply in all runs. The new
terminal with the previous library and the previous terminal with
the new library both reproduced all ten flat screenshots exactly.
Moving one quarter of a device pixel at a time through two pixels
produced nine distinct frames. Returning to the first and third
positions reproduced each image exactly.

A live pinned split with two children passed reversal through zero,
pause, cancellation, merged stop and single visit checks at 1× and 2×.
For the vertical reversal at 2×, host render time fell from 2.68 / 3.80
to 0.60 / 3.41 ms. GTK presentation intervals were 16.39 / 16.52 and
16.20 / 16.33 ms. The initial document still painted once. This test
shows more time available per frame on a display already near 60 Hz.

During a separate 120 Hz stress test the machine was also building
the Rust workspace. With 360 deltas in three seconds and 35 lines of
colored terminal text changing behind the panes at each step, the
previous build painted 306 frames and copied 839 MB into the store.
The candidate emitted 359 poses and GTK recorded 334 pose draws, with
no new pane paints, copies or uploads. The p95 interval between those
draws was 16.19 ms. At 120 Hz the budget is 8.33 ms, so the test still
missed refreshes. Draws count submitted work. We did not measure
distinct displayed frames on a physical monitor.

Repeating the busy test after the Rust build finished, the pinned GTK
build submitted 359 pose draws for 360 updates, with p50 / p95 draw
intervals of 8.01 / 8.42 ms. Host render time fell from 2.38 / 2.85
to 0.51 / 0.82 ms and pane copies from 1.23 GB to zero. With the
underlying grid idle it submitted all 360 poses at 8.03 / 8.19 ms.

For CPU cost use the public two-pane overlay benchmark, with paths to
both builds and the Hotty checkouts as below.

```sh
PERF_EXAMPLE=overlay OVERLAY_WIRE=plain OVERLAY_HZ=120 \
    PERF_WARMUP=2 PERF_SECS=6 scripts/perf.sh 3 \
    base=/path/to/8c37bee/zig-out new=/path/to/0056/zig-out
```

Over three alternating pairs the six-second instruction count fell
from 12.03–14.88 billion to 3.22–3.27 billion, down 77% by the means.
Load was 4.26–4.46 in the first two pairs and 11.84–13.46 in the third.
In the first pair the busiest paint thread and raster workers together
went from 7,229 to 147 million instructions. GTK rose from 202 to 237
million and the renderer from 50 to 76 million.

A separate dashboard control used two alternating pairs of five-second
runs. Instruction counts were 1.87–1.94 billion before and 1.77–1.82
billion after. Load ranged from 27.93 to 34.80, and CPU time varied
from 0.55 to 0.76 s across the four runs.

### Burst scheduling, 2026-12-20

Patch 0052 lets the GTK paint thread wait briefly for a second update
to the same image. All bytes still go through both parsers. The host
applies every operation in order, sends the replies and paints the latest
state. Input, another paint request or a timeout can end the wait. The
thread releases the terminal mutex while it waits. The final pose needs
no further input to become visible.

The hint is intentionally narrow. It accepts one short, complete delta
per read with the action and surface first, optionally inside synchronized
output with cursor controls. It excludes acknowledgements, retained
feedback layers, bound cells, backdrops, mixed text and split commands.
The first request paints immediately. With a recent GTK snapshot, the host
looks for updates closer together than three quarters of a refresh. It
allows time for the previous paint cost, at least 4 ms for asynchronous
work, and 2 ms for dispatch and drawing. If two paints plus that margin would
use the entire refresh, the host skips the wait. It waits early if a second pose
would fit, or late if the next refresh is already out of reach and a pose
is in flight. A second delta releases the wait immediately. The monitor
rate bounds the GTK estimate, which can read 60 Hz on a 120 Hz output.

#### Live swipe

Compared `c98408b` with 0052, both using hotty-blitz `257e73b`.
A disposable PLX profile had a parent and two children in a pinned
split. Both builds used the same private input adapter to drive GTK
touch and trackpad gestures. The public builds omit the private adapter.
On headless Wayland at 2400×1500 and scale 2, the fixture sent 72 touch moves
over about 365 ms, first left then back. The program sent roughly
40 poses during that time. The trackpad generally delivered movement
at the display rate or slower.

The rig matched cumulative input positions to outgoing HTML transforms
and traced their arrival, paint and delivery. It associated the latest
overlay buffer attached before each compositor output commit with that
commit. The counts include only commits with a fresh buffer. The latency
estimates run from the gesture report at the application to that output
commit, using positions that could be matched. These exclude hardware
input delay and physical scanout. A GTK snapshot alone cannot tell
whether a new overlay was shown.

Three alternating pairs ran at each display rate, using both build orders.
Totals cover the movement windows, including the initial overlay paint.
Times in ms are pooled p50 / p95. Run boundaries and input batching
differ slightly.

| Touch, 2× | Paints | Output commits with a fresh overlay | Interval | Estimated latency |
| --- | ---: | ---: | --- | --- |
| 60 Hz, c98408b | 121 | 63 | 16.32 / 16.78 | 14.03 / 19.62 |
| 60 Hz, + 0052 | 94 | 63 | 16.30 / 16.60 | 14.20 / 20.19 |
| 120 Hz, c98408b | 120 | 111 | 8.20 / 16.49 | 13.22 / 18.11 |
| 120 Hz, + 0052 | 121 | 110 | 8.23 / 16.51 | 13.71 / 18.03 |

The 60 Hz touch runs saved 22% of overlay paints with the same number
of fresh buffers reaching the output. Median estimated latency rose by
0.17 ms and p95 rose by 0.57 ms. The trackpad vertical swipe delivered
69 and 68 fresh updates across the three runs, respectively. Neither
input showed a sustained FPS gain. One attempt hit a notification over
the header and was repeated after verifying that the notification had
received the scroll events.

At 120 Hz the tighter budget bypassed the wait in all three trials.
At 1×, a separate 60 Hz touch run used 29 paints instead of 40 for 21
fresh overlay updates on each build. Both builds passed hold, reversal
through zero, cancellation and single-visit checks at both scales.

#### Production build

Replayed the recorded 1672×1320 overlay without the input adapter,
three alternating runs per build on a 60 Hz headless display at 2×.
Each input rate ran for three seconds per run.

| Input | Deltas handled on each build | Paints before → after | Layer store GB before → after | GTK presentations before → after |
| --- | ---: | --- | --- | --- |
| 60 Hz | 540 | 540 → 540 | 4.77 → 4.77 | 539 → 540 |
| 120 Hz | 1,080 | 1,080 → 758 | 9.53 → 6.68 | 555 → 553 |

At the faster rate total time in `blitz.paint` fell from 2.84 s to
2.16 s. GTK presentation intervals were 16.19 / 16.51 ms before and
16.17 / 16.36 ms after (p50 / p95). Ten held screenshot checkpoints
matched across all six runs, including the final frame after stopping
input. A separate stress run handled all 3,864 deltas at nine rates from
120 to 240 Hz, settled to the expected images and answered the query
following the burst.

The Python SDK automatically stamps `ack=0` even for this unpaced
surface. Keep it as a control. To reproduce the desktop sender's
unacknowledged deltas, run the following in a hottyterm checkout with
`HOTTY_DIR` and `HOTTY_BLITZ_DIR` set.

```sh
PERF_EXAMPLE=overlay OVERLAY_WIRE=plain OVERLAY_HZ=120 \
    PERF_WARMUP=2 PERF_SECS=6 scripts/perf.sh 3 \
    base=/path/to/c98408b/zig-out new=/path/to/new/zig-out
```

Untraced means from three alternating pairs at load 1.98–3.75, per
six seconds after two seconds of warm-up. The display ran at 60 Hz.

| Workload | User instructions (M) | User cycles (M) | CPU seconds |
| --- | ---: | ---: | ---: |
| Plain 120 updates/s | 21,276 → 14,246 | 16,954 → 11,345 | 5.95 → 4.00 |
| Plain 60 updates/s | 10,741 → 10,742 | 9,250 → 9,489 | 3.31 → 3.43 |
| SDK 120 updates/s | 21,281 → 21,268 | 16,451 → 16,070 | 5.95 → 5.61 |
| SDK 60 updates/s | 10,731 → 10,719 | 8,448 → 8,371 | 3.08 → 3.00 |
| Dashboard | 1,930 → 1,943 | 1,993 → 2,125 | 0.76 → 0.76 |

The fast plain stream saved 33% of instructions. Every other workload
changed by under 1% in instructions and had overlapping CPU time ranges.
At 60 updates/s plain CPU time rose by 0.12 s on average. The benefit
depends on the sender outrunning the display.

### First measurement, 2026-12-20

Compared `ed37622` and that build with 0051, both with hotty-blitz
`257e73b`, on a headless 2400×1500 Wayland display at 2×. Replayed a
recorded PLX overlay independently of its application, three alternating
runs per build, three seconds per input rate per run. Each 1672×1320
RGBA image is 8,828,160 bytes. Times below are pooled across runs.

| Input | Layer store median bytes, before → after | Store p50 / p95 (ms) | GTK snapshot interval p50 / p95 (ms) |
| --- | --- | --- | --- |
| 60 Hz | 17,656,320 → 8,828,160 | 1.035 / 1.394 → 0.540 / 0.829 | 16.65 / 22.10 → 16.68 / 21.79 |
| 120 Hz | 17,656,320 → 8,828,160 | 1.034 / 1.535 → 0.527 / 0.755 | 16.18 / 16.45 → 16.17 / 16.43 |

All six held screenshot checkpoints matched byte for byte across the
six runs. The store counter excludes the Wayland copy. The 120 Hz input
still produced about 60 snapshots/s on this display. The store saved
about half a millisecond per update. Cadence barely moved. The isolated
replay did not reproduce the low FPS reported in the full application.

For a public equivalent workload, use the two-pane reversing slide with
the Hotty 0.13 Python SDK. Pass two build directories containing
`bin/hottyterm` and set `HOTTY_DIR` to the protocol checkout.

```sh
PERF_EXAMPLE=overlay PERF_WARMUP=2 PERF_SECS=6 scripts/perf.sh 3 \
    new=/path/to/new/zig-out old=/path/to/old/zig-out
```

With tracing off, 60 updates/s and load 2.19–2.75, the three alternating
rounds averaged the following per six seconds.

| Build | User instructions | User cycles | CPU time |
| --- | ---: | ---: | ---: |
| ed37622 | 10,896 M | 9,193 M | 3.31 s |
| + 0051 | 10,742 M | 9,032 M | 3.36 s |

Instructions fell 1.4%. Cycle and CPU time ranges overlapped. This is
a measured reduction in memory traffic with little change to total cost.
Set `OVERLAY_HZ=120` for the faster feed. Run separately with
`HOTTY_TRACE` pointing to a directory to examine
`term.layer.store_flat_copy` and `term.snapshot`.

## Dashboard baseline

The test case is `dash.py`, one of hotty's examples: a single surface redrawn
at 10 Hz. On hotty-blitz's headless display (2400×1500 at scale 2) the
surface is 3.5 Mpx. Each frame changes about 0.45 Mpx in 7–8 rectangles, and
once a second a table update changes 8 more. That is the case the work aimed
at: a large surface that stays up and changes in small parts.

The terminal ran on a laptop (Ryzen AI, 24 threads, Radeon 890M, Mesa) that
other builds kept busy. CPU time there moves with the load and the clock
speed, so the counts to trust are each thread's user-space instructions and
cycles. hotty-blitz's frame times without a terminal come from a quieter
desktop (Ryzen 5 5600X), measured with `hotty replay`.

## Before and now

`scripts/perf.sh` measured each release in turn: 3 alternating rounds of 10 s,
each after 4 s of warm-up, at load 2–4:

| release | adds | instructions | cycles | CPU |
| --- | --- | --- | --- | --- |
| 26.10.10-dev.c2ec526 | (before) | 4327–4384M | 3777–4163M | 1.41–1.49 s |
| 26.10.10-dev.95f16b3 | `0020`; damage priced at a tenth | 4614–4659M | 3412–4161M | 1.36–1.43 s |
| 26.10.10-dev.289954d | vello_cpu's flush; damage priced at a sixteenth; `0023` | 3400–3615M | 3247–3420M | 1.22–1.29 s |
| 26.10.10-dev.4f5a103 | 4 workers; one-pass merge; plain walk; `0020` trimmed | 2879–2978M | 2297–2511M | 0.82–0.87 s |
| 26.10.10-dev.e7fc79d | `0025` (Metal only) | 2891–3032M | 2454–2612M | 0.75–0.82 s |

From before to now:
- CPU fell from 1.46 to 0.80 s per 10 s, from about 15% of a core to 8%.
- Instructions fell by a third and cycles by 36%.

The last two releases behave the same on Linux, so the gap between them is
the measurement's noise.

Per thread, in millions of instructions / cycles (means):

| thread | before (c2ec526) | now (e7fc79d) |
| --- | --- | --- |
| painting (`io-reader`) | 2127 / 1381 | 1428 / 1175 |
| vello_cpu's workers (`io-reader` too) | 1805 / 1486 | 1358 / 838 |
| GTK's main thread (`hottyterm`) | 62 / 302 | 62 / 287 |
| renderer | 368 / 794 | 94 / 237 |
| busy workers / all threads | 31–37 / 115–119 | 12–16 / 78–87 |

Now, the painting thread takes 46% of the cycles, the workers 33%, GTK 11% and
the renderer 9%:

- **Painting:** `io-reader` reads the pty and parses what it reads, so
  hotty.zig hands each hotty command to hotty-blitz on that thread. The work
  there:
  - Blitz's styling and layout;
  - the scene;
  - vello_cpu's strips and the dispatch to its workers;
  - the frame's rectangles into the surface's image (`0023`).
- **vello_cpu's workers** rasterise. They take the name of the thread that
  started them.
  - hotty-blitz keeps a render context for each rectangle size (the 8 most
    recent), each with its own pool of 4 workers.
  - `dash.py`'s rectangles use about 3 contexts, so about 12 workers are busy.
  - About a quarter of their cycles go to waiting or spinning for the next
    task.
- **GTK's main thread** is GTK, GObject, GIO and Mesa drawing the window.
  - Ghostty's own code is under 0.1% of the process there.
  - Call graphs don't resolve symbols inside the system libraries, so what
    asks for that work isn't known.
- **The renderer** is Mesa and the texture copies, which now copy only the
  rectangles that changed.

## What changed

### In this fork

- **`0020`, region uploads on OpenGL** (26.10.10-dev.4ba1666).
  - Each kitty frame edit (`a=f`) logs its rectangle on the image. The
    renderer copies only those rectangles under the lock and writes them into
    the texture it keeps (`texture_region_updates`).
  - Anything else that changes the image breaks the chain, and the image
    uploads whole.
  - The patch is generic and in upstream's style, so it can be offered to
    Ghostty.
  - Between c2ec526 and 95f16b3 above, the renderer's cycles fell from 794M
    to 337M.
- **`0020` trimmed** (9bb10e6, 26.10.10-dev.4f5a103).
  - The log held 64 edits and then started again empty. With `dash.py`'s 7–8
    rectangles a frame, one frame in nine uploaded the whole 14 MB image.
  - A full log now forgets only its older half.
  - The renderer's cycles fell from 273–309M to 223–232M per 10 s.
- **`0023`, rectangles straight into the image** (2aedafb,
  26.10.10-dev.289954d).
  - hotty.zig converts a frame's damaged rectangles into the image's pixels in
    place. Before, it built kitty `a=f` edits, with two copies and
    allocations a rectangle.
  - The straight-alpha conversion skips opaque and clear pixels 8 at a time;
    it used to call `memcpy` per pixel.
  - Delivery fell from ~4.8M to ~1.9M instructions a frame.
- **`0025`, region uploads on Metal** (a9101de, 26.10.10-dev.e7fc79d).
  - Metal writes the rectangles with a blit from a staging buffer, in a
    command buffer of its own committed ahead of the frame's. Frames still in
    flight keep their texture, which `replaceRegion` would not wait for.
  - The patch is generic: 66 lines.
  - The probe-macos workflow's `regions` mode checks it: every cell appears
    at its step and stays. The window matches whole uploads pixel for pixel,
    except the blinking cursor.
  - CPU didn't separate on the runner's 1024×768 screen: 0.29 against
    0.29 s, and 0.35 against 0.52 s, over 12 s. The saving is a whole image's
    copy every frame, so it grows with the surface.

### In hotty-blitz

- **Damage priced by area** (8d3d117 at a tenth of the surface, cd7f235 at a
  sixteenth).
  - hotty-blitz paints the whole surface instead of the rectangles once they
    would cost more. It priced each rectangle at 64k px, but a rectangle's
    fixed cost is 2–10% of a full paint, so many small ones cost more than
    one full paint.
  - `hotty bench`'s 32 scattered cells went from 21.5–23.2 to 7.6 ms.
  - At a tenth, `dash.py`'s once-a-second table update repainted whole,
    which shows as the painting thread's 19% more instructions in 95f16b3
    above.
  - At a sixteenth, full paints went from 14 in 136 frames to 1.
- **vello_cpu's flush blocks** (0eb3f7f; vello/0001 in hotty-blitz's
  vello_cpu fork).
  - `flush` looped on `try_recv` until the workers finished, so the painting
    thread spun for as long as they worked.
  - The painting thread's instructions fell by 39%.
  - Upstream vello_cpu 0.3 still spins. The patch stays local.
- **At most 4 workers** (94c70b3, vello/0002; the maintainer's call). Before,
  vello_cpu took up to 8.
  - Fewer workers paint `dash.py` faster, and a full 3.45 Mpx paint barely
    gains past 2 workers. The painting thread's share (scene, strips,
    dispatch) dominates.
  - A full paint stays within ~5% of 8 workers.
- **One-pass `paint::merge`** (f4cc4f1), and **a plain walk** for a
  document's network meta and `<base>` instead of Stylo's `query_selector`
  (d11476a).
  - `hotty bench --only flat` went from 20.6G to 7.6G instructions, nearly
    all of it document setup.

hotty-blitz on its own, measured by the 300-frame `dash.py` replay on the
5600X from 8d3d117 to d11476a:

| | 8d3d117 | d11476a |
| --- | --- | --- |
| paint, mean | 2.51 ms | 1.79 ms |
| paint, p95 | 6.5 ms | 3.7 ms |
| CPU | 3.03 s | 1.86 s |

## A touch drag (2026-11-16)

A finger dragging hotty-pot's Tasks table (1,000 tasks, a 1425×1881 px
surface) on a 120 Hz touchscreen stalled for up to a second at a time. GDK
hands over pointer motion and smooth scrolls once a frame, but a touch's
updates one by one. Each one repainted the whole surface on GTK's main
thread, about 6 ms, so the event queue never emptied and the frame clock,
which waits for it, showed nothing.

- **`0062`, scrolls paint on the paint thread.** A scroll or a pan's move
  marks the host dirty and wakes `hotty-paint`, which paints from the latest
  position. While a paint is under way, the moves and scrolls wait for it,
  added up, so the main thread never waits out a paint.
- **hotty-blitz 6c86fff, a root scroll moves the painted pixels.** The
  root's scroll paints at whole device pixels. A render that finds it
  scrolled moves the frame by that much and paints the strip it uncovered
  and the scrollbars. A finger's pan also no longer hovers (SPEC §9.4); on
  Tasks every hover change repainted the whole surface through its `:has()`
  selectors. Blitz's cull now counts shadows and outlines (mods/blitz 0090),
  or a strip's edge lost the shadows just above it.

Measured with a synthetic drag (a test-only GLib timeout that sends the
GTK surface touch moves 120 times a second, aimed at absolute times, so
that it backs up as GDK's queue does). The run is 12 s of strokes 400 px up
and back over 700 ms each, on a private headless sway at 120 Hz and scale
1.6. Each thread's instructions and cycles were counted over 10 s of it,
in 3 alternating rounds at load 2–6:

| | base (bd605de) | `0062` | `0062` + 6c86fff |
| --- | --- | --- | --- |
| instructions, all threads | 105.6–106.4G | 106.2–106.8G | 17.5–17.6G |
| cycles, all threads | 51.2–54.1G | 50.7–55.5G | 11.3–11.5G |
| GTK's main thread | 30.6–30.9G | 2.7–3.1G | 0.74–0.75G |
| frames shown a second | 90–95 | 118 | 112 |
| scroll to screen, p50 / max | 6.6–6.9 / 552–763 ms | 3.8–4.0 / 12–15 ms | 4.1–4.2 / 11–12 ms |
| paint, p50 | 4.3–4.4 ms, 2.68 Mpx | 4.6–4.7 ms, 2.68 Mpx | 1.23–1.25 ms, 0.10 Mpx |

With the blit, fewer frames are shown only because nothing hovers in the
pauses between strokes. The synthetic drag paces like the maintainer's real
one (the traced window of 2026-11-16): 106 scrolls a second in a stroke
against 112, 8.3 ms apart at the median against 8.4. Its strokes are
longer and more regular, and its finger never stops in the middle of one.

## Animations that only loop (2026-11-27)

plx's strips and sidebar are surfaces whose only change is infinite CSS
animations: a pulsing dot, a spinner, typing dots, fading miniatures.
Measured with `idle.py`, the page `scripts/probe-macos-idle.sh` shows, run
in hottyterm on hotty-blitz's headless display (60 Hz, scale 2), as CPU
ticks over 10 s:

| case | before | now |
| --- | --- | --- |
| the surfaces in view | 32% (26.11.26-dev.a4c7fd2) | 13.5% |
| the same, scrolled into the scrollback | 41.6% | 0.4% |

- **hotty-blitz plays loops from memory** (0.9.1–0.9.3): once a period has
  been watched, a frame is copied or blended from pixels kept, with no
  restyle and no paint.
- **Nothing plays where nobody sees it** (`0066`, hotty-blitz 0.9.4): a
  surface scrolled out of the view, or in a hidden window, asks for no
  frames until it is seen again.
- What is left in view is the terminal's own frame, `term.draw` at
  1.3–1.6 ms each, once per display frame.
- **What nobody can see on a surface asks for no frames** (hotty-blitz
  0.9.5). A `diag-macos.sh` bundle from a 144 Hz Mac running plx at 35%
  had one surface play from memory, plx's nav at 144 frames a second. A
  second surface restyled at 144 frames a second (0.35–0.75 ms each) and
  painted nothing: what it animates lies outside it. Through a whole period
  of nothing painted, or of pixels kept that are the same at every phase
  (an animation a box clips away), a surface now stops asking until
  something else changes it.
- The bundle's frames that were played from memory cost the terminal
  0.5–1 ms each in `term.draw` and 0.17–0.3 ms in `term.upload`, at
  3440×1440. That's 10–19% of a core at 144 Hz.

The macOS numbers are from `probe-macos.yml` with `idle=true`. A Mac where
it is still slow can run `scripts/diag-macos.sh`, which writes a bundle of
hottyterm's own numbers and a trace that `scripts/diag-summary.py` sums up.

## Held canvas translation on GTK (2026-12-06)

The original hotty-draw scene has a zero-size `.canvas-world` containing
the tiled drawing. A touchpad pan moves that world behind the toolbar and
a translucent diagnostic panel. The A/B uses the same terminal executable,
host library, scene and input for both paths. A disables feedback layers
and uses the CPU pixel shift from `pan-shift` plus the held-wheel changes
in `touchpad-pan` (`b14cd10`). B opts into the retained GTK/GL layers.
Both use GL to present the surface.

Each round sends 1,440 horizontal touchpad steps over six seconds, in
3-device-pixel increments between 0 and −48 px, followed by wheelend.
The output is private headless Sway at 3440×1440, scale 1, with a
3430×1420 app surface. Count distinct visible canvas positions by
matching the pixels in a 640×220 capture. Both the compositor and the
input stream can skip intermediate positions. The output advertises
144 Hz and the capture interval is typically about 6.1 ms. These rates
describe this headless run. The separate answer fixture compares the
entire 320×200 test region, including the toolbar, against CPU renders.

The rig sends a single `axis_source(finger)` gesture. It changes direction
every 16 inputs (66.7 ms) and sends its only axis stop at release.
Two saved hotty-draw traces from December 6 (`hotty-pan/trace/000612`
and `001908`) also show changes of direction within a gesture. In their
program-delivered precise wheel events, 3 of 7 and 6 of 6 gestures changed
direction on their dominant axis. The median time between successive
reversals in those gestures was 165 and 150 ms. The synthetic stroke
turns more frequently and switches immediately between +3 and −3 pixels.
Program delivery can coalesce physical samples.

### Updating the overlay in place

The measured GTK fork is `4247f2191` (hottyterm patches 0041–0044),
with hotty-blitz `752fd8c`. Both B rounds promoted once. Each processed
12 diagnostic deltas in the same generation. Each changed only the above
run. The first run presented its last overlay update just after input
stopped. Every run returned to its original canvas pixels at rest.
Figures below give the first and second rounds in A/B/A/B order. MB
means 1,000,000 bytes.

| Scene and path | Visible poses/s | Visible interval p50, ms | Visible interval p95, ms | Actual GL MB per visible pose |
| --- | ---: | ---: | ---: | ---: |
| Diagnostics, CPU shift | 96.33 / 102.33 | 12.14 / 12.13 | 12.42 / 12.36 | 19.988 / 19.927 |
| Diagnostics, retained layers | 150.33 / 144.00 | 6.06 / 6.05 | 6.21 / 18.10 | 0.079 / 0.083 |
| No diagnostics, CPU shift | 124.00 / 123.00 | 6.12 / 6.11 | 12.30 / 12.29 | 19.509 / 19.614 |
| No diagnostics, retained layers | 139.00 / 155.17 | 6.06 / 6.06 | 18.13 / 6.15 | 0.076 / 0.068 |

**Long frames.** The p95 visible interval overlapping a diagnostic update
fell from 54.61 / 73.41 ms with re-promotion to **12.10 / 18.24 ms**.
The maximum fell from 73.80 / 78.93 ms to 30.24 / 24.25 ms. Updating the
overlay took 2.70 / 2.82 ms at the median on the raster worker.
The p95 from the app's delta to presentation of its changed overlay was
27.22 / 27.65 ms. Canvas poses continued while the overlay was in flight.

**Reversals.** With diagnostics, the retained path's p95 was 6.14 ms
in both rounds when input kept its direction and 18.30 / 18.20 ms near
turns. Without diagnostics those figures were 6.14 / 6.12 ms and
24.12 / 18.12 ms. A pose interval is adjacent to a turn when it overlaps
a sign change within one median screencopy period on either side.
The whole-run p95 beat the CPU control in one round of each scene
and exceeded it in the other. The longest gaps between successive wheel
deliveries to the layered host were about 27 ms in every run, all near
reversals. Across all eight rounds the host received one Begin, interior
Updates in pixel units and one End. The layered path made zero
`blitz.home` calls during input. The CPU path homed 592 / 627 times with
diagnostics and 745 / 741 times without. The trace establishes that an
away-paint wait did not cause the layered path's reversal gaps.

A separate pair kept the same scene, 1,440 inputs and speed, and extended
each half-stroke to 40 steps (166.7 ms, 120 px). This approaches the
reversal spacing in the saved traces and stays inside the 128 px margin.
The CPU path showed 96.50 poses/s with a 12.39 ms p95. The retained path
showed 157.17 poses/s with a 6.23 ms p95, one promotion and 12 updates
to the above run. Its p95 was still 18.70 ms adjacent to a reversal.
The longer stroke reduces how often these intervals enter the overall
percentile. Both runs ended at the exact original canvas pixels.

**Host and terminal work with diagnostics.** A promotion uploaded
63.68 MB. Over six seconds the incremental above uploads added 7.64 /
8.28 MB. The control without diagnostics required just the promotion.
Covered motion accounted for 5.49 / 5.46 seconds with diagnostics and
5.95 / 5.96 seconds without. Across these windows there were zero
resolves, paints, worker rasters, terminal grid draws or imports, pixel
store copies or GL uploads. Diagnostic update windows also had zero
terminal grid draws and imports.

| Six seconds with diagnostics | CPU shift, rounds 1 / 2 | Retained layers, rounds 1 / 2 |
| --- | ---: | ---: |
| `term.render` calls | 613 / 651 | 1,915 / 1,847 |
| Median time per call, ms | 2.78 / 2.71 | 0.05 / 0.05 |
| p95 time per call, ms | 3.67 / 3.54 | 0.13 / 0.14 |
| Median render time per sampled display frame, including zeros, ms | 1.92 / 2.06 | 0.08 / 0.09 |
| p95 render time per sampled display frame, including zeros, ms | 3.26 / 3.27 | 0.21 / 0.21 |
| Traced terminal lock waits (at least 20 µs), count | 48 / 54 | 3 / 2 |
| Total traced lock wait, ms | 18.24 / 14.45 | 0.42 / 0.23 |
| CPU store copies, MB | 23,106 / 24,470 | 72.0 / 72.0 |
| Peak GL texture residency, MB | 39.0 / 39.0 | 102.6 / 102.6 |
| Peak feedback store, MB | 0 / 0 | 63.7 / 63.7 |
| Peak terminal RSS, MB | 499 / 426 | 550 / 551 |

**Hardware counters.** A separate A/B/A/B on the same kit and diagnostic
scene counted user-space instructions and cycles with `perf stat -p PID
--per-thread -e instructions:u,cycles:u`. Counters ran for the six-second
input window with inheritance enabled so workers created during the hold
were counted. The app ran in its own, already-started process. The
one-minute load average was 1.95–2.22, and the active events ran 100% of
the measurement window.

| Counter | CPU shift, rounds 1 / 2 | Retained layers, rounds 1 / 2 |
| --- | ---: | ---: |
| Instructions, billions | 25.008 / 25.984 | 2.506 / 2.618 |
| Cycles, billions | 23.478 / 25.643 | 1.869 / 1.878 |
| Distinct displayed poses | 583 / 613 | 850 / 904 |

Across each pair of rounds, instructions per visible pose fell from 42.64
million to 2.92 million (93%). The largest change was the
`hotty-surface` thread, which accounted for 39.59 billion CPU-shift
instructions and effectively none with layers. The GTK main thread
used 2.73 versus 2.64 billion instructions and 9.73 versus 2.32 billion
cycles. Newly created workers contribute to the spawning thread's row.

The one-minute load average fell from 6.54 to 4.01 through the eight
rounds. The separate GTK fixture sampled 87 frames across the chart
update, release and delayed answer. It recorded one promotion, 98,304
bytes uploaded for the above run, zero held flat uploads, zero mixed
frames and exact final RGB at every pixel. The ordinary flat client
passed against both the old library and the new one.

### Cost of discarding the layers on a diagnostic update

The first implementation (`a624c67`, hotty-blitz `a548b93`) admitted
mid-hold insertions in the moving world. Updating the diagnostics text,
SVG chart points or legend took the flat-frame fallback. The overlay
updates twice a second. Each six-second B round with `-diag` promoted
12 times and uploaded 978 MB. The control without diagnostics promoted
once and uploaded 63.7 MB. Between updates, the host reused all three
textures with zero paints, store copies, GL uploads and terminal draws.

| Scene and path | Visible poses/s, rounds 1 / 2 | Visible interval p50, ms | Visible interval p95, ms | GL MB per visible pose |
| --- | ---: | ---: | ---: | ---: |
| Diagnostics, CPU shift | 96.17 / 103.33 | 12.17 / 12.13 | 12.50 / 12.37 | 20.02 / 19.86 |
| Diagnostics, layers with re-promotion | 134.50 / 127.50 | 6.06 / 6.05 | 18.09 / 24.08 | 1.21 / 1.28 |
| No diagnostics, CPU shift | 121.17 / 110.83 | 6.18 / 6.23 | 12.49 / 13.14 | 19.54 / 19.54 |
| No diagnostics, layers | 147.00 / 107.16 | 6.10 / 6.36 | 7.24 / 19.54 | 0.072 / 0.099 |

Each pair is reported in chronological order from A/B/A/B. The one-minute
load average rose from 2.34 to 5.09 during the control without diagnostics.
The second B control delivered fewer positions than its paired CPU run.
All eight runs returned to the starting canvas pixels after the answer.
On the diagnostic runs, the 11 longest visible gaps in each B round
overlapped a diagnostic transition. The largest were 73.8 and 78.9 ms.
Covered motion away from an update still had an 18.1 ms p95 in both
rounds, so replacing the overlay accounts for only part of the tail.
The app and scene SHA-256 prefixes were `4755812358ec` and `af6cc3dec434`.
The [pan replay](../scripts/feel/pan-ab.sh) records full input hashes,
per-round traces and memory counters. The [answer capture](../scripts/feel/answer-barrier.sh)
checks for mixed document and layer states across a delayed answer.

## Tried and not kept

- **Rasterising on the GPU** (vello and vello_hybrid over wgpu, read back
  into the same C ABI).
  - Their wall time was longer for every document measured, except the
    heaviest full repaint (a 1200-cell grid).
  - On small updates they cost more CPU too. A GPU frame never takes less
    than 0.5 ms wall and 0.2 ms CPU (submission, the wait, the readback), and
    the scene stays on the CPU, as do vello_hybrid's strips.
  - A wgpu device takes 28–69 ms to start and adds 50 MB RSS.
  - Revisit with a shared texture instead of a readback once animation,
    smooth scrolling or video make large full repaints frequent.
- **One thread** (vello_cpu without `multithreading`).
  - Small updates take 40–60% less time and about two thirds less CPU than
    with 8 workers.
  - A full repaint of a heavy document is slower: 7.3 → 10.9 ms at
    2394×1440.
  - The maintainer kept the workers, and the cap of 4 took most of the
    saving.
- **One worker pool for every render context**, a vello_cpu patch of about
  40 lines.
  - It cut the busy workers from 16–24 to 4, and the process's threads from
    76–87 to 56–59.
  - It saved nothing. Over 5 alternating pairs of 10 s on e7fc79d, at load
    5–12 (hence more CPU than the same build above):

    | | instructions | cycles | CPU |
    | --- | --- | --- | --- |
    | separate pools | mean 2950M | mean 2385M | mean 1.27 s |
    | one pool | mean 3087M | mean 2597M | mean 1.27 s |

  - The workers' waiting comes with each task handed out, and the idle pools
    were asleep.
  - The patch isn't in the vello_cpu fork. It would still be the way to cut a host's
    threads from up to 32 to 4, should that ever matter.
- **Left as found** (each under 2% of `dash.py`):
  - rayon's idle workers spin before they sleep;
  - `kurbo` computes `sincos` for every rounded corner's arc.

## Measuring

`scripts/perf.sh` runs an example in hottyterm on a private headless display
(hotty-blitz's `scripts/headless.sh`, as the smoke test does). It counts each
thread's user-space instructions and cycles with `perf stat`, and the
process's CPU time. Each variant is either a whole build or release (a
directory with `bin/hottyterm`), or a directory holding a
`libhotty_blitz.so` to run a binary with. The variants alternate within
each round, and `scripts/perf-sum.py` prints each run and each variant's range
and mean:

```sh
# releases: unpack each Linux archive, then
scripts/perf.sh 3 before=<unpacked>/hottyterm now=/usr/lib/hottyterm

# a hotty-blitz change, without building hottyterm
HOTTYTERM_BIN=/usr/lib/hottyterm/bin/hottyterm \
  scripts/perf.sh 5 now= change=../hotty-blitz/<worktree>/target/release
```

- **Count instructions, and keep the load low anyway.**
  - The same library run as two variants at load 45 matched within 0.5% in
    instructions, but differed by 5% in cycles and 9% in CPU time.
  - Code that spins breaks the rule: before vello/0001 the painting thread
    spun while it waited for the workers. At load 31 the two oldest releases
    above counted up to twice their instructions at load 3.
  - So alternate the variants, run several rounds, report ranges, and look
    at the load column.
- **Swap the library, not the build.**
  - The installed hottyterm (the AUR package) finds `libhotty_blitz.so`
    through RUNPATH `$ORIGIN/../lib`, so `LD_LIBRARY_PATH` replaces it.
  - That works for any hotty-blitz commit with the same C ABI as the
    release's `hotty-blitz-ref`.
- **Threads:** the painting thread and vello_cpu's workers are all called
  `io-reader`; `perf-sum.py` takes the busiest one as the painting thread.
- **Profiles:**
  - Record with `perf record -e instructions:u -c 100000 -p <pid> -- sleep 10`.
  - Read with `perf report --sort comm,dso,sym`, or `--sort pid` for each
    thread.
  - Call graphs stop at GTK's and Mesa's libraries.
- **Frames:**
  - `HOTTY_FRAME_LOG=<file>` makes hotty-blitz write a line per rendered
    surface: each stage's time (handle, resolve, diff, paint, deliver) and
    the damaged pixels. The smoke test reads it.
  - For hotty-blitz alone, without a terminal: `python3 examples/dash.py
    --record dash.stream --frames 300` in hotty, then `hotty replay
    dash.stream --runs 1` from hotty-blitz on a quiet machine, and `hotty
    bench`.
- **macOS:** `gh workflow run probe-macos.yml -f run=<ci run> -f regions=true
  -f baseline=<release>` runs a CI build on a GitHub macOS runner. It colours
  one cell of a grid each step, then changes 4 cells at 10 Hz, and reports
  the CPU against the baseline.

## Not checked

- A real display: every number here comes from the headless one.
- Metal's region uploads on a large surface: the probe runner's screen is too
  small to show their CPU.
- Discrete GPUs, and machines with fewer than 6 cores.
- The worker count at 10 Hz in the terminal: the count was chosen from
  replays, which run frames back to back.
- What in GTK drives its main thread.
- CSS `filter`: vello_cpu draws none while `multithreading` is on.
  - Turning filters on needs a guard for the filters vello_cpu implements; it
    panics on colour matrices.
  - It also needs damage that covers a blur's reach, which runs past the 8 px
    margin.
