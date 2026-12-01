# Toward the browser's compositor (proposal, 2026-11-27)

A browser animates `transform` and `opacity` without restyling, painting or
even waking the page: the element is a layer, painted once, and the
compositor (on macOS, Core Animation in the window server) moves or fades it
each frame. hottyterm today does the opposite for every animation frame:

1. hotty-blitz plays the frame from memory (0.9.1+), about 0.15 ms.
2. hottyterm uploads the changed rectangles to the surface's texture
   (`term.upload`, 0.17–0.3 ms on a 144 Hz Mac at 3440×1440).
3. Ghostty encodes and presents the whole terminal frame (`term.draw`,
   0.5–1 ms), with every cell buffer synced again.

At 144 Hz that's 10–19% of a core for a pulsing dot. Every animation plx
draws is opacity or transform (dot, miniature, typing dots: opacity;
spinner: rotate), which is exactly what a compositor runs for free.

This plan avoids capping frame rates on purpose. It cuts the cost of a
frame instead.

## Stage 0: waste in the current path (days)

Landed: patches 0027 and 0028, and glifo's decode on a miss (hotty-blitz).
Region uploads are left for stage 1, which replaces them. On Linux's
headless display, the plx-like page went from 3.11G to 2.46G instructions
per 10 s (-21%, three alternating rounds). That display renders on the
GPU (amdgpu).

Found in a sample of that Mac:

- **A new Metal buffer for every image quad, every frame** (`image.zig`
  `drawQuad`, `newBufferWithBytes`). plx places about 25 surfaces, so that's
  3,600 allocations a second at 144 Hz. Fix: one instance buffer per frame
  for all quads, or `setVertexBytes`.
- **A command buffer and a staging buffer for every region uploaded**
  (`Metal.zig` `replaceTextureRegions`). Fix: a staging ring, encoded into
  the frame's own command buffer.
- **The cell buffers are synced again on frames where no cell changed.**
- **glifo decodes a colour emoji's PNG on every draw, cache hit or not**
  (`glyph.rs`, `Pixmap::from_png` before the atlas lookup). Its size can come
  from the PNG's header, with the decode only on a miss. It's 7% of that
  sample, in a window that repaints text.
- **Something in the maintainer's own workspace repaints all the time**
  (style, layout and text paint, about half a core). Find it with a bundle
  from `diag-macos.sh --trace-dir`.

## Stage 1: a surface is a layer (weeks)

Landed: patches 0029–0032 (`mods/ghostty/layers*.md`). A surface placed
above the text on the active screen is a layer on both platforms. Surfaces
under the text, and the stacking split below, are still drawn in the
terminal's frame. What was built differs from the plan below in three ways:

- hotty-blitz still paints into its own buffer. hottyterm keeps a store of
  premultiplied pixels per layer and copies only the changed rectangles on
  to the compositor, so the C ABI is unchanged.
- On Linux the layers are GL textures in GTK's scene, not offloaded
  subsurfaces. GTK 4.24 uploads a memory texture whole even with an update
  region, so hottyterm updates its own GL textures with `glTexSubImage2D`.
- A paint that changed only layers ends without a terminal frame, and so
  does a hold that kept no frame back (patch 0029).

Measured, with the plx-like page and its animations:

| | before | layers |
| --- | --- | --- |
| Linux, 3440×1440 at 144 Hz, AMD GPU | ~14% | ~9% |
| macOS probe runner (virtual M1), plx page | 13.1% | 6.8% |
| macOS probe runner, one pulsing dot | 8.6% | 4.0% |

On Linux, what's left is GTK's own frame at the display's rate (~5%) and
the paint thread, which wakes about 400 times a second instead of once per
refresh. Layers blend in sRGB, as browsers and macOS do, so translucent
surfaces over the text look a little darker on Linux than before.

The plan, as proposed:

On macOS, each placed hotty surface gets a `CALayer` whose contents is an
`IOSurface`. hotty-blitz paints damage straight into the IOSurface's memory
(shared with the GPU on Apple Silicon: no upload, no copy), and the
terminal's Metal frame no longer draws surfaces.

