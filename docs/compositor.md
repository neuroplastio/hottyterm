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

## Stage 2b: feedback layers

A touchpad pan in hotty-draw is the first measured case. The December 6
trace reported 6–15 frames/s, about 9.5 ms median `term.render`,
terminal-lock contention and about 21 MB of pixels per frame at 3440×1440.
A tightly packed RGBA image at that size alone is 19,814,400 bytes.

**First slice.** Promote one translating group on GTK/GL. Keep three paint
runs, a fixed raster margin, inverse-mapped hit testing and a single
presentation for the answer. Measure this end to end against the CPU
`pan-shift` path before extending it to scale, rotation, incremental
refill, native Wayland subsurfaces or macOS Core Animation.

### Promotion and the layer split

In the hotty-draw canvas, the host writes feedback on the viewport.
Its zero-size `.canvas-world` child consumes the properties and combines
them with the camera position and zoom. Descendants supply all the visible
ink. Moving the viewport would move the clip and toolbar. Allocating from
the world's border box would give the mover an empty texture.

1. Resolve once at promotion. Recognize the canvas's **parsed** winning
   translate and scale declarations, including explicit inheritance and
   the variable fallbacks. Each translate axis is
   `(origin + travel + feedbackScale × (camera − origin)) × 1px`.
   Origin and travel default to zero, feedback scale to one. The scale is
   `cameraZoom × feedbackScale`, with transform origin at `0 0`. Keep the
   camera transform baked into the initial raster and apply only the
   change in host translation, with the CPU path's device-pixel rounding.
   Admit this exact binding and its isolated consumers. A changed zoom,
   rotation, another expression, additional consumer, or uncertainty about
   isolation takes the existing paint path. A class name or identical
   pixels at two sample poses cannot establish this binding.
2. Split Blitz's real paint traversal at the moving stacking group.
   Record the commands **below**, **moving** and **above**. Raster each run
   separately in the existing colour space. The below image includes
   pixels the mover obscured. The transparent above image contains the
   toolbar and other overlapping content in paint order. Empty runs need
   no allocation. Respect hoisted children, pseudo-elements, text and
   group opacity. The `inner/outer/over` bounds in `pan.rs` identify CPU
   damage. They cannot recover the three runs from a flattened frame.
3. Keep the viewport, ancestor and terminal placement clips fixed. Apply
   clips inside the moving subtree in its own coordinates. Decline an
   inseparable effect group, unsupported clip or backdrop-dependent blend.
4. Publish the absolute translation against the accepted scene. Input
   pacing, acknowledgements and wheel history continue in their ordinary
   order. Only redundant visual poses may coalesce. Hit-test stationary
   foreground first, inverse-map through the moving group inside its clip,
   then test the background. Preserve pointer-events and capture. Use the
   same pose for hits, local coordinates and presentation. Materialize
   pending host values before a style-dependent read or invalidation.

### Fixed margin and tile damage

Raster the visible clip expanded by a fixed device-pixel margin on all
sides. Record the chosen margin with the benchmark. Inverse-map the clip
at each requested pose and include the sampling footprint. On a miss,
keep the last complete presentation while producing a full CPU frame at
the new pose. Install that frame and retire the split together. `pan.rs`
remains the CPU optimization and parity reference. A forced full repaint
is the independent pixel oracle.

The held touchpad pan sends its camera delta at wheelend. During a drag,
crossing a sentinel can make the app insert world tiles **while the hold
continues**. Apply the delta to the document, revalidate the split and
raster only damaged moving-run tiles in local coordinates, including
their newly exposed ink within the backing. Publish the changed tiles at
the current pose, preserving the pose sequence and the below/above backing.
A delta that changes the binding or makes the paint groups inseparable
takes the ordinary invalidation path. A tile insertion alone never resets
the translation.

