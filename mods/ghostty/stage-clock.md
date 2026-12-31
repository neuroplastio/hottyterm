---
title: "A stage that moves is paced by the display"
patch: 0073-hottyterm-a-stage-that-moves-is-paced-by-the-display.patch
upstream-fit: no
---

**What it changes:** while a hotty stage moves by the clock (a plan's
move, a release settling, the camera's coast), GTK's frame clock says
when the next frame is shown and hotty-blitz is told before it makes the
scene (`hotty_host_frame_shown_in`). So there is one scene for each frame
of the display, with the pose of the time that frame is shown. The time
comes from the compositor's presentation times (GDK's frame timings):
the display's grid, its period as it really is, and how long after a
frame clock cycle its frame is shown. A cycle that painted names the
frame after its own, because GDK holds the next cycle back until the
frame callback; a cycle that painted nothing names the next frame. A
move's first cycle names nothing: for the poses made before it the host
is told, between moves, how long such a pose waits for its frame. The
clock is kept running only while a stage moves. The logic is a file of
its own, `src/apprt/gtk/hotty_stage_clock.zig`; the host's side is in
`src/termio/hotty.zig`; four lines are added to
`src/apprt/gtk/class/render_surface.zig`.

**Why we carry it:** the fork asked for a stage's scenes by hotty-blitz's
timer, which it arms in whole milliseconds. On a display of 8.1 ms a
scene came every 9.1 ms, with the pose of the time it was made: the
picture ran 12 % fast for eight frames and stood still for the ninth, in
every move, however little the move cost. The timer stays armed: with no
presentation times from the compositor, or a hidden window whose frame
clock stands, no time is named and hotty-blitz paces the stage by its
own grid. macOS is unchanged: the display link's time does not reach
the renderer. `hotty_host_set_feedback_layers` is called directly now, as
the two new calls are: it was a weak reference, which in a program that
is not position-independent is never null.

**What upstream would make of it:** nothing; it is hotty's.
