---
title: "A change of layers takes a fresh image generation"
patch: 0078-hottyterm-a-change-of-layers-takes-a-fresh-image-gen.patch
upstream-fit: no
---

**What it changes:** when the set of compositor layers changes, the
terminal tells the renderer by changing the kitty image storage's
generation. It did that by adding one to the generation by hand. It now
calls `markMutated`, which takes a fresh stamp from the global counter.

**Why we carry it:** the generation is a stamp from a process-global
counter, so a value bumped by hand is the counter's next stamp, and the
next image edit took that same stamp. The renderer had already drawn
that generation, so it saw no change and never uploaded the edit. plx
hides a tab's pane heads on a tab switch, which changes the layers, and
morphs its backdrop. The backdrop renders away from the paint, so its
frame arrived after the render that drew the layer change, and its edit
got the colliding stamp. The old tab's dividers and outlines then stayed
on screen until another image changed. On a headless run, 23 of 120
tab switches showed the old frame before the fix, and none of 180
after it. `src/termio/hotty.zig` changes, in the code the compositor
layers patch added, with a test of the collision.

**For upstream:** no. Upstream has no compositor layers, and its own
code only changes the generation through `markMutated`.
