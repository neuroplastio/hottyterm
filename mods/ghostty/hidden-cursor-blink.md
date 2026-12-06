---
title: Skip the blink redraw for a hidden terminal cursor
patch: 0041-renderer-skip-the-blink-redraw-for-a-hidden-terminal.patch
upstream-fit: yes
---

The cursor timer keeps its phase but wakes the renderer only if the
last terminal snapshot showed the cursor. A program that hides its
cursor and uses retained graphics can otherwise trigger a complete
terminal draw 600 ms after an output batch reset the timer. Output
that shows the cursor again already schedules a frame. This applies
to terminal programs independently of hotty.
