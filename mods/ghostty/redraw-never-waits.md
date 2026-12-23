---
title: "A renderer thread never waits for the app to redraw (GTK)"
patch: 0060-gtk-a-renderer-thread-never-waits-for-the-app-to-red.patch
upstream-fit: yes
---

**What it changes:** after each frame, the OpenGL renderer asked the app
thread for a redraw through the app's queue of 64 messages, and waited for
room in it, with its draw mutex held. The app thread takes the same mutex
when a surface closes (`displayUnrealized`), and only the app thread empties
the queue. With the queue full, both waited forever and every window froze.
The wish is now a flag on the surface, which the app thread takes once it
has emptied the queue. It never blocks, and several wishes make one redraw.
Upstream has had this since it stopped using GtkGLArea (2f0b65346, 2026-08).

**Why we carry it:** hottyterm hung for good when a few windows drew while
others closed on a slow or busy machine.

**For upstream:** yes. It is upstream's own code, any GTK user can meet it,
and nothing in the patch is ours. A child's exit and a title still go
through the queue and may wait for room, but not with the mutex held.
