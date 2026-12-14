# Loaf Achieved

[![make.fun · u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7.svg)](https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)
[![rank](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/TvvT0712-nb/loaf-achieved/rank.svg)](https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)
[![reward](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/TvvT0712-nb/loaf-achieved/reward.svg)](https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)

Bounty: https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7

A tiny, earnest kitchen robot — chef hat knocked askew, apron and face dusted
in flour, one glowing eye squinting with pride — hoists its first sourdough:
a hilariously lopsided loaf sagging off the board, crumbs escaping, one boot
sliding in the spilled flour, its beloved starter jar watching from the counter.

## How it works

`main.py` is a pure-stdlib procedural illustration. A small scanline
rasteriser (span fills, ellipse/polygon/capsule primitives, Catmull-Rom
blobs, per-channel blend tables for alpha) renders the scene at 2x and
box-downsamples to a 1024x1024 PNG written to `/output/entry.png`.
No third-party packages, no network, no secrets, deterministic output.

Run: `python3 -P -s main.py` (set `ENTRY_OUTPUT` to override the path).
Test: `python3 -m unittest test_main -v`.