The diagnostics panel changes while the canvas is held. A single tick
can replace text, SVG chart points and legend contents, all in the above
run. Keep the existing generation and translation while repainting that
run's damage. The panel has `pointer-events:none`. The host validates the
new paint order and hit behaviour, then sends immutable paint commands to
a worker. Adjacent damaged tiles form rectangles for raster and upload.
If a pan step arrives first, show the new pose with the last complete
overlay. Install the finished overlay at the latest pose. An interactive
change uses synchronous publication so the pixels and hit target agree.
A result from before an answer or placement replacement cannot change the
new frame. The process permits four live overlay workers across active
and retiring scenes and handles excess requests synchronously.

The GTK slice uses a 128-device-pixel margin on each side and compares
paint commands to identify damaged 64×64 moving tiles. The host limits
candidate raster backings to 128 MiB. GTK also checks its context's
maximum texture dimensions before accepting a group. The store caps
live feedback pixel buffers at 192 MiB, including buffers retained by
a snapshot. Covered motion reuses all three backings.

On GTK, compare the held image to a full CPU paint to within one 8-bit
channel level. At antialiased edges where a translucent rounded toolbar
overlaps translucent moving ink, allow two levels while held. Vello and
the GL compositor round premultiplied blends differently. Require exact
RGB equality on the complete answered frame. The GTK capture test samples
the camera and toolbar together so a mixed frame fails even if the final
image matches. With `ANSWER_OVERLAY=1`, the same test changes an SVG chart
and a label during the second pan step. It requires one promotion, a
damaged upload confined to the above run, and no flat upload during the
hold. The host test also compares updated overlay backing bytes with a
fresh raster of the whole above run. Those bytes match exactly, including
the SVG strokes. In the CPU reference composition, partially covered glyphs
on the translucent diagnostic label also differ by up to two channel
levels while held. The test confines that tolerance to those glyph pixels.

### ABI, store and answer publication

On hottyterm `main` at `7e2be15`, patches 0029–0032 already let an
above-text placement on the active screen bypass the terminal draw.
`hotty_layers.Geometry` carries placement and source rectangle with the
terminal frame. `Layers.take` returns the image's versioned pixels, damage
and loops. Extend the store with separate content and pose versions for
the three ordered runs. A transform-only change wakes the presenter and
carries zero pixel bytes even when no terminal frame is exported.

GTK opts in through the optional C entry point
`hotty_host_set_feedback_layers`. It negotiates a version and registers
a callback. An older terminal loading the same library continues to receive
ordinary flat frames. Each update names the surface and carries its size-tagged
descriptor, scene generation, pose sequence, fixed clip, moving texture origin
and absolute translation. Promotion supplies the three ordered images and their
dimensions. A pose carries no pixels. Tile updates specify damage in the moving
texture's coordinates. Version 2 also identifies each changed run and its
damage rectangles, so updates to a stationary overlay can use its existing
texture. Version 1 retains the original moving-tile callback contract.
The store copies borrowed pixels during the callback
and publishes the complete snapshot under its lock. It tracks the generation
across placement replacement and checks the image ID and generation again
before requesting a flat frame after a presentation failure.

| Event | Visible result |
| --- | --- |
| Promotion | Keep the flat frame until all required backing is ready. Replace it with the complete split in one presentation. |
| Release or wheelend sent | Apply the release policy and attribute changes. Keep the held contribution through its round's answer. A release requiring CSS painting takes the document path. |
| Answer applied | Publish the program's delta or ready and the removal or rebasing of exactly the answered contribution in one presented frame. |
| Coast answered before rest | Rebase the residual displacement against the program's committed rest in the same transaction. The displayed coast remains continuous. |
| Late paint or pose | Reject stale generations and sequences, including after a surface name is reused. A busy buffer delays the whole visible swap. |

The inlet may acknowledge a round and release queued events while a
surface paints away. The visual barrier belongs at **publication of the
frame that applies the answer**. The store must never expose new camera
pixels with the old translation or old pixels with a reset translation.
Use the same handoff on cancellation, target replacement, resize, screen
switch and a return to kitty rendering.

