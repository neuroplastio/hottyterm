---
title: "Surfaces take the colours a program sets, and a reply goes to it once"
patch: 0024-hottyterm-surfaces-take-the-program-s-colours-and-a-.patch
upstream-fit: no
---

**What it changes:** the host's stylesheet (`--hotty-fg`, `--hotty-bg`,
`--hotty-ansi-N`, `color-scheme`) is taken again at the end of a batch of
output whenever a program changed the foreground, the background or a
palette colour with OSC 4, 10 or 11, or reset them, so surfaces move with
the cells (HT-03). What the surfaces collect for the program (a click, a
key, a `fit`) is sent and emptied under one lock, by one thread at a time,
so a click no longer reaches the program twice in the same millisecond.

**Why we carry it:** a document that fills with `var(--hotty-bg)` drew a
second background beside the cells', and a toggle clicked once flipped
back: tophot under plx got 5 doubled clicks in 43.

**For upstream:** no. Both are in `hotty.zig`.
