---
title: "A wheel never turns into arrow keys"
patch: 0073-hottyterm-a-wheel-never-turns-into-arrow-keys.patch
upstream-fit: no
---

**What it changes:** alternate scroll (DECSET 1007) starts off, and a
reset returns it to off, as in xterm. On the alternate screen without
mouse tracking, a wheel, a touchpad scroll or a touch drag no longer
sends cursor keys; it does nothing there. A program that wants arrows
still sets the mode. `Termio.init` hands its default modes to
`hotty.zig` (one upstream line).

**Why we carry it:** a program can't tell those keys from presses. Past
a surface whose document does not scroll, along an axis it does not
scroll, or over the cells, a wheel moved selections and lists in hotty
apps. hotty SPEC §5.3 stops the wheel only at a scrolling document's
edge; everywhere else it reached alternate scroll. Pagers such as less
scroll with their own mouse mode (`less --mouse`).

**For upstream:** no. Ghostty keeps alternate scroll on, as most
terminals do, and less and man rely on it.
