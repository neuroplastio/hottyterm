---
title: "Input over cells in a program's zones"
patch: 0059-hottyterm-input-over-cells-in-a-program-s-zones.patch
upstream-fit: no
---

**What it changes:** hottyterm offers hotty 0.13's input zones (SPEC
§9.13). A program that reads the mouse names rectangles of its screen
where a swipe, a two-finger gesture, a touchpad's pinch or a wheel with
given keys (Super included) becomes its events, and hotty-blitz decides.
hottyterm gives it what only the terminal knows: padswipe where the
platform tells a touchpad's touch and lift (AppKit, and GDK on Wayland;
X11 gets zones without it), whether a scroll's begin follows a stop rather
than a pause (where the platform tells each lift, a pause is the fingers
resting, and the scroll goes on to its stop), AppKit's cancelled phase, the scrollback shown, and over a
surface the pointer's point on the screen, a finger's included, so that
two fingers on a surface no element asks a gesture of reach the zone
beneath. A pinch over the cells reaches hotty-blitz and stays Ghostty's
zoom where no zone takes it. With another finger down, on the cells or a
surface, every move of a finger on the cells reaches the host, and before
a second finger touches, where the first on the cells has gone. The private PLX swipe
path still comes first. While a paint is under way, a scroll waits for
the surface that took the last only on the same stream, and what waits
goes before anything new.

Upstream lines: one in Surface.zig's focus callback, which cuts what a
zone holds when the window loses focus.

**Why we carry it:** pagers, editors and canvases in the terminal take a
swipe, a pinch or Cmd+wheel without a surface, and without escape codes of
their own.

**For upstream:** no. It serves hotty programs.
