---
title: "A trackpad's scroll carries its phases (macOS)"
patch: 0086-macos-a-trackpad-s-scroll-carries-its-phases-to-hott.patch
upstream-fit: no
---

**What it changes:** before `scrollWheel` hands a scroll on, it passes
the event's `phase` and `momentumPhase` to `hotty.zig` through
`hottyterm_surface_scroll_phase`. A trackpad's scroll then reaches
hotty-blitz with a begin, updates and an end, the end carrying the
fingers' velocity over their last 100 ms. AppKit's momentum after it goes
as momentum, and a wheel's notches carry no phase. Upstream lines: one
added in `include/ghostty.h`, two in `SurfaceView_AppKit.swift`, four
in `src/apprt/embedded.zig`.

**Why we carry it:** the GTK half's reason: hotty 0.10's `wheel` and a
document's own scrolling need a scroll's end (SPEC §9.9). Unchecked on a
Mac: the Zig side builds for the embedded runtime, but the Swift side
needs the macOS probe workflow.

**For upstream:** no. Ghostty already passes the momentum it needs.
