---
title: "GTK gestures for PLX navigation"
patch: 0053-hottyterm-GTK-gestures-for-PLX-navigation.patch
upstream-fit: no
---

A desktop PLX layout has live terminal panes under its headers. Register
only the header and edge cells that start a swipe, using the PLX OSC 7280
namespace. Send cumulative displacement until lift or cancellation so a
finger can pause or reverse without changing visits. Keep the final delta
when GTK delivers it with the stop, and consume that stop exactly once.

While registered, a pinch on ordinary cells can also request the overview.
Leave interactive surfaces to Hotty and check touch ownership again when a
press bubbles up so the divider keeps its primary drag.

The PLX client chooses the zones and interprets the gestures. Neither the
registration nor its replies are part of Hotty 0.13 or a general terminal
interface.
