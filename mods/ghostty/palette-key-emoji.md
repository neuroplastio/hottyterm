---
title: "The command palette has no default key, and emoji draw from Noto Color Emoji"
patch: 0016-hottyterm-the-command-palette-has-no-default-key-and.patch
upstream-fit: no
---

**What it changes:** Ctrl+Shift+P, and Cmd+Shift+P on the Mac, no longer
open the command palette: the key reaches the program. The palette stays
in the GTK context menu and the macOS View menu, and a `keybind` gives it
a key again. The emoji fallback is Noto Color Emoji on every platform,
ahead of any emoji font the system has: on Linux upstream's own embedded
file, on macOS the same PNGs as an sbix font, since CoreText draws no CBDT
(`scripts/build-macos.sh` makes it with `scripts/noto-sbix.py`). A
`font-family` or `font-codepoint-map` that names another emoji font still
wins. Upstream lines: `hottytermDefaults` in `Config.zig`, the sbix import
in `SharedDeps.zig`, `emoji_color` in `font/embedded.zig`, and the
fallback in `SharedGridSet.zig`.

**Why we carry it:** plx opens its own palette with the key (the
maintainer: "ctrl+shift+p should be just passed through into plx").
hotty-blitz draws a surface's emoji from the same file, so an emoji in the
cells and one in a surface beside them are the same drawing.

**For upstream:** no. Both are product choices of ours.
