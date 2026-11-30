---
title: "Copy, edit commands, menus, secondary presses and touch in the cells"
patch: 0013-hottyterm-copy-edit-commands-menus-secondary-presses.patch
upstream-fit: no
---

**What it changes:** copying takes a surface's selection, by its keymap
first (`hotty_host_copy_key`), and a text field cuts, pastes and undoes as
a browser's does (SPEC §10.2, §11). A program's edit commands (`a=edit`)
and which-key menu (`a=menu`) are kept per screen, with keys waiting
behind a paste until the clipboard comes, at most 2 s (§10.5–10.7). Keys
are named as myelin key names 0.1 name them. A finger drags as the mouse
in the cells a program names with `a=touch` (§9.6). A program's pointer
shape waits while a surface is hovered. A secondary press, or a long
press on a touchscreen, over an element with `secondary` in its `data-on`
is the surface's, and Ghostty does no `right-click-action`; one that
opens the terminal's menu ends the press, so the program stops holding the
pointer. A touchpad's sideways swipe scrolls instead of switching tabs.
Upstream lines: hooks in `Surface.zig`'s clipboard, mouse and binding
paths, a long-press gesture in the GTK surface and its template, the
sideways scroll, and a comment in `Config.zig`.

**Why we carry it:** hotty documents edit, copy and offer menus as a
browser's do, and the program decides what its keys do.

**For upstream:** no. It serves hotty surfaces and keymaps.
