---
title: "A move begins when its first scene is on the screen"
patch: 0075-hottyterm-a-move-begins-when-its-first-scene-is-on-t.patch
upstream-fit: no
---

**What it changes:** hotty-blitz hears when the frame that carries each
of a stage's scenes is on the screen (`hotty_host_scene_shown_in`),
before the name of the frame after it, and sets the move's start by the
first scene's. GTK's frame clock gives the times. The first scene is
drawn in a cycle that no frame shown asked for, so its frame's time is
a guess there: on the display's grid, or, where the display has shown
such frames at once (a variable rate, a compositor that draws on
demand), as long after the cycle as those were. When the display says
when it showed that frame, the time is said again if it was off. The
first cycle of a move names a frame again, the one after its own. A
scene that is never drawn is told nothing, and hotty-blitz ends that
wait itself after a second. The logic is in
`src/renderer/hotty_layers.zig`, `src/termio/hotty.zig` and
`src/apprt/gtk/hotty_stage_clock.zig`; no line is added to upstream's
files (the stage clock's hook moves to the end of the snapshot).

**Why we carry it:** a stage's move begins when its first scene's frame
is shown (SPEC §9.14). The fork said "shown" when it had drawn the
scene, with no time, and the first pose was made for a time a little
after the plan arrived, while its frame came 4 to 20 ms after that. The
second frame was named exactly and made up the difference at once: a
step of 9 to 24 ms at the second frame of a move whose first paint is
heavy, on a simulated display. Waiting for the display's word would
hold the first pose a frame longer in every move; with a guess the
frame after the first carries the guess's error, and no other. On
macOS a scene is told as shown now, as before.

**What upstream would make of it:** nothing; it is hotty's.
