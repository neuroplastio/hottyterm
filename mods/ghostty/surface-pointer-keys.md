---
title: "The pointer, hover, the wheel and keys reach a surface"
patch: 0002-hottyterm-the-pointer-hover-the-wheel-and-keys-reach.patch
upstream-fit: no
---

**What it changes:** a surface takes the pointer only where CSS hit
testing finds an element that takes it; elsewhere presses and motion are
the cells', with the program's OSC 22 shape (SPEC §9.3). A placement with
`v=1` hears `hover` and, when the pointer leaves the window, `out` (§9.4).
A document that scrolls (`scroll=1`, `2`, `3`) takes the wheel, a touchpad
scroll or a touch drag while it can move that way, and past that the
terminal has it as before unless `overscroll-behavior` stops it (§5.3).
The surface holding the keyboard gets each key as Ghostty encodes it for
the program, in the program's modes (`hotty_host_key_bytes`), and what a
binding writes goes to it first, so a text field's keymap is its
program's (§10.2, §10.4). A key's release goes where its press went, so a
program on the kitty keyboard protocol never hears half a key. Upstream
lines: the wheel handed to `hotty.zig` first in `Surface.scrollCallback`,
`encodeKeyOpts` made public, and three one-line hooks in
`performBindingAction`.

**Why we carry it:** hotty documents float over a program's text and
still let it be clicked; menus, tooltips, scrolling pages and text fields.

**For upstream:** no. It routes input to hotty surfaces.
