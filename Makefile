# hottyterm: the Ghostty fork is ../ghostty (scripts/fork.sh); hotty-blitz is
# the commit in hotty-blitz-ref, built in a work dir of its own (scripts/build.sh;
# HOTTY_BLITZ_DIR=<path> builds a live checkout instead, loudly).
.PHONY: check mods fork apply brand build debug smoke shot-test notices canary export pin-blitz

check: mods apply build smoke shot-test   ## the gate

mods:   ## mods/ as gov P-7 has it: every patch described, and base is ghostty-ref
	@python3 scripts/mods.py check
	@test "$$(python3 scripts/mods.py base mods/ghostty)" = "$$(grep -v '^#' ghostty-ref | head -1)" || { echo "mods/ghostty/mod.md: base is not the commit in ghostty-ref" >&2; exit 1; }
	@scripts/test-lib-blitz.sh

fork:
	@scripts/fork.sh

apply: fork   ## the patches apply cleanly to ghostty-ref
	@scripts/canary.sh $$(grep -v '^#' ghostty-ref | head -1)

brand:   ## regenerate the branding commit on top of the fork (brand/)
	@scripts/brand.py

# ZIG_ARGS go to zig build: CI's release builds pass -Dcpu=baseline, so the
# binary runs on any x86-64, not only on CPUs like the runner's.
build: fork
	@scripts/build.sh ReleaseFast $(ZIG_ARGS)

debug: fork
	@scripts/build.sh Debug

notices:   ## the third-party notices of this machine's build, to out/
	@mkdir -p out && scripts/notices.py --platform linux-x86_64 --target x86_64-unknown-linux-gnu -o out/THIRD-PARTY-NOTICES-linux.txt

smoke:   ## a surface renders natively, on a private headless display
	@scripts/smoke.sh

shot-test:   ## hottyterm +shot takes the pictures its help promises, with no display
	@scripts/shot-test.sh

canary: fork   ## do the patches still apply to upstream's latest main?
	@scripts/canary.sh

export:   ## the fork's commits back into mods/ghostty/
	@scripts/export.sh

pin-blitz:   ## hotty-blitz-ref to hotty-blitz's main as pushed
	@scripts/pin-blitz.sh
