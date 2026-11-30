---
title: "hottyterm's packaging and defaults: no tabs, its version and font"
patch: 0010-hottyterm-windows-not-tabs-its-version-its-font-and-.patch
upstream-fit: no
---

**What it changes:** the Linux executable gets an rpath of `$ORIGIN/../lib`,
so a build unpacked anywhere finds `libhotty_blitz.so` beside its `bin/`.
The default keys for tabs, quitting, closing windows and full screen are
gone, and a new tab opens a new window; GTK's menus and header bar lose
their tab items, and macOS windows never group as tabs. `--version` and
the About windows show the release's name with the hotty and hotty-blitz
versions (`hottyterm 26.10.21-dev.1e81d70 · hotty 0.4 (hotty-blitz
0.4.0)`), from `HOTTYTERM_LABEL`; Ghostty's own version and channel are
untouched. The built-in font is Adwaita Mono (adwaita-fonts 50.0, SIL OFL
1.1, all four static faces embedded) instead of JetBrains Mono, which stays
for the tests.

**Why we carry it:** hottyterm's release archive and the packages made from
it; in hottyterm, tabs are plx's, and windows and full screen are the
window manager's (the maintainer, 2026-10-10); a person reads hottyterm's
version by its own name.

**For upstream:** no. These are product choices of ours, several of them
the opposite of Ghostty's.
