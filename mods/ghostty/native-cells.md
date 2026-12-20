---
title: "Native cells in a motion stage"
patch: 0050-hottyterm-native-cells-in-a-motion-stage.patch
upstream-fit: no
---

A view of a motion stage can be cells of the screen itself (hotty SPEC
§5.6), so a pane of a multiplexer moves like the surfaces beside it.
hotty-blitz leaves a hole in the stage's frame and says which cells go
where, and the patch carries that with the layer's pixels, so the two always
change together. At rest the cells show through the hole, live. Once they
move, the GTK presenter copies that part of the terminal's last frame into a
texture of its own and draws it under the hole until they are at rest again.
The copy is needed because the renderer draws into the same DMA-BUF again.

While a layer has such a hole, GTK draws every layer, and none is a
subsurface of the window. That costs a composite of the window for each
frame of a motion. Removing this patch and its file removes the feature
alone: hotty-blitz then says nothing of cells to programs, and motion works
with documents. `HOTTY_NATIVE_CELLS=0` does the same at run time. GTK only.
