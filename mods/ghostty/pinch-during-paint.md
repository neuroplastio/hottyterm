---
title: "A pinch's updates during a paint go to the paint thread"
patch: 0046-hottyterm-a-pinch-s-updates-during-a-paint-go-to-the.patch
upstream-fit: no
---

**What it changes:** while the paint thread has hotty-blitz, an update of
a touchpad pinch that a surface has no longer waits on GTK's main thread.
It merges into the update waiting, if any (the latest scale and position,
the centre's moves and turns added up), and the paint thread hands it
over before its next paint, as it does a scroll's (`takePending`). The
pinch's begin and end still go to the host themselves, after anything
waiting.

**Why we carry it:** each update waited about 11 ms for the paint under
way, often twice, and with an update every frame the main thread never
got to present one: a pinch over hotty-draw's canvas showed nothing until
the fingers lifted.

**For upstream:** no. It is hotty-blitz's input path.
