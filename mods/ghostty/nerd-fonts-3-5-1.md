---
title: "Nerd Fonts 3.5.1"
patch: 0049-font-update-Nerd-Fonts-to-3.5.1.patch
upstream-fit: yes
---

**What it changes:** the embedded Symbols Nerd Font goes from 3.4.0 to
3.5.1, taken from the Nerd Fonts v3.5.1 release
(`NerdFontsSymbolsOnly.tar.xz`, sha256 `01172f37…a69996`, as the release
lists it). It adds 214 glyphs: the devicons from U+E8F0 to U+E958
(`nf-dev-*` now runs from U+E700 to U+E958), 101 Codicons, and a few in
Seti, Font Awesome and Font Logos. Nerd Fonts also redrew about 800
existing glyphs, mostly Codicons, Seti and Weather, and refit some of
its scale rules: Powerline's U+E0A0 to U+E0A3 now keep to one cell. The
vendored `font-patcher` is the one at the tag, and the codepoint and
constraint tables are regenerated from it with Ghostty's
`nerd_font_codegen.py` and `zig fmt`. The codegen gains two names, since
3.5.1's patcher gates its sets on `basics_enabled` and
`braille_enabled`. Both are set the way the Symbols Only font is
patched. The same run on 3.4.0 reproduces the current tables byte for
byte. The dependency's URL, hash and the Nix, Flatpak and
`deps/packages.txt` entries follow it.

**Why we carry it:** hotty surfaces draw with hotty-blitz's Adwaita Mono
Nerd Font, which is patched with 3.5.1. A cell has to draw the same icon
for a codepoint that a surface draws, the newest devicons included, so
that a program such as plx can use the host's icons in both.

**For upstream:** yes. It is a routine Nerd Fonts update. Ghostty would
host the tarball on deps.files.ghostty.org rather than point at GitHub.
