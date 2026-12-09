---
title: "+shot: a headless runtime that writes a surface as PNG"
patch: 0048-hottyterm-shot-a-headless-runtime-that-writes-a-surf.patch
upstream-fit: maybe
---

**What it changes:** `hottyterm +shot --size COLSxROWS (-e PROGRAM… |
--replay FILE | -)` runs a program, or feeds terminal bytes, in one
surface with no window, and writes what a window would show as PNG, with
the user's config, fonts and theme (`--help` has the flags). The runtime
is a second build of the tree, `-Dapp-runtime=none
-Dhottyterm-headless=true`, installed as `hottyterm-shot`; `+shot` execs
it. The renderer draws on its surfaceless EGL device as for a window,
with CPU frames read back. A shot comes when the program exits or the
input ends, after an idle time, or at each match of a byte sequence
(`--on`, default `\e[?2026l`), where the read thread stops parsing until
the shot is written. Every shot first waits for the stream to settle: no
synchronized update open, no hotty paint in flight, nothing dirty.

Hooks in upstream files: the read thread's `processOutput` and EOF in
`termio/Exec.zig` (2 lines), the child-exit message in `Surface.zig` (1),
the runtime switch in `apprt.zig` (2), the build option (`build.zig`,
`build/Config.zig`, `build/SharedDeps.zig`, `build_config.zig`,
`build/GhosttyExe.zig`), the CLI action (`cli/ghostty.zig`,
`main_ghostty.zig`). The rest is new: `apprt/headless.zig`,
`cli/shot.zig`, `termio/hotty_shot.zig`.

**Why we carry it:** plx and the hotty stack need pictures of exactly
what hottyterm shows, cells and surfaces together, without a display:
goldens, `plx shot`, docs. A compositor screenshot needs a session and
a window and can't tell when a paint has landed.

**For upstream:** maybe. Ghostty has no headless screenshot. The runtime
and the trigger fit its `none` runtime and libghostty's direction; the
settle on hotty paints is ours.
