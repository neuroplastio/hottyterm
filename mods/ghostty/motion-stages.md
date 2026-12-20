---
title: "Motion stages"
patch: 0049-hottyterm-hotty-0.13-s-motion-stages.patch
upstream-fit: no
---

hotty 0.13's motion stage (SPEC §5.6) is one surface over the screen whose
views hotty-blitz moves under the pointer, on its own clock, until the
program answers. hotty-blitz does all of it, and its frames are layers like
any surface's. A stage goes at the top left of the alternate screen, so the
patch tells hotty-blitz where the cursor is with each command. It also adds
the field hotty-blitz 0.13 has in its effects for placed cells, which the
native cells patch fills.

hotty-blitz 0.13 needs this patch, and it stands without the one for native
cells. `HOTTY_MOTION=0` in the environment turns motion off: the terminal
then says nothing of it to programs, and their placements work as before.
Upstream has no use for it without hotty.
