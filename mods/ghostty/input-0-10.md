---
title: "Pointers, fingers, scrolls, pinches and pens through hotty-blitz 0.10"
patch: 0032-hottyterm-pointer-touch-scroll-pinch-and-pen-through.patch
upstream-fit: no
---

**What it changes:** hotty 0.10 reports every pointer and finger with its
kind, and a scroll whole: unit, precision and phase (SPEC §9, §9.1, §9.9).
`hotty.zig` moves onto hotty-blitz 0.10's `hotty_host_input`, `_scroll`,
`_pinch` and `_set_pointers`. On GTK, the capture-phase legacy controller
hands hotty-blitz every touch by its sequence, so it decides each finger
and two fingers' gestures itself; reads each event's device for its kind
(a pen by its tool); passes a touchpad's scroll in pixels with its phases
and velocity, a wheel's notches as lines; and a touchpad's pinch with its
scale, angle and centre (§9.8). The seat's pointing devices answer
`pointer`, `hover` and their `any-` forms (§8). On macOS, a trackpad's
scroll carries `phase` and `momentumPhase`, magnify and rotate reach a
surface as one pinch, and a pen near the tablet makes the pointer a pen.
Upstream lines: two in the GTK surface; on macOS, one or two in
`ghostty.h` and a few in `SurfaceView_AppKit.swift` and
`apprt/embedded.zig` per gesture.

**Why we carry it:** hottyterm is hotty's native host, and hotty-blitz
0.10 has no other way in; drawing programs, maps and boards need the
kind, the phases and the pinch.

**For upstream:** no. It feeds hotty-blitz.
