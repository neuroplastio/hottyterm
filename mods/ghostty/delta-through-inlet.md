---
title: "A delta goes in through the inlet while a paint has the host"
patch: 0075-hottyterm-a-delta-goes-in-through-the-inlet-while-a-.patch
upstream-fit: no
---

**What it changes:** while the paint thread has the hotty-blitz host, the
stream thread hands each hotty command to the host's inlet
(`hotty_inlet_osc`) instead of waiting for the paint to end. The inlet
takes a chunk, or a delta: queued for a surface rendering away, or held
for the host's next call or render. Only a command the inlet holds for
the host still waits for it, and is handled first once the host is free.

**Why we carry it:** a program that animates sends a delta every frame.
Each one waited for the paint under way, so the stream thread spent much
of its time waiting, and the program's frame acks came late: at 144 Hz,
the ack's 95th percentile went from about 15 ms to about 1 ms. Only
`src/termio/hotty.zig` changes.

**For upstream:** no. It is hotty's own input path.