### Delivery and acceptance

1. **Headless proof.** Start the painter split and exact binding in new
   modules on hotty-blitz `pan-shift` at `db9be40`. Coordinate the small
   hooks in `feedback/hold.rs`, `surface/feedback.rs`, `fingers.rs`,
   `lib.rs`, `inlet.rs` and `pan.rs` with the owner of `touchpad-pan`.
   Integrate against its announced tip. Flatten the three runs in tests
   and compare to an independent CPU repaint, including exact final
   pixels at rest. Cover a zero-size world, transparent ink, a
   translucent toolbar, fixed clips, device scales 1/1.6/2, an out-of-margin
   jump and a declined binding. Compare hit targets and coordinates both
   over the toolbar and through to world content.
2. **Tiles inserted mid-drag.** Drive a held drag through a sentinel.
   Insert an overlapping tile and an exposed tile during motion. Assert
   damage is confined to the affected moving-run tiles, below/above
   versions are stable, and the presented translation stays current
   even if another move arrives during raster. Compare pixels and hits
   before insertion, on the insertion frame, and after the answered end.
3. **GTK/GL slice.** In `RenderSurface.snapshotLayers`, compose the three
   retained textures in order, clip at the placement and translate only the
   moving texture. Keep the plain texture path at identity. Take one
   coherent snapshot per presentation. Capture all frames across promotion,
   margin miss, release and answer. Delay an away paint and force a busy
   buffer. Use distinguishable camera and toolbar states to detect a mixed
   frame. Run the existing full-frame client against the new library with
   the capability unrequested.
4. **Measure the slice before extending it.** Replay the same sustained
   touchpad pan at 3440×1440 in alternating `pan-shift` and GTK/GL rounds.
   Pin scene, app, wheel-hold and coalescing changes, input, display scale
   and refresh. Count distinct displayed poses/s using presentation
   feedback or timed captures. Report p50/p95 interval and `term.render`
   time, including zero-work frames, plus render-call counts, `term.lock`
   waits, store copies, actual GL upload bytes per presented frame and
   peak resident bytes. Instrument layer traffic directly because
   `term.upload` times the terminal renderer. Separate promotion, covered
   motion, tile damage, margin misses and release. **Covered motion alone
   must cause zero style, layout or raster passes, zero pixel delivery or
   uploads, and zero terminal draws.** With input at least as fast as the
   display, target one distinct pose per refresh and account for misses.

