---
title: "A stage moves parts of what is on the screen"
patch: 0062-hottyterm-a-stage-moves-parts-of-what-is-on-the-scre.patch
upstream-fit: no
---

hotty's optional feature `parts` lets a program move panes that are
already on the screen without sending them again. hotty-blitz works out
where each view is. hottyterm draws the terminal's part of it: rectangles
of the cells, at any place, scale and opacity, cut to a clip.

A view can show the cells as they were before the program redrew them.
hottyterm keeps the frame drawn last before a new picture's number first
appears, and lets go of it when no view names it any more. GTK keeps the
frame's texture and Metal its IOSurface, copied by the GPU, so the cells
are never read back.

Two things go back to hotty-blitz: which frame of the terminal is on the
screen, by a mark that the state, the renderer and the presenter pass on,
and which scene of a stage is. With them a move starts with its first
frame that shows, and a picture gives way to live cells without a frame
of the old ones. A scene can also carry the mark of the cells it belongs
to. The presenter keeps it until it shows those cells, and changes both
in one frame.

What the window shows stays as it is until its next frame: the renderer
draws in none of the buffers that are on the screen, and a surface that
is placed again or goes keeps its pixels until the window shows a frame
without it.

It builds on hottyterm's layers and has no counterpart in upstream
Ghostty.
