---
title: "The end of a scroll's momentum is told to the host"
patch: 0069-hottyterm-the-end-of-a-scroll-s-momentum-is-told-to-.patch
upstream-fit: no
---

**What it changes:** after a fling on a trackpad, AppKit's event that says
the momentum ended or was cancelled goes to hotty-blitz as a scroll phase
of its own (`HOTTY_SCROLL_MOMENTUM_END`) and no longer as one more step of
the momentum. It is kept out of the stream of scrolls that waits out a
paint, so it reaches the host after them.

**Why we carry it:** a hotty stage's camera reports what has it (SPEC
§9.12): held, coasting or at rest. While the platform's momentum runs the
camera coasts, and a program that draws its world anew for another scale
waits for the rest. Without the end the host could only guess it from a
pause.

**What upstream would make of it:** nothing. It is all in
`src/termio/hotty.zig`, the fork's own file, and Ghostty has no use for
the phase: its own scrolling takes the momentum's deltas as they come.