- A change to a surface alone writes pixels and marks the layer's contents
  changed. The window server composites, and no terminal frame is encoded.
- Stacking follows kitty's z. The terminal splits into a background layer
  and a transparent text layer, with below-text surfaces between them and
  above-text ones on top.
- Placement, scroll and clip move layers in a `CATransaction` with actions
  off, once per terminal frame.
- Two or three IOSurfaces per surface, since the window server reads one
  while hotty-blitz writes the next. Damage is copied forward.
- On Linux, GTK 4.14's `GtkGraphicsOffload` puts a dmabuf texture on a
  Wayland subsurface where the compositor supports it. Elsewhere it keeps
  the GPU composite, with stage 0's costs gone.

The C ABI changes (hotty-blitz paints into a buffer the host owns, per
surface). The spec does not.

## Stage 1 on Wayland: layers are subsurfaces (days)

Measured on a headless sway with an AMD GPU, one 30×2-cell surface with a
pulsing dot at 144 Hz: 0.08–0.09 cores in all, of which GTK's main thread is
0.052, Mesa's submit thread 0.011, and the paint thread 0.004. hotty-blitz
draws each frame from its loop cache in 0.01 ms. The main thread's profile is
GTK's own (libgallium, GTK's snapshot and widget code, GObject type checks):
every animation frame of a GL-texture layer is a snapshot and a GSK render of
the whole window. So on Wayland a layer gets out of GTK's frame altogether.

**Each layer is a `wl_subsurface` of the window's `wl_surface`, in desync
mode, and the paint thread commits its pixels** right after it paints (the
store's notifier). The compositor composites it, as the window server does on
the Mac. An animation frame costs the main thread nothing but reading the
buffer's release off the socket, which wakes it anyway.

- **The buffer is `wl_shm`,** one memfd pool per buffer, ARGB8888 (the
  format every compositor has), premultiplied, swizzled from the store's
  RGBA as on the Mac. A frame copies the rectangles that changed, then
  attach, damage, commit, flush: no GPU work in hottyterm, no GL context on
  the paint thread, no Mesa submit. The compositor uploads the damage
  (wlroots uploads only the damaged part of an shm buffer). A dmabuf would
  need a GL or Vulkan context on the paint thread, a GPU submit and a fence
  for a few hundred pixels, and the compositor imports it per commit too.
  Worth it only for large layers that change whole, which plx has none of.
- **Up to three buffers a layer.** A write goes to the newest buffer when
  the compositor has released it (wlroots releases shm as soon as it has
  uploaded), else to another free one, brought up to date from the store's
  newest pixels with what it missed. Releases come on the default queue, so
  GTK's main loop dispatches them; buffers are destroyed only there. When
  all three are held the frame stays in the store, and the next release
  commits it.
- **Clipping is the copy.** The buffer holds only what shows: the placement,
  within the terminal's frame and the clips of the widgets around it, clear
  outside. `wp_viewport.set_destination` gives its size in surface units.
  Positions and sizes on Wayland are whole surface units; at scale `n/120`
  a multiple of `120/gcd(n, 120)` units is a whole number of device pixels,
  so the buffer is that much wider and taller, rounded out, with the
  placement inside at its exact pixel. Each buffer pixel lands on one device
  pixel: no resampling, text stays sharp. At scales 1 and 2 that is no
  padding or one pixel. A scroll that keeps the visible part only moves the
  subsurface; one that changes what is clipped writes a new buffer. A
  placement shown at another size than its pixels stays a GL texture.
- **Stacking.** A subsurface is above or below the whole window surface, so
  whatever GTK draws over the terminal (the search bar, the URL label, the
  resize and read-only overlays, the bell border, the unfocused-split dim,
  the drag handle, the drop highlight, the scrollbar, toasts, and dialogs
  drawn in the window such as the command palette or a close confirmation)
  would be under the layers. Popovers, menus and tooltips are surfaces of
  their own, above. The selection and the cursor are in the terminal's
  frame and were under layers already; the hotty menu is a layer itself.
  So **a layer GTK draws something over is a GL texture again** for as long
  as it is covered, and so is a later layer that overlaps one. What GTK
  draws is read from its own render nodes after each frame it paints: for
  every widget painted after the terminal (the later siblings of the render
  surface and of each widget around it, up to the window, less popovers),
  the bounds of its last render node. A widget that draws nothing (an
  unrevealed revealer, the idle drop target, a faded scrollbar) has none.
  A floating window's rounded corners count as drawn over. A widget's
  render node exists only once GTK has painted it, so what is new is caught
  from where the widgets are laid out, which is known before: the frame
  clock's layout phase compares it with the last paint's, and if a widget
  appeared, moved or went (the search bar opened, a toast came), the
  terminal's snapshot runs in that frame, though the terminal didn't
  change, and GTK draws every layer for that one frame. After it paints,
  the render nodes are read and the layers it doesn't cover are
  subsurfaces again. So something that appears is never under a layer,
  and when it goes, the switch back is in step.
- **GTK's own offload of the terminal is off while a layer is a
  subsurface.** GTK restacks its subsurface only when its stacking changes,
  so one it made after ours would sit above the layers. Off is what the
  terminal already gets whenever there are layers: its snapshot is no
  longer a lone texture, which offload needs. GTK draws the layers of the
  frame that turns offload off, so it is off before any subsurface shows.
- **Moving in step with the terminal.** Where a layer shows comes with the
  terminal's frame. `set_position` and the stacking are state of the
  window's surface, so they go out in the render surface's snapshot and
  apply with GTK's commit of that frame. When the buffer must change too (a
  clip, a resize, the scale), the subsurface is put in sync mode for that
  frame and its commit waits for GTK's; it goes back to desync at the frame
  clock's after-paint, once GDK has committed. Pixels the paint thread
  commits meanwhile wait with it. A frame that doesn't move a layer leaves
  its subsurface alone. A move of the render surface without a new frame (a
  split dragged) is caught in the frame clock's layout phase.
