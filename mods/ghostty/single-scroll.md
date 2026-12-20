---
title: "Route a one-event touchpad scroll on GTK"
patch: 0055-hottyterm-route-one-event-scrolls-on-GTK.patch
upstream-fit: no
---

GTK can deliver the entire distance of a short touchpad scroll in the
stop. Blitz normally chooses a wheel target at the beginning of a
gesture. With only an end it could use a stale target or send the
movement to the grid underneath a canvas.

When a nonempty stop arrives without a preceding scroll, give Blitz
the movement as a begin followed by an empty end. The original event
still reaches GTK if the target declines it. A PLX navigation zone can
likewise receive start, update and end in one go. Both routing paths
belong to the Hotty adapter.
