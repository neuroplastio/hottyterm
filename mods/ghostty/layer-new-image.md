---
title: "A surface placed again shows its new image as a layer"
patch: 0077-hottyterm-a-surface-placed-again-shows-its-new-image.patch
upstream-fit: no
---

**What it changes:** a compositor layer is kept by surface name. When the
surface is placed again with a new image, for example at another size,
its layer now takes the new image's pixels and size. Before, the layer
kept only the new image id and went on showing the old pixels. Each
layer's pixels also get a version that no other layer's pixels share, so
a texture the apprt made for an image id that a new layer now uses is
never taken as current.

**Why we carry it:** a surface placed again sends its first frame to the
terminal's image, not to the layer. A surface that doesn't paint again
after that, such as plx's pane frames after a tab switch, kept showing
its old picture over the new tab. Only `src/renderer/hotty_layers.zig`
changes, in the code the compositor layers patch added. Its tests cover
both cases.

**For upstream:** no. Upstream has no compositor layers.
