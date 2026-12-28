---
title: "Read what the pty still holds when the child hangs up"
patch: 0068-termio-read-what-the-pty-still-holds-when-the-child-.patch
upstream-fit: yes
---

**What it changes:** the reader's gather stage, which drains the pty
and waits in `poll` when it is dry. When `poll` came back with a
hangup, the stage returned at once, also when the same result said
there was data to read. Now a hangup that comes with data only marks
the stream as hung up: the stage goes back to reading and stops when
the pty is dry, whether that shows as an error, a read of zero bytes
or `EAGAIN`. It never polls again once the hangup is seen, since a hung
up descriptor reports it forever. What is left may be more than one
buffer. The quit signal keeps its precedence, and a hangup with no data
ends the stage as before.

**Why we carry it:** a child that writes and exits while the stage sits
in `poll` gives the hangup and the data in one result, and everything it
wrote since the stage's last read was dropped: the pty held the bytes
and nobody read them. `hottyterm +shot -e cat FILE` showed it. The shot
is taken once the program's output is over, and it was a blank screen
in 5 of 160 runs before this patch (a headless build on a loaded Linux
machine, the 600 bytes of the shot test's 85x51 check), and in 6 of 200
in the run that tried the patch beside it, where the patched build gave
none in 200. The shot test failed on it now and then, so it could not
be a gate.

Only likely, not shown: a window whose command prints and exits at
once (`-e`, with the window kept open after the command) can lose the
end of the command's output the same way.

**Upstream:** nothing in it is hottyterm's. The fault is in the reader
as upstream has it, for any command that exits right after it writes.
The tests run the gather stage on a pipe and hold the pipeline's mutex
to place the last write and the hangup between the stage's dry read and
its `poll`, where they fail every time without the change.
