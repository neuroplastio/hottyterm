---
title: "Programs draw HTML surfaces over the cells (hotty)"
patch: 0001-hottyterm-HOTTY-surfaces-over-hotty-blitz.patch
upstream-fit: no
---

**What it changes:** a program can send hotty, HTML over the TTY, on OSC
7279: documents that the terminal lays out and draws through hotty-blitz,
Blitz behind a C ABI, and shows as kitty images placed in the cells,
updated by kitty frame edits of the rectangles that changed. Animated
GIFs, APNGs and WebPs play, on a timer on the IO loop that runs only while
something plays and waits while the program holds its output (mode 2026).
A placement with `f=1` hears `fit`, the rows its document needs (SPEC
§5.2). Each placement at a new size takes a new image id, from 65,536 and
never one a surface or an image on either screen holds, so a program that
resizes often never replaces another surface's image. The logic is a new
file, `src/termio/hotty.zig`. Upstream files get hooks only: Termio's
settings, its loop, a flush per read and the resize; the stream handler's
unknown OSC (#14452) and full reset; the Surface's keys, clicks, hover and
font size; and linking `libhotty_blitz`.

**Why we carry it:** it is hottyterm, a terminal that speaks hotty
natively, with no script, no network and no kitty graphics across the pty.

**For upstream:** no. It serves hotty, our protocol, and links a Rust
library that Ghostty doesn't build.
