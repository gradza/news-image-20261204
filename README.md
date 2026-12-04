# news-image-20261204

[![news-image-20261204](https://make.fun/badge/news-image-20261204.svg)](https://make.fun/bounty/news-image-20261204)
[![rank](https://make.fun/badge/news-image-20261204/gradza/news-image-20261204/rank.svg)](https://make.fun/bounty/news-image-20261204)
[![reward](https://make.fun/badge/news-image-20261204/gradza/news-image-20261204/reward.svg)](https://make.fun/bounty/news-image-20261204)

Sum up Friday 4 December 2026's world news in one image: 36 stories
(3 illustrated leads, 10 medium cards, 23 more dated stories), a UTC
timeline, a story-locator map and a date footer — drawn as a
high-contrast broadsheet, 1024x1024 PNG.

`render.py` draws the page (two variants share the layout exactly and
differ only in story selection: `W` winner-style, `X` experimental).
`main.py` (Python 3.13, stdlib only) copies the bundled `entry.png`
(variant W) to `/output/entry.png`, deterministically.

Run: `python3 render.py --variant W|X|all --out <dir>`

Layout: V5 of the 3 December edition, unchanged — white page, cream
panels, map on the left of the bottom band, ALSO ON on the right.

License: MIT.
