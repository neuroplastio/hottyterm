---
title: "A press and a move carry their pointer's kind (GTK)"
patch: 0081-gtk-a-press-and-a-move-carry-the-kind-of-pointer-the.patch
upstream-fit: no
---

**What it changes:** before the other controllers, the legacy controller
reads the GDK device of every press, release and move. A pen is known by
its tool, or else by its device's source. A touchpad counts as one only
where GDK tells it apart from a mouse, which Wayland seldom does. Anything
else is a mouse. hotty-blitz tells a 0.10 program when the kind changes and
puts it on presses, clicks and drags (SPEC §9, `pointer`). A pen's barrel
button, its secondary one, is the platform's context gesture. No upstream
lines change.

**Why we carry it:** a drawing program draws with a pen differently from a
mouse, and only the host knows which one moved.

**For upstream:** no. Ghostty's mouse reports carry no device kind.
