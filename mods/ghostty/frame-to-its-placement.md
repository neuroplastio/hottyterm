---
title: "A frame for a placement that waits is not the old layer's"
patch: 0070-hottyterm-a-frame-for-a-placement-that-waits-is-not-.patch
upstream-fit: no
---

**What it changes:** a paint that runs off the terminal's lock knows the
placements it was asked for, and a frame for one that waits for its
pixels goes to that placement only. Before, the paint handed every frame
to the apprt's layers as it came, and found only afterwards, under the
lock, that the frame belonged to the new placement, which gets a new
image and a new layer. The paint under the lock looked for the placement
first already.

**Why we carry it:** a surface placed again at another size has no image
of that size, so the terminal paints it at once. Its layer still shows it
where it was placed before. When the terminal had no newer cells to show
than those on the screen, 0065 did not hold the frame back, the layer
took it, and the apprt showed the new pixels in the old rectangle, cut to
the old size, beside the old cells until the terminal's next frame. A
document beside an edge that a user drags lost its last column for a
frame at the first step of every drag. Now the old layer is let go at the
sync after the paint and stays for the frames of the terminal that have
it, as any layer whose surface is placed again.

**For upstream:** no. The paint, its placements and the layers are
hotty's, all in `src/termio/hotty.zig`.
