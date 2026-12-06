---
title: Deliver an isolated retained-layer delta without redrawing the terminal grid
patch: 0044-termio-keep-retained-surface-deltas-off-the-grid-pat.patch
upstream-fit: no
---

A diagnostic chart update goes through the normal hotty parser and
repaints its overlay. A complete, acknowledged delta for a single
retained foreground placement can use the compositor's redraw for
that change. Previously this also queued a terminal grid draw and a
fresh import of the terminal texture.

The optimization checks the OSC envelope and parser state before the
batch, then checks the terminal, placement and parser state again after
processing it. A change to the grid, cursor or kitty image state requests
the ordinary draw. Mixed VT output and partial commands keep the
ordinary path. This depends on hotty's retained-layer publication.
