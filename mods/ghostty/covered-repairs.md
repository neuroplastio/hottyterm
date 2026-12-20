---
title: "Skip layer repairs covered by new pixels"
patch: 0051-hottyterm-skip-layer-repairs-covered-by-new-pixels.patch
upstream-fit: no
---

Hotty rotates buffers so the presenter can hold the last image while a
new frame is painted. A reused buffer first catches up with the changes
it missed. During a transition, a delta can repaint the entire overlay.
Repairing those pixels and immediately overwriting them doubles the
copy, both in the layer store and when filling a Wayland buffer.

Skip a repair when a single incoming rectangle contains it. A full-size
write also replaces any queued damage. Partial writes still repair the
rest, including gaps between rectangles. These two buffer pools belong
to the hotty additions and have no counterpart in upstream Ghostty.
