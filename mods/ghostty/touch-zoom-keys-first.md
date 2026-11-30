---
title: "Touch drags, zoom, keys before the shortcuts and click counts"
patch: 0008-hottyterm-touch-drags-zoom-keys-before-shortcuts-and.patch
upstream-fit: no
---

**What it changes:** a touch that begins over a surface where it takes the
pointer is hotty-blitz's to decide (`hotty_host_touch`): a pan scrolls the
terminal from where it began, a drag is the surface's (SPEC §9.1). A zoom
is a browser's: CSS px come from the configured `font-size` and Ctrl+=
multiplies the scale, so a document's layout stays and everything grows;
a resize resets each placement's source rectangle (§5.3). The surface
holding the keyboard is offered a key that types no text before Ghostty's
shortcuts (`hotty_host_key_pressed`), so Shift+Home, Ctrl+Shift+arrows and
Cmd+Left reach a field; keys of a sequence or a key table, and keys for
windows, splits, quitting and the config, stay hottyterm's (§10.4). GTK's
click count (`n_press`) goes with each press on a surface, and where the
platform gives none `hotty.zig` counts as Ghostty's selection does, with
`click-repeat-interval`. Upstream lines: one in the GTK surface for the
count, and its touch offsets.

**Why we carry it:** sliders and drag and drop on a touchscreen, zooming as
a browser does, key bindings in hotty documents, and double and triple
clicks that select words and lines.

**For upstream:** no. It serves hotty surfaces.
