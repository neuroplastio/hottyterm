---
title: "A compositor that does not read for a while does not end the window (GTK)"
patch: 0063-gtk-a-compositor-that-does-not-read-for-a-while-does.patch
upstream-fit: maybe
---

**What it changes:** GTK sends what it has for the Wayland compositor before
every wait, and calls `_exit(1)` when the socket is full ("Error flushing
display: Resource temporarily unavailable"). On Linux that takes some 277
messages which the compositor has not read, however small they are. The main
loop now sends them itself before each pass and, while the socket is full,
waits until there is room. A connection that is closed still ends in GTK, as
before.

**Why we carry it:** on a busy machine a window with many shells in it closed
by itself, twice in one evening. With the compositor paused, a program that
changes the window's title 100 times a second did the same in three seconds.

**For upstream:** maybe. Ghostty runs its own main loop, so the wait has a
place there, and any program that sends many small requests can meet the exit.
The fault itself is GTK's, and a fix belongs there first.
