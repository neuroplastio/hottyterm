---
title: "An update's hold that kept a frame back owes that frame"
patch: 0066-hottyterm-an-update-s-hold-that-kept-a-frame-back-ow.patch
upstream-fit: no
---

**What it changes:** when an update's hold ends and it kept a frame of
the terminal back, no hold starts, an update's or a paint's, until the
renderer has taken a frame unheld, or 20 ms later at the latest (a window
that is not shown draws none). The hold had this rule already after its
limit and where the oldest update is in and a later one waits; this is
one more place. The bookkeeping of that frame becomes a value of its own
(`HoldOff`), with a test.

**Why we carry it:** an update's hold may begin as the one before ends.
Where updates end faster than their surfaces are painted, each hold began
before the renderer had drawn the frame that the last one kept back: the
surfaces went on and the text stood still for as long as the updates
came. The limit of 250 ms bounds one hold, not a row of them. In our test
on a simulated display, 120 updates 16 ms apart, with every paint at
the host the terminal drew no frame for the 1.9 s of a step, and now
draws 82 to 93 (30 to 39 without the hold); with two surfaces changed in
turn it drew 60 and 68, and now 108 and 110.

**What it costs:** an update that ends between a hold's end and the
renderer's frame is not held, so its cells are shown a frame before its
surface, as they are without the hold.

**For upstream:** no. All of it is in `src/termio/hotty.zig`.
