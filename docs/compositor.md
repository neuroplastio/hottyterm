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

**Design for review, 2026-12-06.** A touchpad pan in hotty-draw is the
first measured case. The reported trace showed 6–15 frames/s,
about 9.5 ms median `term.render`, terminal-lock contention and about
21 MB of pixels per frame at 3440×1440. A tightly packed RGBA image at
that size alone is 19,814,400 bytes. A held pan changes where the world
shows. Its tiles and the toolbar can stay in their textures. The same
layer should carry a pinch, rotation, coast, CSS transition or keyframe
animation whenever the pixels and their stacking permit it. The target is
the display's cadence, including on high-refresh displays.

### What we can reuse

| Component inspected | What it provides | What stage 2b needs |
| --- | --- | --- |
| hottyterm `main` at `7e2be15`, patches 0029–0032 | An above-text placement on the active screen can bypass the terminal draw. `hotty_layers.Geometry` carries a frame's placement and source rectangle. `Layers.take` returns the versioned pixels, damage and loops for an image. | A tree *within* that placement, with independent content and geometry versions. A move must reach the presenter even when there are no new pixels or terminal frame. |
| GTK patches 0031, 0035–0036 and macOS patch 0032 | Reusable GL textures, Wayland subsurfaces and IOSurface-backed CA layers. Stage 2a already hands repeating flipbooks and fades to CA and eligible Wayland surfaces. | Clip, transform and fade child layers. GTK needs playback of retained content when it draws the layers itself. |
| hotty-blitz `pan-shift` at `db9be40` | `Feedback` composes held parts. `show_feedback` writes host properties and marks damage. After resolve, `Surface::pan_plan` checks styles, clip and paint above, then shifts integral pixels and repaints exposed strips. | Prove which paint commands move **before** admitting transform-only updates. Its current `inner/outer/over` bounds describe CPU damage. They cannot reconstruct translucent foreground or hidden background from a flattened frame. |
| Blitz and Stylo | The painter already orders hoisted stacking contexts, clips and effect groups. Stylo owns transition endpoints, reversal and keyframe timing. Blitz exposes animated nodes and the next time their output changes. | A painter entry point that can retain an ordered group, and a typed export of resolved animation tracks that a presenter can sample independently. |

### Promotion and the layer split

The hold identifies a *candidate*. In the canvas used by hotty-draw,
the host writes on the viewport, while a zero-size `.canvas-world`
inherits the feedback properties and combines them with camera position
and zoom. Its visible ink comes from descendants. Promoting the viewport
would move its clip and toolbar. Allocating from the world's border box
would produce an empty texture.

1. At promotion, resolve once and locate the actual transform consumer.
   Record a binding from the composed host values to the resolved CSS
   transform, including the reference box, pivot, base camera, CSS-to-device
   scale and translation rounding. Obtain dependencies from the cascade
   and parsed values, including custom-property inheritance and fallbacks.
   Start with the arithmetic used by the real canvas. Verify that every
   affected consumer can be represented. For example, a descendant using
   the same variable for width requires layout. Two samples with coincident
   pixels or transforms cannot establish eligibility for future values.
2. Split the real paint traversal at the moving stacking group. Record the
   commands before it, its own commands and those after it. Raster the
   **below**, **moving** and **above** content separately, using transparent
   premultiplied surfaces and the existing colour space. The below image
   must include what the mover previously obscured. The above image includes
   stationary overlapping paint, including root scrollbars where applicable.
   Empty runs need no allocation. Retain the painter's ordering for hoisted
   children, pseudo-elements, text and overlays. Apply group opacity once
   to the assembled group.
3. Keep the viewport, ancestor and terminal placement clips in their own
   coordinate spaces. Apply clips inside the mover to its content. Apply
   the fixed viewport clip after its transform. Use a mask for a rounded
   or irregular stationary clip when its coverage can be represented
   faithfully. Decline a split through an inseparable effect group, a
   backdrop-dependent blend/filter or unsupported text blending.
4. On an accepted move, update the authoritative hold values, derive the
   matrix and wake the presenter with the latest absolute state. Reuse
   the buffers. The compositor-only path bypasses DOM restyle, layout,
   raster, full-frame delivery and the terminal renderer. Keep pacing,
   acknowledgements, wheel history and input replies in their existing
   order. Only redundant visual poses may coalesce.

