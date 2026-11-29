---
title: "Pointer input goes through hotty-blitz 0.10's input calls"
patch: 0079-hottyterm-pointer-input-goes-through-hotty-blitz-s-0.patch
upstream-fit: no
---

**What it changes:** hotty 0.10 reports every pointer and finger with its
kind, and a scroll whole: unit, precision and phase (SPEC §9, §9.1, §9.9).
hotty-blitz 0.10 replaced its pointer, wheel, button and touch calls with
`hotty_host_input`, `hotty_host_scroll`, `hotty_host_pinch` and
`hotty_host_set_pointers`. This patch moves `src/termio/hotty.zig` onto
them: hover, presses by their DOM button number, the context gesture as a
flag, a pan's lift as a scroll's end. A notch goes as lines, a precise
scroll as CSS pixels. No upstream lines change.

**Why we carry it:** hottyterm is hotty's native host, and hotty-blitz 0.10
has no other way in. A 0.9 session works as before; hotty-blitz handles the
difference in versions.

**For upstream:** no. It is hotty glue in hottyterm's own file.
