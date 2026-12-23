---
title: "A surface placed again shows its last frame"
patch: 0061-hottyterm-a-surface-placed-again-shows-its-last-fram.patch
upstream-fit: no
---

A hidden surface keeps its kitty image. Placed again at the same size,
it shows that image, so that a program that clears the screen and places
everything again sends no pixels. A surface that is composited takes its
partial frames in its layer, though, and the image takes only whole
ones.

The layer usually outlives the clear. Another surface that is painted
between the clear and the second place lets it go, and the layer made
from the image then has an older frame, with what is painted since on
top. In plx, after the window got wider, the top bar had its icons twice:
once where they are, and once where the slide to their new places began.

The layer now knows whether its image is behind, and such an image waits
for a whole frame, which hotty-blitz has and does not paint again. This
is part of the hotty additions and has no counterpart in upstream
Ghostty.