Hit testing needs an explicit bridge once style resolve is skipped.
Visit the stationary foreground first, inverse-map the point through the
moving group within its clip, then consider the background. Reuse Blitz's
hit rules, including pointer-events, transformed ancestors and pointer
capture. Sample the same motion and clock for hit, hover, local coordinates
and visual geometry. Synchronize pending host properties before a semantic
read or style-dependent change. A hover rule that changes paint invalidates
the affected content. A non-invertible matrix uses the document path.

### Paint ahead and recover from damage

Keep the moving raster in local coordinates. Inverse-map the visible clip
at the requested pose, round outward and include the sampling footprint.
Paint ahead on all sides, biasing extra space towards motion. The paint
traversal must admit descendants outside the *current* viewport while
respecting their own clips. Keep incremental strips or tiles with a guard
band to avoid seams. Size the margin from measured raster latency, recent
velocity, device scale and a per-window memory budget. At this resolution
three full RGBA images already approach 60 MB before overscan or buffering.
Measure peak resident bytes, count in-flight buffers, bound queued refills
and release hidden or retired content after its final reader.

Start a refill before the sampled footprint reaches the available edge.
Raster from an immutable scene snapshot off the terminal lock. Install
only the matching document, placement and raster generation. On a jump,
zoom-out or missed refill, present a complete CPU frame for the requested
pose as soon as ready. Until then keep the last complete presentation.
Never clamp the logical input, stretch an uncovered edge or reveal an
unpainted tile. During a scale or rotation the existing image may resample.
At rest, raster at the final scale and position. Track damage to each run
independently so a changed toolbar can update while a pan continues.

### One presented frame for an answer

Use an opt-in hotty-blitz C ABI callback for coherent surface updates.
The host can accept or decline promotion. One update names the placement
incarnation, document revision, scene generation and sequence, with the
ordered groups, local raster bounds, clips, transforms, opacity, optional
tracks and any newly required pixels. Pixel references must survive the
callback through explicit retention or an owned copy. A pose-only update
references an accepted scene and carries zero pixel payload. Publish an
immutable snapshot under the store lock, then notify outside it. A reader
that missed updates takes the latest *complete* state. Keep the placement
geometry associated with its terminal frame, as stage 1 does today.

| Event | Visible result |
| --- | --- |
| Promotion prepared | Keep the flat frame visible until all required backing is ready. Replace it with the complete split in one presentation. |
| Release or wheelend sent | Apply the release policy and attribute changes. The matching held contribution survives until its answer. A release transition may start now. |
| Answer applied | Apply the program's delta or ready and update exactly the parts its round answers. Build the new flat frame or revised scene at that same document time. Present its pixels, removal or rebasing of the old transform, and any continuing tracks together. |
| Late refill, old pose or second answer | Reject stale generations and sequences. An older work item cannot resurrect a retired texture or overwrite a newer placement with the same name. |

Receiving an ack at the stream inlet can release paced events before an
away paint finishes. That receipt is too early to reset a visible layer.
The barrier belongs at publication of the frame that **applies** the answer.
A coast can receive the program's committed rest while still moving.
Rebase the remaining displacement in that transaction and keep it playing.
At release, export the coast's start time, velocity, decay and rest from
the existing feedback calculation. The presenter can evaluate that motion
between inputs. Blitz only needs to sample it for a hit, interruption,
answer or scheduled semantic deadline. Apply the same rule to a timed
bounce. Verify the sampled positions against the existing hold clock.
An ordinary wheel can be answered round by round. A held pan can wait for
wheelend. Cancellation, target replacement, unplacement, resize, screen
switch and a switch to kitty rendering need the same ownership discipline.
Buffer exhaustion delays the whole visible swap.

### Animations use the same layers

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

### Presentation and fallback

| Path | Steady motion and atomic update |
| --- | --- |
| GTK, including X11 and Wayland's GTK-drawn surfaces | In `RenderSurface.snapshotLayers`, compose retained textures with GSK transform, opacity and clip nodes. Keep the pixel-aligned plain-texture path at identity. A frame-clock tick samples active tracks. Queue a widget snapshot independently of a terminal draw. Build the whole group from one scene snapshot, including the answer frame. |
| Native Wayland | Put synchronized children under the surface's own parent. For representable translations and axis-aligned crops/scales, keep shm buffers attached and update the subsurface position and viewport source/destination. Clip by selecting the visible source explicitly; a parent surface does not clip children. Use the existing fractional-scale padding and verify exact placement. Commit synchronized siblings through their common parent once. When the outer placement or GTK overlays change, synchronize that parent to GDK's window commit too. Use frame callbacks for timing and the alpha protocol for opacity when present. Arbitrary rotation, unrepresentable fractional placement, masks, or missing protocol support move the group to GTK composition atomically. |
| macOS | Extend `metal/HottyLayers.zig` with clip containers and content CALayers. Reuse IOSurfaces across pose changes. Apply position, affine transform, anchor and opacity in one main-thread CATransaction with implicit actions disabled. Install explicit CA animations for representable tracks, with matching clock, keys and model-layer final values. Use display-linked property updates for supported compositions CA cannot time exactly. Join placement changes to the existing terminal IOSurface presentation. |
| Browser host | Inspect promotion and paint in browser tooling on the actual moving child and on release transitions. The addon already writes host properties to the DOM. Only add a scoped promotion hint if it improves traces and preserves stacking and containing-block semantics. |

