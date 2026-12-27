---
title: "A frame of another size is shown with the cells of its place"
patch: 0065-hottyterm-a-frame-of-another-size-is-shown-with-the-.patch
upstream-fit: no
---

**What it changes:** a layer leaves a whole frame of another size than
its own while the apprt has not shown the cells that the program had
written when the frame's render began (`State.hotty_cells_mark`). The
frame goes to the surface's image, as every whole frame does, and the
layer has it from there at the sync of the same paint: as a new layer
when the frame came with a place, in place when the image stayed (the
cell size changed while output was on its way). Until then the layer
takes no scene. In that second case an apprt that draws on its own
before the terminal's next frame shows the new pixels in the old
rectangle once, as today at every change of the cell size. If the image
can't take the frame, the layer takes it after all. With no newer cells
than those on the screen, a frame of another size is taken at once, as
before.

**Why we carry it:** a surface that gets a new size usually gets a new
place too, and its place is the cells'. hotty-blitz gives the frame as
soon as it is drawn, and the layer took it at once, so the apprt showed
the new pixels in the old rectangle beside the old cells until the
terminal's next frame: a stage beside a dock whose edge moves was
stretched or squeezed for a frame at every step. The presenter can't
tell a stage from another surface, so any layer that changes its size
while newer cells are not shown follows its image. GTK and Metal take
frames from this one store.

**For upstream:** no. The layers and their store are hotty's
(`src/renderer/hotty_layers.zig`), and the mark comes from
`src/termio/hotty.zig`.
