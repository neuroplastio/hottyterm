---
title: "Composite retained views and native cells on Metal"
patch: 0058-hottyterm-composite-views-and-native-cells-on-Metal.patch
upstream-fit: no
---

A moving Hotty view can reuse the same pixels for many frames. Give
the macOS presenter the terminal's Metal queue and the texture that
goes with each frame. Keep an IOSurface per source buffer, and adjust
Core Animation sublayers for the clips, order, opacity and fractional
positions of views. Translated panes and canvas feedback share the
presenter. If building a scene fails, request a complete flat frame.

At rest a hole shows the live terminal. The first moving frame blits
the bound rectangle to a separate Display P3 texture. A reversal can
show that same snapshot after crossing the switch to a document.
The terminal keeps receiving ordinary escape sequences throughout.

The store, native cell binding and presenter callbacks implement Hotty
features specific to this fork. Two existing hook lines in upstream
Metal.zig pass the queue and texture. One hook in Surface.zig attaches
the presenter before the PTY can send its first capability query.