Keep the CPU renderer and `pan.rs` reachable for declined scenes, lost
contexts, incompatible placement, allocation failure and missing assets.
When changing presenters, first obtain a complete representation at the
same pose and time. Retire the old one in the same frame. Give back any
stage 2a loops whose pixels the new owner needs. A software presenter can
always request a full redelivery.

### Delivery order and acceptance

1. **Capture and instrument.** Pin the app, scene, hotty-blitz, host,
   refresh, scale and input sequence. Use `pan-shift` as the CPU reference
   and run both sides with the same wheel-hold and motion-coalescing
   changes. Include the release and the first answered frame. Instrument
   scene generation, pose, actual presentation, fallback reason, raster
   work and bytes copied at each backend. Existing `term.upload` times the
   terminal renderer and misses independent layer traffic.
2. **Prove the split headlessly.** Implement the painter and binding in
   new hotty-blitz modules with small coordinated hooks. Compare flattened
   output, hits and reported host values against a separate full repaint
   at controlled poses and times. Cover the real zero-size world, transparent
   ink, opaque and translucent toolbars, clipped descendants, overscan
   misses, CSS variables affecting layout, scale factors 1/1.6/2, pinch and
   rotation. Require exact final pixels against the normal renderer at rest.
3. **Deliver the first vertical slice on GTK/GL.** Add the optional ABI,
   versioned layer store, wake path and a full-answer transaction together.
   Capture every frame across promotion, release, ack and demotion. Use a
   scene whose old and new camera and overlay are distinguishable. Delay
   refills, answer during an away paint, and force a busy buffer. Each
   displayed frame must be a complete legal state, including on fallback.
4. **Bring up CA and native Wayland.** Run the same fixtures through real
   presenters. Exercise clipping, sibling order, overlay appearance, split
   resize, tab hiding, re-placement, fractional scale, reduced motion and
   presenter changes during a gesture. Compare input targets and screenshots
   against the CPU path, accounting separately for backend colour rounding.
5. **Hand off animation tracks.** Start with a fading dot, rotating spinner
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
6. **Measure and integrate.** Replay hotty-draw's same sustained touchpad
   pan at 3440×1440 in alternating CPU/compositor rounds. Count distinct
   *displayed* poses/s using presentation feedback or timestamped output
   captures. Report p50/p95 frame intervals, per-presented-frame
   `term.render` time (including zero-work frames), render-call counts,
   `term.lock` waits, and actual pixel bytes per frame. Separate GL uploads,
   CPU/shm/IOSurface writes and store copies. Record promotion, steady
   motion, refill and release separately. In covered steady motion the
   acceptance target is **zero** style/layout/raster passes, zero pixel
   bytes delivered or uploaded and zero terminal draws attributable to the
   move. With input at least as fast as the display, target one distinct
   pose per refresh and account for missed refreshes. Repeat for pinch,
   coast and the animation fixtures. Compare idle cost and memory before
   and after repeated promotions using the existing performance probes.

Use isolated worktrees and run builds, performance rounds and platform
probes through rx. Coordinate edits with the owner of the in-flight
`touchpad-pan` hooks before changing shared feedback or input files.
Export Ghostty changes as P-7 patches with one companion note each and
run `make mods` and `make check`; record the actual platform and probe
results alongside this design as each path lands.

## Expected

For a plx window at 144 Hz, with one surface's dot pulsing:

| | per animation frame | CPU at 144 Hz |
| --- | --- | --- |
| now | ~0.9–1.5 ms (blitz from memory + upload + terminal frame) | 10–19% |
| stage 0 | the terminal frame without per-quad buffers or cell syncs | ~5–10% (to measure) |
| stage 1 | blitz from memory + a write into an IOSurface | ~2–3% |
| stage 2a | nothing in the process | ~0% |
