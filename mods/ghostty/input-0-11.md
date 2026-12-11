---
title: "A held key's repeats, held events before typed bytes, and modifiers for move: hotty-blitz 0.11"
patch: 0036-hottyterm-hotty-0.11-a-held-key-s-repeats-held-event.patch
upstream-fit: no
---

**What it changes:** hotty 0.11 paces a surface's frequent events, and a
held key's repeated edit command, by the program's answers (SPEC §9.10),
and adds `move` (§9.4). `hotty.zig` moves onto hotty-blitz 0.11's ABI. A
key's auto-repeats reach `hotty_host_command` marked as repeats, so the
host can hold them and merge them into one command with `times`. Once the
program has asked for pacing (`pace=1` in any command), a write to the
pty, a key's bytes, a paste or a mouse report, first calls
`hotty_host_flush`, so whatever the host holds reaches the program before
what was typed after it. A change of the modifier keys with the pointer
over a surface goes to `hotty_host_modifiers`, and an element under the
pointer that hears `move` hears the new keys before the pointer moves.
`hotty_input` gains `time` and `pressure`. Upstream lines: one, in
`Surface.queueIo`.

**Why we carry it:** hottyterm is hotty's native host, and hotty-blitz
0.11 needs these to keep the order SPEC §9.10 promises: an Escape typed
to cancel a drag never arrives before the drag's last move.

**For upstream:** no. It feeds hotty-blitz.
