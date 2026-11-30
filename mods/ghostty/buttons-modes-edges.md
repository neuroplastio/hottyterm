---
title: "Other buttons, edge wheels and edit-command keys go through Blitz, and a wheel is never arrows"
patch: 0026-hottyterm-other-buttons-edge-wheels-and-edit-command.patch
upstream-fit: no
---

**What it changes:** the stream handler tells Blitz the active screen and
whether DECSET 9, 1000, 1002 or 1003 is on, so a wheel at a document's edge
stays with it or goes on as SPEC §5.3 says. A key a surface gives back that
the terminal sends as an edit command is acknowledged, so a pending prefix
starts (§10.6). Primary and auxiliary presses, their releases and captured
moves are offered to Blitz, and buttons taken for a surface stay out of
Ghostty's mouse reporting; a focused element can take the menu key or
Shift+F10. Alternate scroll (DECSET 1007) starts off, as in xterm, so a
wheel on the alternate screen without mouse tracking sends no cursor keys.
Upstream lines: eight in `stream_handler.zig`, the button paths in
`Surface.zig`, the GTK surface, `apprt/embedded.zig` and AppKit, and one
in `Termio.init`.

**Why we carry it:** a program can't tell those arrows from presses: a
wheel moved selections and lists in hotty apps.

**For upstream:** no. It serves the hotty host.
