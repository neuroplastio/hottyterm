---
title: "A paced surface's answer releases its events during a paint"
patch: 0038-termio-a-paced-surface-s-answer-releases-its-events-.patch
upstream-fit: no
---

**What it changes:** while the paint thread has the hotty host, the
stream thread hands each OSC 7279 body to the host's inlet, as before.
It then calls `hotty_inlet_replies`: when the body was the program's
answer to a paced surface (its `ack`, SPEC §9.10), the events that
surface held go to the program at once. An `a=ready` that only answers
is taken whole, so the stream doesn't wait for the host over it.

**Why we carry it:** a paced surface holds its frequent events until the
program answers. Without this, an answer that came during a paint waited
for it, about a frame, and the program got its next round that much
later: on a local link, the lag at the end of a drag that pacing added.

**For upstream:** no. It is hotty's own path in `src/termio/hotty.zig`.
