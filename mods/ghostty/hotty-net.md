---
title: "A setting, hotty-net, says what a surface may fetch"
patch: 0003-hottyterm-surfaces-fetch-what-hotty-net-allows-on-th.patch
upstream-fit: no
---

**What it changes:** a new setting, `hotty-net`, in CSP syntax (`img-src
https:`), empty by default, so nothing is fetched until the user allows
it. A surface fetches only what both this and the document's own policy
allow (SPEC §7.2), and the capabilities report it. Fetches run on
hotty-blitz's threads and wake the IO loop through an `xev.Async`. The
same async now arms the surfaces' frame timer from any other thread: xev's
loops aren't thread-safe, and arming it from the app's thread raced the
loop. A HOTTY command queues a render only after it sends a reply, since
Termio already queued one for the output it came in; the second draw was a
copy that cost a refresh of its own. Upstream lines: the field in
`Config.zig`, and a call that applies it when the configuration changes.

**Why we carry it:** hotty documents may show remote images, and the user
decides from where. On gov R-22's rig a 10 Hz dashboard painted 20 frames
a second before the render fix, and a key in a hotty field took 20 ms at
p50 against 16 after it.

**For upstream:** no. It configures and drives hotty only.
