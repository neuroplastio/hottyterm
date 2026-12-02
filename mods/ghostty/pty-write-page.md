---
title: "A pty write is up to a page, not 64 bytes"
patch: 0038-termio-a-pty-write-is-up-to-a-page-not-64-bytes.patch
upstream-fit: maybe
---

**What it changes:** the pooled buffer each pty write copies from grows
from 64 bytes to 4096. A send of up to a page now reaches the program in
one `write`, instead of one write per 64 bytes. libxev still resubmits
whatever a partial write leaves.

**Why we carry it:** a round of hotty events is often a few hundred bytes.
In 64-byte writes a program could read the first piece alone and answer
it, then answer the rest again. A host pacing by those answers (V11-01,
provisional) then counted two answers for one round, and took a
short-looking latency for the link's.

**What upstream would make of it:** it may be useful upstream. A paste or a
long key sequence goes out in fewer system calls, and a program sees it in
fewer reads. The cost is that each pooled write takes a page rather than
64 bytes, and the pool keeps them once allocated.
