---
title: "A frame for a moved placement waits for the terminal's frame with it"
patch: 0071-hottyterm-a-frame-for-a-moved-placement-waits-for-th.patch
upstream-fit: no
---

**What it changes:** the fork counts the placements that a program moves:
a placed, shown surface put at another cell, or another window of it, at
its size. The count goes with the terminal's cells as the host's mark
does (0065's number becomes a value with both, `hotty_layers.Marks`).
A layer remembers the count of its own move, and until the apprt shows a
frame of the terminal with it, the layer's new frames wait in the store
and the apprt is given the pixels it had. A newer frame for the same move
replaces the one that waits; frames for later moves wait behind it, two
at most, the older going when a third comes. When the apprt tells the
store that frame, what waited for it goes out, and the GTK subsurface
commits it with GTK's commit, as the place.

**Why we carry it:** a program that moves a surface and changes it in one
update saw the new picture at the old place for a frame: the layer stays,
the place comes with the terminal's frame, and the paint thread committed
the pixels at once.

**What it costs and where it does nothing:** a moved surface's frame is
as late as the terminal's frame with the move, and a quarter of a second
at most: then the paint thread lets it out, as in a window that is not
shown. A frame rendered before the move and stored after it, so with the
old picture, waits too and goes out with the move. A layer that waits has
three buffers, as it may today: 36.6 MB each for a document over 3840 by
2380 pixels. The writer never waits. Nothing waits for a first
placement, one to the same place, one of another size (a new layer,
0070), a layer with a scene, or an apprt that does not say which frame
it shows. Surfaces that the terminal's scrolling carries along are as
before: the pixels can be a frame ahead of the scroll.

**For upstream:** no. In upstream's files only the type of 12 lines that
0065 added changes.
