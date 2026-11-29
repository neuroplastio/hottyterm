---
title: "A scroll reaches a surface whole, with its unit and phases (GTK)"
patch: 0082-gtk-a-scroll-reaches-a-surface-whole-with-its-unit-a.patch
upstream-fit: no
---

**What it changes:** the legacy controller reads every GDK scroll event
before GTK's scroll controllers do. A touchpad's deltas are pixels, both
axes at once (the controllers report a tenth). They are precise and carry
phases: a begin, updates, and an end at GDK's stop, with the fingers'
velocity over their last 100 ms. A wheel's notches go as lines. A scroll
event has no position, so it goes where the pointer is. A surface that
takes the scroll keeps it from the controllers, except the stop, which
always passes so their own gesture ends. Otherwise the terminal scrolls as
before, and `scrollCallback` offers hotty-blitz only a finger's pan. No
upstream lines change.

**Why we carry it:** hotty 0.10's `wheel` event and a document's own
scrolling need a precise scroll's pixels and its end (SPEC §9.9). Ghostty's
path through the controllers rounds those pixels and loses the end.

**For upstream:** no. Ghostty scrolls its cells and needs none of this; its
own gap is the next patch.
