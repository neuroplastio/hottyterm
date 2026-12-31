---
title: "A hidden surface placed again gets its picture in its layer"
patch: 0074-hottyterm-a-hidden-surface-placed-again-gets-its-pic.patch
upstream-fit: no
---
**What it changes:** a surface that is a layer (above the text) and is
hidden keeps its image only for its id, its size and its place: the
pixels are cleared, and on Linux their memory is given back in place, so
the image stays a valid clear one and holds nothing. Placed again at its
size, the surface keeps that image and its placement, its layer starts
clear, and hotty-blitz is asked for the surface's frame, which goes into
the layer alone, copied once. The image takes no frames while the
surface is such a layer. One that stops being a layer gets its image
back from a whole frame, and shows nothing of an old one meanwhile.
Surfaces that are no layers keep their image through a hide, as before.
The logic is in `src/termio/hotty.zig` and
`src/renderer/hotty_layers.zig`; no line is added to upstream's files.

**Why we carry it:** a hidden surface's image missed whatever its layer
took alone (parts of frames, a stage's scenes), so it could rarely be
shown again. The fork then made a new image at the place: the frame
converted to straight alpha, transmitted, and converted back to seed a
new layer, 15 ms for a surface of 2700 by 1400 pixels, on the thread
that reads the program's output, inside the update that placed it. Where
the image had missed nothing it was shown as it was at the hide, and
what the program changed meanwhile came a frame later: outside an update
the old picture was on the screen first. Now a place costs one copy, the
picture is always the surface as it is, and such a surface holds 15 MB
less at that size. The frame is asked for when the output that placed
the surface is read to its end, or its update ends: asked at the place,
a new surface's render on the reader's thread took it along (3.9 MP
there in real plx). So the paint thread paints it. The layer starts
with clear pixels at a version of their own because the presenters keep
a texture for an image's id, and would show the one from before the
hide.

**What upstream would make of it:** nothing; it is hotty's.
