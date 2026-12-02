---
title: "A paced surface's answer releases its events during a paint"
patch: 0037-termio-a-paced-surface-s-answer-releases-its-events-.patch
upstream-fit: no
---

**What it changes:** while the paint thread has the hotty host, the stream
thread hands each OSC 7279 body to the host's inlet, as before. Afterwards
it also calls `hotty_inlet_replies`: when the body was the program's answer
to a paced surface, the events that surface held go to the program at once.
An `a=ready` that asks for no reply is taken whole, so the stream doesn't
wait for the host over it.

**Why we carry it:** hotty 0.11's paced events (V11-01, provisional) hold a
surface's frequent events until the program answers. The answer used to
wait for the paint under way, about one frame, and the program got its next
round that much later. On a local link, that was the lag at the end of a
drag that pacing added.

**What upstream would make of it:** nothing. It is hotty's own path in
`src/termio/hotty.zig`.
