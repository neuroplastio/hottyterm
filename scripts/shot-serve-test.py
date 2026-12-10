"""The +shot --serve checks, run by shot-test.sh after the one-shot ones.

  python3 scripts/shot-serve-test.py SHOT OUT

SHOT is hottyterm-shot; OUT holds shot-test.sh's inputs and its one-shot
PNGs, which a served shot of the same bytes must equal byte for byte.
Prints `ok` and `FAIL` lines; exits 1 when any check fails.
"""
import os, socket, stat, struct, subprocess, sys, time

SHOT, OUT = sys.argv[1], os.path.abspath(sys.argv[2])
CONF = ["--config-default-files=false", "--config", f"{OUT}/pinned.conf"]
failed = False


def ok(msg):
    print(f"ok   {msg}")


def bad(msg):
    global failed
    failed = True
    print(f"FAIL {msg}")


def enc(v):
    if v is None:
        return b"\xc0"
    if isinstance(v, bool):
        return b"\xc3" if v else b"\xc2"
    if isinstance(v, int):
        return bytes([v]) if 0 <= v < 0x80 else b"\xce" + struct.pack(">I", v)
    if isinstance(v, str):
        b = v.encode()
        return b"\xdb" + struct.pack(">I", len(b)) + b
    if isinstance(v, bytes):
        return b"\xc6" + struct.pack(">I", len(v)) + v
    if isinstance(v, list):
        return bytes([0x90 | len(v)]) + b"".join(enc(x) for x in v)
    if isinstance(v, dict):
        return bytes([0x80 | len(v)]) + b"".join(enc(k) + enc(x) for k, x in v.items())
    raise TypeError(v)


class Conn:
    def __init__(self, path):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.settimeout(30)
        self.s.connect(path)
        self.buf = b""
        self.id = 0

    def take(self, n):
        while len(self.buf) < n:
            d = self.s.recv(65536)
            if not d:
                raise EOFError
            self.buf += d
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def val(self):
        b = self.take(1)[0]
        if b < 0x80:
            return b
        if b >= 0xE0:
            return b - 256
        if b >> 4 == 8:
            return {self.val(): self.val() for _ in range(b & 15)}
        if b >> 4 == 9:
            return [self.val() for _ in range(b & 15)]
        if b >> 5 == 5:
            return self.take(b & 31).decode()
        if b == 0xD9:
            return self.take(self.take(1)[0]).decode()
        if b == 0xDA:
            return self.take(struct.unpack(">H", self.take(2))[0]).decode()
        sizes = {0xCC: ">B", 0xCD: ">H", 0xCE: ">I", 0xCF: ">Q", 0xD3: ">q"}
        if b in sizes:
            f = sizes[b]
            return struct.unpack(f, self.take(struct.calcsize(f)))[0]
        return {0xC0: None, 0xC2: False, 0xC3: True}[b]

    def shot(self, **params):
        self.id += 1
        self.s.sendall(enc([0, self.id, "shot", params]))
        return self.val()


def same(a, b):
    return open(a, "rb").read() == open(b, "rb").read()


sock = f"{OUT}/serve.sock"
srv = subprocess.Popen([SHOT, "--serve", sock, *CONF], stdout=subprocess.PIPE, text=True,
                       stderr=open(f"{OUT}/serve-stderr.log", "w"))
line = srv.stdout.readline().strip()
if line == f"listening {sock}" and stat.S_IMODE(os.stat(sock).st_mode) == 0o600:
    ok("--serve listens on a socket only its user can open")
else:
    bad(f"--serve printed {line!r}")
try:
    c = Conn(sock)
    r = c.shot(cols=40, rows=8, bytes=open(f"{OUT}/surface.bin", "rb").read(), path=f"{OUT}/served-a.png")
    if r[2] is None and r[3]["path"] == f"{OUT}/served-a.png" and same(f"{OUT}/served-a.png", f"{OUT}/a.png"):
        ok("a served shot is the one-shot PNG of the same bytes")
    else:
        bad(f"the served surface shot differs: {r}")
    r = c.shot(cols=20, rows=3, bytes=open(f"{OUT}/two.bin", "rb").read(), on=b"\x1b[?2026l",
               path=f"{OUT}/served-one.png")
    if r[2] is None and same(f"{OUT}/served-one.png", f"{OUT}/one.png"):
        ok("a served shot with on is its first match's frame")
    else:
        bad(f"the served on shot differs: {r}")
    r = c.shot(cols=20, rows=3, bytes=b"no match", on=b"zzz", path=f"{OUT}/served-x.png")
    r2 = c.shot(cols=20, rows=3, bytes=b"x", path="relative.png")
    if r[2] and r[2]["code"] == "no_match" and r2[2] and r2[2]["code"] == "usage":
        ok("a served shot that can't be taken replies its code")
    else:
        bad(f"error replies: {r} {r2}")
    again = subprocess.run([SHOT, "--serve", sock, *CONF], capture_output=True, timeout=10)
    if again.returncode == 0:
        ok("a second --serve on the socket exits 0")
    else:
        bad(f"a second --serve exited {again.returncode}")
finally:
    srv.terminate()
    srv.wait()

idle = subprocess.Popen([SHOT, "--serve", sock, "--idle", "300ms", *CONF], stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL)
idle.stdout.readline()
try:
    code = idle.wait(timeout=10)
    if code == 0 and not os.path.exists(sock):
        ok("--serve exits after --idle and removes its socket")
    else:
        bad(f"after --idle: exit {code}, socket left: {os.path.exists(sock)}")
except subprocess.TimeoutExpired:
    idle.kill()
    bad("--serve did not exit after --idle")
sys.exit(1 if failed else 0)
