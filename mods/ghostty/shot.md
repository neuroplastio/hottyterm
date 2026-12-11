---
title: "+shot: a headless runtime that writes a surface as PNG"
patch: 0047-hottyterm-shot-a-headless-runtime-that-writes-a-surf.patch
upstream-fit: maybe
---

**What it changes:** `hottyterm +shot --size COLSxROWS (-e PROGRAM… |
--replay FILE | -)` runs a program, or feeds terminal bytes, in one
surface with no window and writes what a window would show as PNG, with
the user's config, fonts and theme. The runtime is a second build of the
tree (`-Dhottyterm-headless=true`), installed as `hottyterm-shot` beside
the app's executable; `+shot` execs it. The renderer draws as for a
window and the frame is read back: on Linux from its surfaceless EGL
device, on macOS from the Metal target's IOSurface, turned from Display
P3 back to sRGB. A shot comes at exit or end of input, after an idle
time, or at each match of a byte sequence (`--on`), where the read
thread stops parsing until it is written; each waits until the output so
far is painted. `--serve SOCKET` keeps it running for msgpack-RPC
requests, each on a fresh surface.

Hooks in upstream files: `termio/Exec.zig` (3 lines), `Surface.zig` (1),
`apprt.zig` (2), `renderer/Metal.zig` (26: no view, the size, present to
memory), `renderer/metal/Frame.zig` (2) and `renderer/generic.zig` (1):
frames in draw order, the build option and links (`build.zig`, `build/Config.zig`,
`build/SharedDeps.zig`, `build_config.zig`, `build/GhosttyExe.zig`), the
CLI action (`cli/ghostty.zig`, `main_ghostty.zig`). The rest is new:
`apprt/headless.zig`, `apprt/headless_serve.zig`, `cli/shot.zig`, `termio/hotty_shot.zig`,
`renderer/metal/Headless.zig`.

**Why we carry it:** plx and the hotty stack need pictures of exactly
what hottyterm shows, cells and surfaces together, without a display:
goldens, `plx shot`, docs. A screenshot of a window needs a session and
can't tell when a paint has landed.

**For upstream:** maybe. Ghostty has no headless screenshot. The runtime
and the trigger fit its `none` runtime and libghostty's direction; the
settle on hotty paints is ours.