- **Fractional scale** is GTK's (`gdk_surface_get_scale`, from
  `wp_fractional_scale_v1`), with the padding above. Without that protocol
  GTK draws at the next whole scale and the compositor scales the window,
  layers alike.
- **Hiding and going.** A layer covered, or gone from the frame, has a
  NULL buffer attached in sync with GTK's commit, and a gone one is
  destroyed after it. An unmapped render surface (a zoomed split, a hidden
  tab) hides its layers; an unmapped window hides its subsurfaces with it.
  GTK keeps a `wl_surface` for the life of its `GdkSurface` (4.24 makes it
  at construction), so a new one comes with a new realize, and unrealize
  destroys every subsurface. Their input region is empty: the pointer stays
  GTK's.
- **The objects.** The parent is `gdk_wayland_surface_get_wl_surface` of
  the native. `wl_subcompositor`, `wp_viewporter` and `wl_shm` are bound
  by the winproto's registry, which Ghostty already keeps on GTK's
  `wl_display` (main thread, default queue). libwayland's requests are safe
  from any thread; a lock per render surface keeps the main thread's
  placement and the paint thread's commits apart.
- **Without subsurfaces** (X11, or no `wl_subcompositor` or
  `wp_viewporter`) a layer is the GL texture it is today.
- **Not done:** frame callbacks. A window the compositor suspends
  (`xdg_toplevel`'s suspended state, which GTK reports) plays nothing: the
  terminal counts as hidden and its surfaces ask for no frames. One hidden
  without being suspended has its layers committed at the paint thread's
  pace, as they were drawn before. (Loops handed over in stage 2a wait for
  their frame callbacks.)

**What it saves**, on the same headless sway at 2560×1440 and 144 Hz, one
30×2-cell surface, per thread over 10 s (two rounds each, which agreed to
0.002 cores):

| page | GL textures | subsurfaces |
|---|---|---|
| pulsing dot | 0.070 cores: main 0.047, Mesa submit 0.011, paint 0.005, io 0.005 | 0.015: paint 0.006, main 0.004, io 0.004 |
| spinner | 0.069 | 0.015 |
| three dots | 0.069 | 0.015 |

(The trace thread, 0.002–0.004 in every run, is the rig's.) Over the
whole process, interleaved A/B rounds give 0.07–0.08 cores against 0.02 for
each of the three, and 0.00 for both with a still surface or none. GTK
presents
1.6 frames a second instead of 144 for an animated layer, the cursor's
blink; the main thread now only dispatches buffer releases, and the
paint thread's extra 0.001 is the copy into the shm buffer. A still
surface and none cost the same as before. The pixels are the same: a
still layer's screenshot matches the GL path's exactly, a translucent one
over text within 1 per channel on its anti-aliased edges, and the pulsing
dot's coverage within rounding at the same phase. A toast over a layer
draws above it (the layer is a texture while covered), and a layer
scrolled with the text lands where the texture did.

Not verified: Hyprland (it has its own subsurface and shm code, not
wlroots'; how soon it releases a buffer decides how many a layer uses),
fractional scales (the headless output was at 1), and X11 and other
compositors without `wp_viewporter`, which keep the GL path untouched.

## Stage 2a: the loops run in the compositor (weeks)

Landed on macOS: hotty-blitz 0.10.2 and patches 0030 and 0032
(`mods/ghostty/layers*.md`). Once its loop cache has seen a surface's
infinite animations whole, hotty-blitz offers them through
`hotty_host_set_loops`, after the surface's frame: regions of that frame,
each a flipbook (images and discrete keys) or a fade (an opaque high image
over a low one at a linearly keyed opacity), with its period and where it
is in it. What was built:

- A layer takes the offer into the store beside its pixels, and the main
  thread gets both in one take. A surface that is no layer (a backdrop,
  under the text, on the other screen) declines it, and hotty-blitz goes
  on drawing that surface. Once a surface's loops are taken, hotty-blitz
  draws no frames of it and asks for none.
- Each loop is a sublayer of the surface's content layer. A flipbook is a
  discrete `CAKeyframeAnimation` on `contents`: CGImages shared by the keys
  that show them, with key times at each key and a last one at 1, as
  Apple's docs ask for discrete mode. A fade is two sublayers, the high
  image's opacity keyframed linearly. Each one's `beginTime` is set as far
  back as the loop is into its period, on Core Animation's clock.
- The loop images are the rect's whole pixels, not something drawn over
  the frame: the IOSurface shows each loop's rectangle cleared while it
  plays.
- Taken off (`n == 0`, or a redeliver), the loops leave the store with the
  frame that follows, under its lock. The main thread removes the
  sublayers and writes the pixels back in the same transaction.
- A surface that is removed, hidden or unplaced loses its sublayers with
  its layer. On Linux, see "Stage 2a on Wayland" below.

Measured with the idle probe (`scripts/probe-macos-idle.sh`) on the probe
runner (a virtual M1, 3 CPUs), hottyterm's CPU over 10 s, in two runs of
stage 2a:

| | stage 1 | stage 2a |
| --- | --- | --- |
| static surfaces | 1.5% | 0.5%, 1.1% |
| one pulsing dot | 4.9% | 0.3%, 0.4% |
| plx page | 5.6% | 0.4%, 0.3% |
| plx page, minimized | 0.0% | 0.0%, 0.1% |

With the loops handed over, no thread of hottyterm's is above 0.1%, and
the dot's `sample` finds every thread waiting. The probe's check matches
each animated element of a strip (the dot, a fade, a square turning in
steps, a colour swapping) between the two builds. Every shot of each
element has an exact match on the other side, both ways.

### Stage 2a on Wayland

Landed as patch 0036 (`mods/ghostty/layers-wayland-loops.md`), on the
subsurfaces of stage 1. X11, and a layer GTK draws, are as before.

- A layer's loops play in subsurfaces of its own, over its pixels, which
  are cleared where they play. A flipbook is one shm buffer per image,
  attached as its keys come, on one GLib timer for the window. A fade is
  its two images, the high one at the curve's opacity through
  `wp_alpha_modifier_v1` (sway 1.12, Hyprland 0.57), set at each frame
  callback. A compositor without it gets no fades: they are refused, and
  hotty-blitz paints them.
- Each commit of a loop waits for its frame callback before the next, so
  a hidden window, which gets none, plays nothing until it shows.
- Each subsurface is padded to whole surface units, as the layer is at a
  fractional scale, so each image pixel lands on one device pixel.
- A layer plays loops only while it is a subsurface. One GTK draws (an
  overlay over it) gives them back: the store asks the terminal's thread
  for a redeliver, and hotty-blitz paints them again. Once the layer is a
  subsurface again, the offer it refused meanwhile is asked for again. The
  one frame GTK draws every layer in because an overlay came or went keeps
  them, showing the loop as it was at the handover; the next frame
  decides.

hotty-blitz keeps a loop as frames while they fit 8 MB a surface, and
only past that as a fade: a small pulsing dot is a flipbook of a frame
per vsync. Measured on the headless sway of stage 1 (2560×1440, 144 Hz),
per thread over 10 s, 30×2 cells (the panel 80×20), at load under 8:

| page | stage 1 (subsurfaces) | stage 2a |
|---|---|---|
| pulsing dot (flipbook, 174 keys) | 0.015 cores: paint 0.007, io 0.004, main 0.003 | 0.007: main |
| spinner (flipbook) | 0.014 | 0.010: main 0.008, renderer 0.002 |
| three dots (one flipbook) | 0.014 | 0.007 |
| pulsing 600×300 panel (fade) | 0.060: paint 0.048 | 0.005 |
| still surface | 0.000 | 0.000 |

An earlier round, at load 5, agreed within 0.006. hotty-blitz's threads
are idle in 2a; what is left is the main thread attaching a flipbook's
145 keys a second, or setting a fade's opacity once a frame. The pixels
are the same: each shot of the dot is the flipbook image due at its time
(within 2 per channel), and within 6 of a stage-1 shot; every shot of
the panel is within 1 of a stage-1 shot, both ways; the spinner's ink and
centre over 200 shots are the same as stage 1's. With the search bar
opened and closed over the dot, its loops went back to hotty-blitz when
the bar covered it and were handed over again when it closed.

Not verified: a hidden window (the headless sway suspends nothing),
Hyprland, and fractional scales on a real display (a unit test checks the
padding at 1.6).

The plan, as proposed:

hotty-blitz's loop cache already holds, checked pixel for pixel against a
full paint, what a compositor needs:

- a `Fade` region is two images and an opacity curve: the high one over
  the low one at the loop's opacity, which is the blend it draws today;
- a `Frames` region is a flipbook: the images at each phase.

Handed to the host as sublayers of the surface's layer, a fade becomes a
`CAKeyframeAnimation` on `opacity`, and a flipbook becomes one on `contents`
(discrete). They repeat with the loop's period, from its start time. The
window server then runs them at the display's rate, with no work in
hottyterm or hotty-blitz per frame. Any change the loop cache already drops
on (a delta, input, damage outside the regions) takes the animations off
and goes back to painting.

On Linux the GL compositor plays them per vsync from a texture array, with
an index or weight uniform: no hotty-blitz work and no upload, only the
composite.

## Stage 2b: true layers (months, only if needed)

hotty-blitz promotes elements whose animations move only transform and
opacity into layers of their own, as Chrome and Safari do. That covers
transitions and non-repeating animations, which 2a doesn't. It has the hard
parts browsers have:
- overlap and squashing;
- ancestors' clips and rounded corners;
- text on transparent layers;
- hit testing mid-animation;
- keeping CA's clock and the document's in step.

Worth it only if a measured case needs it: transitions are short, and
loops are what runs all day.

## Expected

For a plx window at 144 Hz, with one surface's dot pulsing:

| | per animation frame | CPU at 144 Hz |
| --- | --- | --- |
| now | ~0.9–1.5 ms (blitz from memory + upload + terminal frame) | 10–19% |
| stage 0 | the terminal frame without per-quad buffers or cell syncs | ~5–10% (to measure) |
| stage 1 | blitz from memory + a write into an IOSurface | ~2–3% |
| stage 2a | nothing in the process | ~0% |
