---
title: "Backdrops under the cells, and placements that last"
patch: 0021-hottyterm-backdrops-under-the-cells-and-placements-t.patch
upstream-fit: no
---

**What it changes:** a hotty placement with `b=1` is a backdrop (hotty
0.6's V6-06), drawn under the cells: a cell with the default background is
transparent over it. It is a kitty image below INT32_MIN/2, which Ghostty
draws before the cells' backgrounds, and it takes no pointer. One that
reaches an edge of the grid bleeds to the window's edge, over the padding,
by strips of its outermost pixels. A placement that goes without the
program removing it (its line leaves the scrollback, an erase) is reported
to hotty-blitz (`hotty_host_unplaced`, SPEC §5.4). A placed surface's image
is never evicted (`Image.evictable`): a program's other images go first.
A program's own kitty deletes and transmits leave hotty surfaces alone,
through a one-line hook in `stream_handler.zig`.

**Why we carry it:** a multiplexer can draw each pane as a card on a
darker canvas, with its focus as a ring, in place of box-drawing borders;
and surfaces went blank until a restart once eviction or a program's
`a=d` took them.

**For upstream:** no. It serves hotty placements; keeping an image through
eviction is `image-keep`, which upstream could take alone.
