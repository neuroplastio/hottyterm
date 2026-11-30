---
title: "A plain click opens an OSC 8 hyperlink, though the program reports the mouse"
patch: 0014-hottyterm-a-plain-click-opens-an-OSC-8-hyperlink-tho.patch
upstream-fit: maybe
---

**What it changes:** with `hotty-link-click = plain`, a click with no
modifier opens an OSC 8 hyperlink in the cells while the program reports
the mouse too, and the pointer over one underlines it. The press on a link
is kept from the program and its release opens the link; if the pointer
leaves the press's cell first, the held press goes to the program after
all, before the motion, so a drag that starts on a link still selects.
A URL or a path Ghostty's `link` regex finds in the text still opens only
with Ctrl (Cmd on macOS) and click. Leaving a link redraws, so its
underline goes. Upstream lines: about 26 in `Surface.zig`, 9 in
`Config.zig`.

**Why we carry it:** a hyperlink is the terminal's to open, but under
reporting Ghostty gives every click to the program. The regex is a guess:
with a plain click it opened a prompt's directory together with the text
after it.

**For upstream:** maybe. Opening links with a plain click while a
program reports the mouse would help any Ghostty user, but it changes who
owns a click, which upstream would want as a setting of its own, and the
logic sits in `hotty.zig` under a setting named for hotty.