The [held canvas measurements](performance.md#held-canvas-translation-on-gtk-2026-12-06)
include both the original diagnostic overlay and the control without it.

### Feedback work after the slice measurements

Add asynchronous strip or tile refill before the sampled footprint
reaches the margin. Raster from an immutable scene snapshot off the
terminal lock. Bound memory and work in flight, reject late generations,
and preserve the full-frame fallback on a miss. Extend the binding and
footprint tests to scale, moving pivots and rotation. Reraster at the
final pose and scale. Exercise coast interruption and early/late answers.

| Presenter | Extension and verification |
| --- | --- |
| Native Wayland | Keep synchronized child subsurfaces under a common surface. For representable translations and axis-aligned scales, update position and viewport source/destination against retained shm buffers. Select the clipped source explicitly and respect fractional-scale padding. Commit siblings through their common parent together. Synchronize placement or occlusion changes with GDK's window commit. Use GTK composition for arbitrary rotation or unsupported geometry. |
| macOS | Extend `metal/HottyLayers.zig` with clip containers and retained IOSurface-backed CALayers. Present explicit position, anchor and transform updates together in a main-thread CATransaction with implicit actions disabled. Join placement changes to the existing terminal IOSurface presentation. |
| Browser | Check promotion and paint on the actual moving child with browser tooling. A scoped hint is warranted only if traces improve and stacking and containing-block semantics are preserved. |

Run the same input, screenshot and atomic-answer fixtures on each native
presenter, including overlays, resize, re-placement and fractional scale.
Measure pinch and coast and distinguish GL uploads, shm/IOSurface writes
and store copies. Use isolated worktrees and rx for builds and probes.
Export Ghostty changes as P-7 patches with one companion note each and
run `make mods` and `make check`.

## Stage 2c: animation handoff (not approved)

This proposal records the maintainer's animation objective. Implementation
requires separate maintainer approval.

Give CSS transitions and finite or infinite keyframe animations on
transform and opacity the same promotion path from their **first frame**.
Export resolved per-property segments from Stylo through Blitz, including
transform function order, reference boxes, origin, easing per segment,
delay, iteration count, direction, fill, pause and document start time.
The compositor evaluates the accepted interpolations. Blind interpolation
of six matrix coefficients would, for example, shrink a rotating square.
Use Stylo's transform interpolation and decomposition rules as the oracle.
The existing stage 2a pixel loops remain valuable for repeatable content
whose appearance changes in ways a transform or opacity cannot express.

Map the document clock to presentation time once per handoff. On retarget,
reverse, pause, resize, reduced-motion change or interruption by a gesture,
sample the old effect at the handoff time and install its replacement in
the same transaction. Let Stylo determine the new transition, including
reversal shortening and the final filled or underlying style. Track the
effects that the presenter accepted individually. Suppress their document
frame wakes while preserving other animations, wheel deadlines, carets,
resource changes and semantic completion. Hidden surfaces resume at the
phase the document clock requires. A held move yielding to a CSS release
transition must keep its position through both handoffs.

Generalize the initial three runs into an ordered tree of promoted groups
and intervening static runs. This supports concurrent siblings and nested
transform/opacity animations, clips and opacity inherited from a group.
Keep a changing paint-only or layout-dependent effect on Blitz and update
its damaged backing while eligible siblings continue in the compositor.
For recurring raster content reuse stage 2a's flipbooks and fades on all
presenters that can represent them. Animated image frames can replace a
retained texture when due. They still require decoding and fresh pixels
when the next frame is new. Independently blinking carets and scrollbar
fades are candidates for the same timed content or opacity path after
checking their paint order and damage. Preserve terminal text, backdrop
and kitty z-order. Extending native layers below text requires the
background/text split described in stage 1, with its own parity tests.

**Acceptance.** Start with a fading dot, rotating spinner
and one-shot release transition. Add reversal mid-flight, negative delay,
steps, pause/resume, alternate iterations, fill, nested opacity and a
held pan alongside unrelated motion. Compare fixed-time frames and hit
tests to Stylo. Verify that a fully handed-off animation wakes no Blitz
render loop, that mixed effects repaint only the affected backing, and
that a finite animation stops requesting frames when it finishes.
Then exercise retained flipbooks on GTK, timed image replacement, caret
blink and scrollbar fades in a scene with simultaneous text changes.
For placements under text, split the terminal background and glyph
passes around the existing kitty z bands before enabling handoff
there. Compare text, selections, cursor, transparent cells and crossing
placements against the ordinary terminal frame at each z boundary.

Measure the fading dot, spinner and release transition at fixed document
times on GTK/GL, Wayland and CA. Compare presented cadence, raster and
upload counts, idle wakeups and resident backing against Stage 2a and the
CPU path. On GTK sample active tracks from the frame clock. On macOS use
explicit CA animations for representable tracks. On native Wayland use
frame callbacks and supported geometry/alpha protocols, with GTK handling
the other tracks. Report the cost and handoff accuracy per presenter.

## Expected

For a plx window at 144 Hz, with one surface's dot pulsing:

| | per animation frame | CPU at 144 Hz |
| --- | --- | --- |
| now | ~0.9–1.5 ms (blitz from memory + upload + terminal frame) | 10–19% |
| stage 0 | the terminal frame without per-quad buffers or cell syncs | ~5–10% (to measure) |
| stage 1 | blitz from memory + a write into an IOSurface | ~2–3% |
| stage 2a | nothing in the process | ~0% |
