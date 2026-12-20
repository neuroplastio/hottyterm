# Desktop PLX navigation in GTK

PLX can keep live panes and docks in the terminal grid while making
headers respond to reversible swipes. This GTK extension uses a separate
PLX namespace. Hotty 0.13 on its own does not imply support.

Launch a client that registers navigation zones in a new terminal process.

```sh
hottyterm --gtk-single-instance=false -e /usr/bin/env PLX_DESKTOP_PODS=1 plx --layout
```

The environment flag selects the desktop layout in the client. Hottyterm
uses the registration from that client. The flag alone has no effect on
terminal input.

## Registration

Use the alternate screen with a Hotty host, the viewport at the bottom,
mouse reporting enabled, SGR encoding and mouse mode 1000, 1002 or 1003.
In the following messages OSC means ESC ] and ST means ESC backslash.
Omit the spaces around the message body.

```text
OSC 7280;plx-nav;1;zones;C,R,W,H;C,R,W,H ST
OSC 7280;plx-nav;1;zones ST
```

Send up to 64 rectangles in cells, each with a zero-based column and row
and a positive width and height. The right and bottom edges are exclusive.
Use decimal integers from 0 to 65535. A malformed message leaves the list
intact. A valid replacement takes effect on the next gesture. The second
form clears all zones and cancels capture. Reset and leaving the alternate
screen also clear the list.

Register headers and navigation edges. Keep PTYs, docks, squares, Pin and
the divider outside the zones. A divider uses Hotty's existing touch area
with its resize axis. Interactive Hotty targets retain their gestures.

## Swipe reports

```text
OSC 7280;plx-nav;1;swipe;DEVICE;PHASE;C;R;DX;DY ST
```

An unmodified precise scroll (`pad`) or single finger (`touch`) that starts
on ordinary cells inside a zone can begin a swipe. C and R stay fixed at
the original cell. Touch starts after 6 CSS pixels. A tap remains a click.
Wheel steps and gestures starting outside a zone keep their usual routing.

- `start` reports zero displacement.
- `update` reports signed cumulative integer CSS pixels, positive right and
  down. Use the latest values directly. A reversal can cross zero. The pad
  uses the negative of GDK's precise scroll distance without a wheel
  multiplier, so the system scroll direction setting applies.
- `end` carries the final displacement. If GDK merged movement into the
  stop, the host sends the last update first and consumes the stop.
- `cancel` abandons the gesture, including on loss of focus, resize or a
  second finger during an active swipe. Discard any tentative visit.

PLX decides whether to commit a visit on release. Pausing sends no end.
For a pad, the host relies on GDK's scroll stop. A missing stop can keep a
capture open, and stop timing depends on the compositor.

## Overview

While zones are registered, a two-finger pinch can start over ordinary
cells anywhere in the viewport. On release below 0.86 of the initial span,
the host emits one SGR Ctrl+wheel-down press (button code 81) at the
original pointer or two-touch midpoint. A cancelled pinch or a reversal
back above threshold sends no press. PLX checks the origin against the
work area before opening the overview. The swipe zones do not define
that area.

Once the overview is open its Hotty target receives scrolling. GTK can
merge the last movement into the stop. When the target takes it, the
host consumes the combined event so the terminal does not also emit SGR
wheel steps. If the entire gesture arrives in a single event, the host
hit-tests the current target and delivers the movement once, even
immediately after a touchscreen gesture. A plain terminal outside the
target still scrolls normally.

## Check a build

Create two children, return to their parent, then press `Ctrl+b w c` and
`Ctrl+b w p`. Drag a child header halfway, pause, cross the origin and
release near the start. Check that the parent stays put, the pause holds
the same pixels and no visit is added. A vertical swipe past the commit
threshold should change children once on lift. Test cancellation, an
ordinary tap, a divider drag and both kinds of pinch separately.
