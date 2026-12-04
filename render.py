#!/usr/bin/env python3
"""news-image-20261204 -- broadsheet renderer (written from scratch, 4 Dec 2026).

Draws a 1024x1024 one-image summary of Friday 4 December 2026 world news:
3 illustrated leads + 10 medium cards + 23 ALSO ON items = 36 stories,
a UTC timeline, a story-locator map and a date footer. Two variants share
the layout exactly and differ only in story selection:

  W = winner-style breadth (war + markets lead the page)
  X = experimental (diplomacy + markets lead; the war story is demoted
      to a medium card, Sarov and the Houthi strike are promoted)

Page backgrounds are ONLY #ffffff and #fbf8ee. Anything else on the page
is bounded illustration, ink text, or a small accent -- never a third
background colour. Run:

  python3 render.py --variant W|X|all --out <dir>

The text-fit engine is fail-loud: any headline, deck or list row that
does not fit its box raises Overflow and the render aborts, so a bad
render can never silently ship with clipped text.
"""

import argparse
import os
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 1024
WHITE = (255, 255, 255)
CREAM = (251, 248, 238)
INK = (17, 17, 17)
GREY = (90, 90, 90)
RED = (179, 39, 30)
GREEN = (46, 125, 50)
NAVY = (31, 58, 95)
TEAL = (28, 110, 110)
OCHRE = (138, 109, 27)
SKY = (213, 226, 235)
SAND = (232, 221, 192)
TAN = (216, 205, 178)
GOLD = (217, 164, 65)
BROWN = (120, 90, 60)
DARKGREEN = (74, 124, 89)
BORDER = (34, 34, 34)

FONT_DIR = "/usr/share/fonts/truetype/dejavu"


def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


SERIF_B = lambda s: font("DejaVuSerif-Bold.ttf", s)   # noqa: E731
SERIF = lambda s: font("DejaVuSerif.ttf", s)          # noqa: E731
SANS_B = lambda s: font("DejaVuSans-Bold.ttf", s)     # noqa: E731
SANS = lambda s: font("DejaVuSans.ttf", s)            # noqa: E731
SANS_O = lambda s: font("DejaVuSans.ttf", s)  # noqa: E731 (no oblique on disk)


class Overflow(Exception):
    """Raised when text does not fit its box; render must abort."""


def wrap_lines(text, fnt, width, draw):
    """Greedy word wrap; returns a list of lines that fit `width`."""
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=fnt) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit(text, fnt, width, max_lines, label, draw):
    lines = wrap_lines(text, fnt, width, draw)
    if len(lines) > max_lines:
        raise Overflow("%s: %d lines > %d: %r" % (label, len(lines), max_lines, text))
    return lines


def fit_one(text, fnt, width, label, draw):
    if draw.textlength(text, font=fnt) > width:
        raise Overflow("%s: too wide (%d > %d): %r"
                       % (label, int(draw.textlength(text, font=fnt)), width, text))


STATUS_COLOR = {"CONFIRMED": GREEN, "REPORTED": OCHRE,
                "CLAIM": RED, "OFFICIAL": NAVY}


# ---------------------------------------------------------------- scenes
# Flat vector scenes, drawn with relative coordinates inside the given box.
# Each scene is a small vocabulary: sky band, ground band, one or two
# simple shapes, a sun/moon dot. Colours are illustration-only.

def _box(d, box, sky=True, ground=True):
    x0, y0, x1, y1 = box
    if sky:
        d.rectangle([x0, y0, x1, y0 + (y1 - y0) * 0.62], fill=SKY)
    if ground:
        d.rectangle([x0, y0 + (y1 - y0) * 0.62, x1, y1], fill=SAND)
    return x0, y0, x1, y1


def _sun(d, box, x=0.86, y=0.22, r=0.07):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    cx, cy = x0 + w * x, y0 + h * y
    rr = min(w, h) * r
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=GOLD)


def paint(d, box, kind):
    """Draw the flat scene `kind` inside box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    gx = y0 + h * 0.62  # ground line
    if kind == "grid":  # power grid under attack (Kyiv lead)
        _box(d, box)
        _sun(d, box)
        for px in (0.22, 0.62):
            cx = x0 + w * px
            d.line([cx, gx - h * 0.52, cx, gx], fill=INK, width=3)
            d.line([cx - w * 0.07, gx - h * 0.44, cx + w * 0.07, gx - h * 0.44],
                   fill=INK, width=3)
            d.line([cx - w * 0.05, gx - h * 0.30, cx + w * 0.05, gx - h * 0.30],
                   fill=INK, width=2)
        d.line([x0, gx - h * 0.52, x1, gx - h * 0.52], fill=INK, width=1)
        # lightning bolt
        bx, by = x0 + w * 0.44, y0 + h * 0.08
        d.polygon([(bx, by), (bx + w * 0.05, by + h * 0.22),
                   (bx + w * 0.01, by + h * 0.22), (bx + w * 0.06, by + h * 0.44),
                   (bx - w * 0.01, by + h * 0.20), (bx + w * 0.03, by + h * 0.20)],
                  fill=GOLD)
    elif kind == "chartdown":  # falling market (Bitcoin lead)
        d.rectangle(box, fill=CREAM)
        base = y0 + h * 0.78
        d.line([x0 + 6, base, x1 - 6, base], fill=INK, width=2)
        vals = [0.62, 0.55, 0.58, 0.44, 0.38, 0.30, 0.16]
        bw = w / (len(vals) + 1)
        for i, v in enumerate(vals):
            bx0 = x0 + bw * (i + 0.5)
            col = RED if i == len(vals) - 1 else GOLD
            d.rectangle([bx0, base - h * v, bx0 + bw * 0.62, base], fill=col)
        d.line([x0 + w * 0.08, y0 + h * 0.18, x1 - w * 0.08, y0 + h * 0.72],
               fill=RED, width=3)
    elif kind == "jobs":  # payroll bars, one negative (US jobs lead)
        d.rectangle(box, fill=CREAM)
        base = y0 + h * 0.52
        d.line([x0 + 6, base, x1 - 6, base], fill=INK, width=2)
        vals = [0.34, 0.30, 0.36, 0.28, -0.14]
        bw = w / (len(vals) + 1)
        for i, v in enumerate(vals):
            bx0 = x0 + bw * (i + 0.5)
            if v >= 0:
                d.rectangle([bx0, base - h * v, bx0 + bw * 0.6, base],
                            fill=NAVY)
            else:
                d.rectangle([bx0, base, bx0 + bw * 0.6, base - h * v], fill=RED)
    elif kind == "plane":  # homecoming flight (Gonzalez)
        _box(d, box)
        _sun(d, box, x=0.12)
        cx, cy = x0 + w * 0.5, y0 + h * 0.30
        d.ellipse([cx - w * 0.30, cy - h * 0.10, cx + w * 0.30, cy + h * 0.10],
                  fill=NAVY)
        d.polygon([(cx + w * 0.10, cy), (cx + w * 0.30, cy - h * 0.22),
                   (cx + w * 0.34, cy)], fill=NAVY)
        d.polygon([(cx - w * 0.05, cy), (cx - w * 0.16, cy - h * 0.26),
                   (cx - w * 0.10, cy)], fill=NAVY)
        for i in range(7):  # crowd heads on the ground
            hx = x0 + w * (0.12 + i * 0.12)
            d.ellipse([hx, gx - h * 0.16, hx + w * 0.035, gx - h * 0.05],
                      fill=INK)
    elif kind == "embassy":  # Berlin summons envoy (Germany)
        _box(d, box)
        bx0, bx1 = x0 + w * 0.28, x0 + w * 0.72
        d.rectangle([bx0, y0 + h * 0.34, bx1, gx], fill=(226, 214, 182))
        d.polygon([(bx0 - w * 0.03, y0 + h * 0.34), (bx1 + w * 0.03, y0 + h * 0.34),
                   (x0 + w * 0.5, y0 + h * 0.16)], fill=BROWN)
        for i in range(3):
            cx = bx0 + w * 0.10 + i * w * 0.13
            d.rectangle([cx, y0 + h * 0.42, cx + w * 0.03, gx], fill=INK)
        d.line([x0 + w * 0.82, y0 + h * 0.10, x0 + w * 0.82, gx], fill=INK, width=2)
        d.rectangle([x0 + w * 0.82, y0 + h * 0.10, x0 + w * 0.94, y0 + h * 0.22],
                    fill=RED)
    elif kind == "gaza":  # tents (Gaza force)
        _box(d, box)
        _sun(d, box)
        for i, tx in enumerate((0.16, 0.44, 0.70)):
            cx = x0 + w * tx
            col = (226, 214, 182) if i != 1 else WHITE
            d.polygon([(cx - w * 0.13, gx), (cx, gx - h * 0.34),
                       (cx + w * 0.13, gx)], fill=col, outline=INK)
            d.line([cx, gx - h * 0.34, cx, gx - h * 0.50], fill=INK, width=2)
            d.rectangle([cx, gx - h * 0.50, cx + w * 0.05, gx - h * 0.42],
                        fill=TEAL)
    elif kind == "rupee":  # rising chart + coin (RBI hike)
        d.rectangle(box, fill=CREAM)
        base = y0 + h * 0.80
        d.line([x0 + 6, base, x1 - 6, base], fill=INK, width=2)
        vals = [0.14, 0.22, 0.20, 0.34, 0.46, 0.58]
        bw = w / (len(vals) + 1)
        for i, v in enumerate(vals):
            bx0 = x0 + bw * (i + 0.5)
            d.rectangle([bx0, base - h * v, bx0 + bw * 0.6, base], fill=DARKGREEN)
        cx, cy = x0 + w * 0.82, y0 + h * 0.26
        rr = min(w, h) * 0.20
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=GOLD, outline=INK)
        d.text((cx, cy), "Rs", font=SANS_B(max(8, int(rr * 0.9))),
               fill=INK, anchor="mm")
    elif kind == "chip":  # AI chip (Huang)
        d.rectangle(box, fill=(226, 230, 235))
        cx, cy = x0 + w * 0.5, y0 + h * 0.5
        s = min(w, h) * 0.30
        d.rectangle([cx - s, cy - s, cx + s, cy + s], fill=NAVY)
        d.rectangle([cx - s * 0.5, cy - s * 0.5, cx + s * 0.5, cy + s * 0.5],
                    fill=GOLD)
        for i in range(4):
            px = cx - s + i * (2 * s / 3)
            d.line([px, cy - s - h * 0.14, px, cy - s], fill=INK, width=2)
            d.line([px, cy + s, px, cy + s + h * 0.14], fill=INK, width=2)
    elif kind == "eu":  # circle of stars (EU pool)
        d.rectangle(box, fill=NAVY)
        cx, cy = x0 + w * 0.5, y0 + h * 0.52
        rr = min(w, h) * 0.34
        for i in range(12):
            import math
            a = 2 * math.pi * i / 12 - math.pi / 2
            sx, sy = cx + rr * math.cos(a), cy + rr * math.sin(a)
            d.ellipse([sx - 2, sy - 2, sx + 2, sy + 2], fill=GOLD)
        d.ellipse([cx - rr * 0.28, cy - rr * 0.28, cx + rr * 0.28, cy + rr * 0.28],
                  fill=GOLD)
    elif kind == "scope":  # telescope + stars (Gaia)
        d.rectangle(box, fill=(24, 32, 54))
        import math
        for sx, sy, sr in ((0.15, 0.2, 2), (0.3, 0.12, 1), (0.5, 0.18, 2),
                           (0.68, 0.1, 1), (0.85, 0.28, 2), (0.9, 0.12, 1)):
            d.ellipse([x0 + w * sx - sr, y0 + h * sy - sr,
                       x0 + w * sx + sr, y0 + h * sy + sr], fill=WHITE)
        cx, cy = x0 + w * 0.5, y0 + h * 0.45
        d.polygon([(cx - w * 0.30, cy - h * 0.06), (cx + w * 0.28, cy - h * 0.22),
                   (cx + w * 0.34, cy - h * 0.02), (cx - w * 0.24, cy + h * 0.12)],
                  fill=(205, 212, 222))
        d.line([cx - w * 0.05, cy + h * 0.06, cx - w * 0.14, gx], fill=WHITE, width=3)
        d.line([cx + w * 0.05, cy + h * 0.06, cx + w * 0.16, gx], fill=WHITE, width=3)
    elif kind == "market":  # candlesticks (Wall Street)
        d.rectangle(box, fill=CREAM)
        base = y0 + h * 0.80
        d.line([x0 + 6, base, x1 - 6, base], fill=INK, width=2)
        candles = [(0.30, 0.44, True), (0.36, 0.50, False), (0.28, 0.40, False),
                   (0.34, 0.52, True), (0.22, 0.34, False), (0.16, 0.28, True)]
        bw = w / (len(candles) + 1)
        for i, (lo, hi, up) in enumerate(candles):
            cx = x0 + bw * (i + 0.5) + bw * 0.2
            col = DARKGREEN if up else RED
            d.line([cx + bw * 0.2, base - h * hi - 4, cx + bw * 0.2, base - h * lo + 4],
                   fill=col, width=2)
            d.rectangle([cx, base - h * hi, cx + bw * 0.4, base - h * lo], fill=col)
    elif kind == "ballot":  # ballot box (Serbia vote)
        _box(d, box)
        bx0, bx1 = x0 + w * 0.30, x0 + w * 0.70
        d.rectangle([bx0, y0 + h * 0.40, bx1, gx], fill=NAVY)
        d.rectangle([bx0 - w * 0.03, y0 + h * 0.34, bx1 + w * 0.03, y0 + h * 0.40],
                    fill=RED)
        d.rectangle([x0 + w * 0.44, y0 + h * 0.16, x0 + w * 0.56, y0 + h * 0.36],
                    fill=WHITE, outline=INK)
        d.text((x0 + w * 0.5, y0 + h * 0.26), "X", font=SANS_B(int(h * 0.22)),
               fill=INK, anchor="mm")
    elif kind == "truck":  # delivery van (DoorDash)
        _box(d, box)
        _sun(d, box, x=0.12)
        vx0 = x0 + w * 0.14
        d.rectangle([vx0, y0 + h * 0.34, vx0 + w * 0.42, gx - h * 0.08],
                    fill=TEAL)
        d.rectangle([vx0 + w * 0.42, y0 + h * 0.44, vx0 + w * 0.62, gx - h * 0.08],
                    fill=TEAL)
        d.rectangle([vx0 + w * 0.46, y0 + h * 0.48, vx0 + w * 0.58, y0 + h * 0.60],
                    fill=SKY)
        for wx in (0.26, 0.62):
            cx = x0 + w * wx
            d.ellipse([cx - 5, gx - h * 0.14, cx + 5, gx - h * 0.02], fill=INK)
    elif kind == "sarov":  # atom (Sarov nuclear centre)
        d.rectangle(box, fill=CREAM)
        cx, cy = x0 + w * 0.5, y0 + h * 0.5
        r = min(w, h) * 0.30
        d.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=RED)
        for k in range(3):
            import math
            a0 = k * math.pi / 3
            pts = []
            for i in range(25):
                a = 2 * math.pi * i / 24
                pts.append((cx + r * math.cos(a) * math.cos(a0)
                            - r * 0.45 * math.sin(a) * math.sin(a0),
                            cy + r * math.sin(a) * math.cos(a0)
                            + r * 0.45 * math.cos(a) * math.sin(a0)))
            d.line(pts + [pts[0]], fill=NAVY, width=2)
    elif kind == "missile":  # missile trail (Houthi strike)
        _box(d, box)
        _sun(d, box, x=0.12)
        d.line([x0 + w * 0.10, y0 + h * 0.55, x0 + w * 0.62, y0 + h * 0.18],
               fill=GREY, width=3)
        mx, my = x0 + w * 0.66, y0 + h * 0.15
        d.polygon([(mx, my - h * 0.10), (mx + w * 0.05, my + h * 0.06),
                   (mx - w * 0.02, my + h * 0.10), (mx - w * 0.05, my + h * 0.02)],
                  fill=INK)
        ex, ey = x0 + w * 0.86, y0 + h * 0.30
        for dx, dy, rr in ((0, 0, 7), (-8, 5, 5), (7, 6, 5), (0, -8, 4)):
            d.ellipse([ex + dx - rr, ey + dy - rr, ex + dx + rr, ey + dy + rr],
                      fill=GOLD)
    elif kind == "ship":  # tanker on waves (Black Sea grain)
        d.rectangle(box, fill=SKY)
        wy = y0 + h * 0.66
        d.rectangle([x0, wy, x1, y1], fill=(120, 160, 190))
        for i in range(3):
            wx = x0 + w * (0.12 + i * 0.3)
            d.arc([wx, wy + 4, wx + w * 0.2, wy + 16], 0, 180, fill=WHITE, width=2)
        hx0, hx1 = x0 + w * 0.22, x0 + w * 0.80
        d.rectangle([hx0, wy - h * 0.22, hx1, wy], fill=BROWN)
        d.rectangle([hx0 + w * 0.08, wy - h * 0.34, hx0 + w * 0.20, wy - h * 0.22],
                    fill=INK)
        d.line([hx1 - w * 0.06, wy - h * 0.34, hx1 - w * 0.06, wy - h * 0.22],
               fill=INK, width=2)
    elif kind == "wheat":  # wheat stalks (grain)
        _box(d, box)
        _sun(d, box)
        for i, sx in enumerate((0.25, 0.5, 0.75)):
            cx = x0 + w * sx
            d.line([cx, gx, cx, y0 + h * 0.18], fill=DARKGREEN, width=2)
            for j in range(3):
                gy = y0 + h * (0.20 + j * 0.12)
                d.ellipse([cx - 4, gy - 3, cx + 4, gy + 3], fill=GOLD)
    else:
        d.rectangle(box, fill=SKY)
        d.rectangle([x0, y0 + h * 0.62, x1, y1], fill=SAND)


# ------------------------------------------------------------------ stories
# Every story happened or was first reported on Friday 4 December 2026.
# Sources were checked live on 4 Dec ~23:00 WIB; items that turned out to
# be 3 Dec events (India delimitation bill, Trump permitting signing,
# Russia-Albania/Libya summons, Gukesh game 7, Kremlin transcript) were
# dropped and replaced. See BUILD-REPORT-20261204.md for the audit trail.
# lat/lon are the map pins; same-city dots are jittered a few degrees so
# they stay distinguishable (noted in the build report).

TIMELINE = [
    ("OVERNIGHT", "Russia hits Ukraine power grid"),
    ("06:45 UTC", "Crypto market cap falls below $2T"),
    ("MORNING", "Gonzalez lands in Venezuela"),
    ("13:30 UTC", "US payrolls fall 6,000"),
    ("DAYTIME", "Berlin summons Russian envoy"),
    ("21:00 UTC", "Wall St closes: Nasdaq -1.5%"),
]

LEDE = {
    "W": "Kyiv's grid hit overnight \u00b7 Bitcoin nears $50,000 \u00b7 US payrolls fall 6,000",
    "X": "Gonz\u00e1lez comes home \u00b7 US jobs fall 6,000 \u00b7 Bitcoin nears $50,000",
}

META = {
    # Country counts verified by hand from the story lists (method: distinct
    # sovereign states / territories that are the location or a principal
    # actor; WORLD/SPACE/EU items contribute none; Hong Kong counted).
    # W = 20, X = 18 -- see BUILD-REPORT-20261204.md for the full lists.
    "W": "36 STORIES \u00b7 20 COUNTRIES \u00b7 7 REGIONS",
    "X": "36 STORIES \u00b7 18 COUNTRIES \u00b7 7 REGIONS",
}

# Leads: n, region, kicker, head, deck, why, src, status, art, badge, lat, lon
LEADS_W = [
    dict(n=1, region="EUROPE", kicker="UKRAINE \u00b7 WAR",
         head="Russia hits Kyiv power grid as strikes enter a third day",
         deck="Overnight drones hit plants in Kharkiv and Kyiv; Friday is a day "
              "of mourning and the UN counts 33 civilians killed in three days.",
         why="Winter strikes on the grid leave most regions facing power cuts.",
         src="AFP \u00b7 INTELRIFT", status="CONFIRMED", art="grid",
         badge="33 DEAD IN 3 DAYS", lat=50.45, lon=30.52),
    dict(n=2, region="WORLD", kicker="MARKETS \u00b7 CRYPTO",
         head="Bitcoin slides toward $50,000 on encryption fears",
         deck="The coin fell 14% on Thursday to a 28-month low, then slid again "
              "on Friday as the NSA and tech giants warned AI advances threaten "
              "cryptography.",
         why="The fear is about the cryptography itself, not just prices.",
         src="REUTERS \u00b7 MORNINGSTAR", status="CONFIRMED", art="chartdown",
         badge="$50,330", lat=30.0, lon=-40.0),
    dict(n=3, region="AMERICAS", kicker="US \u00b7 ECONOMY",
         head="US payrolls fall 6,000 in a jobs shock",
         deck="Employers shed jobs in November against 90,000 expected; the "
              "jobless rate still dipped to 4.0% as the labour force shrank.",
         why="A muddy picture days before the Fed's rate decision on 9 Dec.",
         src="BLS \u00b7 REUTERS", status="OFFICIAL", art="jobs",
         badge="-6,000", lat=38.9, lon=-77.0),
]

LEADS_X = [
    dict(n=1, region="AMERICAS", kicker="VENEZUELA \u00b7 POLITICS",
         head="Gonz\u00e1lez comes home after two years in exile",
         deck="The opposition leader lands in Venezuela to crowds chanting "
              "'elections now', greeted by Nobel laureate Mar\u00eda Corina Machado.",
         why="His return tests whether the opposition can stand freely.",
         src="BBC", status="CONFIRMED", art="plane",
         badge="2 YRS IN EXILE", lat=10.5, lon=-66.9),
    dict(n=2, region="AMERICAS", kicker="US \u00b7 ECONOMY",
         head="US payrolls fall 6,000 in a jobs shock",
         deck="Employers shed jobs in November against 90,000 expected; the "
              "jobless rate still dipped to 4.0% as the labour force shrank.",
         why="A muddy picture days before the Fed's rate decision on 9 Dec.",
         src="BLS \u00b7 REUTERS", status="OFFICIAL", art="jobs",
         badge="-6,000", lat=38.9, lon=-77.0),
    dict(n=3, region="WORLD", kicker="MARKETS \u00b7 CRYPTO",
         head="Bitcoin slides toward $50,000 on encryption fears",
         deck="The coin fell 14% on Thursday to a 28-month low, then slid again "
              "on Friday as the NSA and tech giants warned AI advances threaten "
              "cryptography.",
         why="The fear is about the cryptography itself, not just prices.",
         src="REUTERS \u00b7 MORNINGSTAR", status="CONFIRMED", art="chartdown",
         badge="$50,330", lat=30.0, lon=-40.0),
]

# Medium cards: n, region, kicker, head, deck, src, status, art, lat, lon
MEDIUM_W = [
    dict(n=4, region="AMERICAS", kicker="VENEZUELA \u00b7 POLITICS",
         head="Gonz\u00e1lez returns home after two years in exile",
         deck="Crowds chant 'elections now' as Machado greets him.",
         src="BBC", status="CONFIRMED", art="plane", lat=10.5, lon=-66.9),
    dict(n=5, region="EUROPE", kicker="GERMANY \u00b7 DIPLOMACY",
         head="Berlin summons envoy, pledges more IRIS-T",
         deck="Drone damage to its Kyiv embassy draws a sharp reply.",
         src="EURONEWS", status="CONFIRMED", art="embassy", lat=52.5, lon=13.4),
    dict(n=6, region="MID EAST", kicker="GAZA \u00b7 PEACE",
         head="500 troops could deploy to Gaza in 60 days",
         deck="Al Jazeera reports an international stabilisation force.",
         src="AL JAZEERA", status="REPORTED", art="gaza", lat=31.5, lon=34.47),
    dict(n=7, region="S ASIA", kicker="INDIA \u00b7 RATES",
         head="India hikes rates 50 points to 6%",
         deck="Biggest hike since Sep 2022; Sensex gains 489 points.",
         src="HINDU BUSINESSLINE", status="OFFICIAL", art="rupee",
         lat=28.6, lon=77.2),
    dict(n=8, region="AMERICAS", kicker="US \u00b7 TECH",
         head="Trump defends Huang after Senate grilling",
         deck="A day after senators pressed the Nvidia chief on China chips.",
         src="REUTERS", status="CONFIRMED", art="chip", lat=37.39, lon=-121.96),
    dict(n=9, region="EUROPE", kicker="EU \u00b7 MIGRATION",
         head="EU agrees 30,000 relocations for 2027",
         deck="The \u20ac600m solidarity pool is below the Commission's proposal.",
         src="EURONEWS", status="CONFIRMED", art="eu", lat=50.85, lon=4.35),
    dict(n=10, region="WORLD", kicker="SPACE \u00b7 SCIENCE",
         head="Gaia maps the Milky Way in record detail",
         deck="Thousands of exoplanet candidates and 23 dormant black holes.",
         src="BBC", status="CONFIRMED", art="scope", lat=0.0, lon=-150.0),
    dict(n=11, region="AMERICAS", kicker="US \u00b7 MARKETS",
         head="Nasdaq sinks 1.5% as AI fears hit tech",
         deck="S&P falls 0.8%; oil slides to $90.60 a barrel.",
         src="AP", status="CONFIRMED", art="market", lat=40.7, lon=-74.0),
    dict(n=12, region="EUROPE", kicker="SERBIA \u00b7 ELECTIONS",
         head="Vu\u010di\u0107 party to boycott Serbia's election",
         deck="Student List nominee Sai\u010di\u0107 becomes the clear favourite.",
         src="EURONEWS", status="CONFIRMED", art="ballot", lat=44.8, lon=20.5),
    dict(n=13, region="AMERICAS", kicker="US \u00b7 CYBER",
         head="DoorDash confirms AI-aided data breach",
         deck="Contact and delivery details of customers were exposed.",
         src="INTELORIG", status="REPORTED", art="truck", lat=37.77, lon=-122.42),
]

MEDIUM_X = [
    dict(n=4, region="EUROPE", kicker="UKRAINE \u00b7 WAR",
         head="Russia hits Kyiv power grid for a third day",
         deck="Overnight drones hit plants; UN counts 33 dead in 3 days.",
         src="AFP \u00b7 INTELRIFT", status="CONFIRMED", art="grid",
         lat=50.45, lon=30.52),
    dict(n=5, region="AMERICAS", kicker="US \u00b7 TECH",
         head="Trump defends Huang after Senate grilling",
         deck="A day after senators pressed the Nvidia chief on China chips.",
         src="REUTERS", status="CONFIRMED", art="chip", lat=37.39, lon=-121.96),
    dict(n=6, region="MID EAST", kicker="GAZA \u00b7 PEACE",
         head="500 troops could deploy to Gaza in 60 days",
         deck="Al Jazeera reports an international stabilisation force.",
         src="AL JAZEERA", status="REPORTED", art="gaza", lat=31.5, lon=34.47),
    dict(n=7, region="EUROPE", kicker="SERBIA \u00b7 ELECTIONS",
         head="Vu\u010di\u0107 party to boycott Serbia's election",
         deck="Student List nominee Sai\u010di\u0107 becomes the clear favourite.",
         src="EURONEWS", status="CONFIRMED", art="ballot", lat=44.8, lon=20.5),
    dict(n=8, region="S ASIA", kicker="INDIA \u00b7 RATES",
         head="India hikes rates 50 points to 6%",
         deck="Biggest hike since Sep 2022; Sensex gains 489 points.",
         src="HINDU BUSINESSLINE", status="OFFICIAL", art="rupee",
         lat=28.6, lon=77.2),
    dict(n=9, region="EUROPE", kicker="GERMANY \u00b7 DIPLOMACY",
         head="Berlin summons envoy, pledges more IRIS-T",
         deck="Drone damage to its Kyiv embassy draws a sharp reply.",
         src="EURONEWS", status="CONFIRMED", art="embassy", lat=52.5, lon=13.4),
    dict(n=10, region="WORLD", kicker="SPACE \u00b7 SCIENCE",
         head="Gaia maps the Milky Way in record detail",
         deck="Thousands of exoplanet candidates and 23 dormant black holes.",
         src="BBC", status="CONFIRMED", art="scope", lat=0.0, lon=-150.0),
    dict(n=11, region="AMERICAS", kicker="US \u00b7 MARKETS",
         head="Nasdaq sinks 1.5% as AI fears hit tech",
         deck="S&P falls 0.8%; oil slides to $90.60 a barrel.",
         src="AP", status="CONFIRMED", art="market", lat=40.7, lon=-74.0),
    dict(n=12, region="EUROPE", kicker="RUSSIA \u00b7 NUCLEAR",
         head="Five killed in Sarov nuclear-centre fire",
         deck="Officials say a fire erupted; radiation levels are normal.",
         src="AP \u00b7 JUST SECURITY", status="CONFIRMED", art="sarov",
         lat=54.93, lon=43.33),
    dict(n=13, region="MID EAST", kicker="YEMEN \u00b7 CONFLICT",
         head="Houthi strike kills Syria's navy chief",
         deck="A Saudi base is hit; three other Syrian officers die.",
         src="AP", status="REPORTED", art="missile", lat=24.65, lon=46.71),
]

# ALSO ON items: (label, text, region, lat, lon) -- one line each, 23 items.
# X has 10 medium cards, so its ALSO ON list starts at n=14 too; the
# numbering below is display order within each variant (14..36).
ALSO_W = [
    ("RUSSIA", "Five die in Sarov nuclear-centre fire", "EUROPE", 54.93, 43.33),
    ("YEMEN", "Houthi strike kills Syria's navy chief", "MID EAST", 24.65, 46.71),
    ("RUSSIA", "Drones hit Temryuk port, Taneco refinery", "EUROPE", 45.27, 37.38),
    ("RUSSIA", "Moscow claims Black Sea cargo-ship strike", "EUROPE", 46.48, 30.73),
    ("UKRAINE", "12 children return from occupied areas", "EUROPE", 49.0, 32.0),
    ("US", "Rubio: Russia 'not serious' about peace", "EUROPE", 51.5, 3.0),
    ("US", "Trump rejects report he will replace Hegseth", "AMERICAS", 38.9, -77.0),
    ("US", "Supreme Court weighs AR-15 assault rifle ban", "AMERICAS", 40.9, -75.0),
    ("US", "DOJ holds memo on Qatar jet for Air Force One", "AMERICAS", 36.9, -79.0),
    ("S KOREA", "Asia shares rise; Kospi gains 2.7%", "EAST ASIA", 37.57, 126.98),
    ("EU", "Summer weather cost the EU \u20ac112bn", "EUROPE", 49.5, 6.0),
    ("ESTONIA", "Tallinn to bar Russian property buyers", "EUROPE", 59.44, 24.75),
    ("UK", "Manchester arena evacuated in CS spray scare", "EUROPE", 53.48, -2.24),
    ("SENEGAL", "TikTok curbs boat-crossing posts", "AFRICA", 14.7, -17.4),
    ("CHINA", "Beijing drafts companion-robot ethics rules", "EAST ASIA", 39.9, 116.4),
    ("EU", "Brussels flags Meta over scam ads", "EUROPE", 51.0, 6.5),
    ("US", "Tiger Woods returns at Hero World Challenge", "AMERICAS", 25.0, -77.4),
    ("HONG KONG", "Abby Choi murder verdicts", "EAST ASIA", 22.32, 114.17),
    ("US", "New York City to ban fast e-bikes", "AMERICAS", 40.7, -74.0),
    ("WORLD", "Billionaires hit a record high, bank says", "WORLD", -20.0, -120.0),
    ("IRAN", "Tehran hosts Eurasian neighbours' summit", "MID EAST", 35.7, 51.4),
    ("IRELAND", "November corporate tax hits \u20ac10.8bn", "EUROPE", 53.35, -6.26),
    ("UKRAINE", "Black Sea attacks trap grain harvests", "EUROPE", 46.0, 32.0),
]

ALSO_X = [
    ("US", "DoorDash confirms AI-aided data breach", "AMERICAS", 37.77, -122.42),
    ("UKRAINE", "Black Sea attacks trap grain harvests", "EUROPE", 46.0, 32.0),
    ("US", "Rubio: Russia 'not serious' about peace", "EUROPE", 51.5, 3.0),
    ("US", "Trump rejects report he will replace Hegseth", "AMERICAS", 38.9, -77.0),
    ("US", "Supreme Court weighs AR-15 assault rifle ban", "AMERICAS", 40.9, -75.0),
    ("US", "DOJ holds memo on Qatar jet for Air Force One", "AMERICAS", 36.9, -79.0),
    ("S KOREA", "Asia shares rise; Kospi gains 2.7%", "EAST ASIA", 37.57, 126.98),
    ("EU", "Summer weather cost the EU \u20ac112bn", "EUROPE", 49.5, 6.0),
    ("ESTONIA", "Tallinn to bar Russian property buyers", "EUROPE", 59.44, 24.75),
    ("UK", "Manchester arena evacuated in CS spray scare", "EUROPE", 53.48, -2.24),
    ("EU", "EU agrees 30,000 relocations for 2027", "EUROPE", 50.85, 4.35),
    ("CHINA", "Beijing drafts companion-robot ethics rules", "EAST ASIA", 39.9, 116.4),
    ("EU", "Brussels flags Meta over scam ads", "EUROPE", 50.0, 2.0),
    ("US", "Tiger Woods returns at Hero World Challenge", "AMERICAS", 25.0, -77.4),
    ("HONG KONG", "Abby Choi murder verdicts", "EAST ASIA", 22.32, 114.17),
    ("US", "New York City to ban fast e-bikes", "AMERICAS", 40.7, -74.0),
    ("WORLD", "Billionaires hit a record high, bank says", "WORLD", -20.0, -120.0),
    ("AFRICA", "Young Africans less keen to emigrate", "AFRICA", 5.0, 20.0),
    ("IRELAND", "November corporate tax hits \u20ac10.8bn", "EUROPE", 53.35, -6.26),
    ("INDIA", "India marks Navy Day", "S ASIA", 18.9, 72.9),
    ("RUSSIA", "Drones hit Temryuk port, Taneco refinery", "EUROPE", 45.27, 37.38),
    ("RUSSIA", "Moscow claims Black Sea cargo-ship strike", "EUROPE", 46.48, 30.73),
    ("UKRAINE", "12 children return from occupied areas", "EUROPE", 49.0, 32.0),
]

VARIANTS = {
    "W": dict(leads=LEADS_W, medium=MEDIUM_W[:10], also=ALSO_W),
    "X": dict(leads=LEADS_X, medium=MEDIUM_X[:10], also=ALSO_X),
}


# ---------------------------------------------------------------------- map
# Stylised world map: rough continent outlines in (lon, lat), drawn as
# cream landmasses on a white panel (option A). Coordinates are my own
# approximations for a flat equirectangular sketch, not traced data.

CONTINENTS = [
    # North America
    [(-168, 66), (-140, 70), (-125, 71), (-110, 68), (-95, 69), (-85, 66),
     (-80, 73), (-65, 60), (-55, 52), (-60, 47), (-70, 44), (-75, 39),
     (-80, 32), (-85, 29), (-90, 21), (-97, 16), (-94, 17), (-86, 13),
     (-83, 9), (-79, 9), (-92, 15), (-105, 20), (-110, 23), (-117, 33),
     (-125, 40), (-124, 48), (-140, 60), (-158, 58), (-168, 66)],
    # Greenland
    [(-58, 64), (-45, 60), (-40, 65), (-32, 68), (-25, 70), (-20, 74),
     (-30, 76), (-45, 76), (-58, 74), (-58, 64)],
    # South America
    [(-79, 9), (-77, 4), (-80, -3), (-81, -6), (-77, -12), (-72, -18),
     (-70, -23), (-70, -30), (-73, -37), (-73, -44), (-70, -50), (-68, -55),
     (-65, -55), (-68, -50), (-62, -42), (-57, -38), (-52, -33), (-48, -28),
     (-41, -23), (-39, -17), (-35, -9), (-35, -6), (-40, -3), (-44, -2),
     (-50, 0), (-55, 5), (-62, 9), (-72, 11), (-79, 9)],
    # Africa
    [(-17, 15), (-17, 21), (-10, 31), (-5, 35), (10, 37), (20, 32),
     (30, 31), (32, 31), (35, 28), (37, 22), (39, 18), (43, 11), (48, 11),
     (51, 10), (46, 5), (41, 0), (40, -5), (39, -12), (36, -18), (33, -26),
     (28, -33), (20, -35), (17, -32), (15, -27), (12, -18), (9, -1), (9, 4),
     (-8, 4), (-13, 8), (-17, 12), (-17, 15)],
    # Eurasia
    [(-10, 36), (-9, 43), (-2, 48), (-4, 49), (0, 51), (3, 53), (8, 57),
     (10, 59), (5, 60), (5, 62), (12, 65), (18, 69), (25, 71), (32, 70),
     (40, 68), (50, 69), (60, 69), (68, 73), (75, 73), (80, 73), (90, 75),
     (100, 77), (110, 74), (120, 73), (130, 72), (140, 72), (150, 70),
     (160, 70), (170, 67), (178, 65), (178, 62), (170, 60), (162, 56),
     (158, 52), (150, 59), (142, 55), (140, 50), (135, 44), (130, 42),
     (127, 40), (122, 38), (120, 32), (122, 28), (118, 25), (112, 22),
     (108, 18), (105, 10), (103, 7), (100, 8), (98, 12), (95, 16), (92, 21),
     (89, 22), (86, 20), (82, 17), (80, 13), (77, 8), (75, 12), (72, 20),
     (68, 23), (66, 25), (62, 25), (58, 26), (56, 27), (52, 28), (50, 30),
     (48, 30), (44, 29), (40, 31), (36, 36), (33, 36), (30, 36), (27, 37),
     (23, 36), (22, 38), (20, 40), (18, 40), (15, 44), (12, 44), (8, 44),
     (3, 43), (-2, 37), (-6, 36), (-10, 36)],
    # United Kingdom
    [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (0, 53), (1, 51),
     (-3, 50)],
    # Japan
    [(130, 31), (132, 33), (135, 34), (137, 35), (139, 37), (141, 39),
     (141, 41), (140, 44), (143, 44), (141, 42), (139, 38), (136, 35),
     (133, 34), (130, 31)],
    # Australia
    [(114, -22), (114, -30), (115, -35), (120, -34), (124, -33), (129, -32),
     (132, -32), (135, -35), (138, -35), (140, -38), (142, -39), (145, -38),
     (147, -39), (150, -37), (153, -32), (153, -27), (150, -23), (146, -19),
     (143, -15), (142, -11), (137, -12), (135, -15), (132, -12), (130, -13),
     (126, -14), (122, -17), (118, -20), (114, -22)],
    # Madagascar
    [(44, -16), (47, -15), (50, -16), (49, -20), (47, -24), (44, -25),
     (43, -21), (44, -16)],
    # New Zealand
    [(167, -45), (170, -43), (173, -41), (175, -38), (177, -38), (174, -41),
     (171, -43), (168, -46), (167, -45)],
    # Borneo
    [(109, 1), (113, 4), (117, 6), (119, 1), (118, -3), (114, -4), (110, -3),
     (109, 1)],
    # Sumatra
    [(95, 5), (100, 0), (104, -3), (106, -6), (103, -5), (99, -1), (95, 5)],
    # New Guinea
    [(131, -1), (136, -2), (141, -3), (146, -6), (147, -9), (142, -8),
     (137, -7), (132, -4), (131, -1)],
]

# ------------------------------------------------------------------- layout
MX = 16                      # side margin
CW = W - 2 * MX              # content width (992)


def draw_lead(d, box, s):
    x0, y0, x1, y1 = box
    w = x1 - x0
    d.rectangle(box, outline=BORDER, width=1, fill=WHITE)
    art = (x0 + 1, y0 + 1, x1 - 1, y0 + 87)
    paint(d, art, s["art"])
    # badge, bottom-right of the art
    bf = SANS_B(12)
    bw = d.textlength(s["badge"], font=bf) + 14
    d.rectangle([x1 - 1 - bw, y0 + 87 - 22, x1 - 1, y0 + 87], fill=RED)
    d.text((x1 - 1 - bw / 2, y0 + 87 - 11), s["badge"], font=bf,
           fill=WHITE, anchor="mm")
    y = y0 + 93
    d.text((x0 + 8, y), s["kicker"], font=SANS_B(10), fill=RED)
    y += 15
    head = fit(s["head"], SERIF_B(19), w - 16, 3, "lead#%d head" % s["n"], d)
    for ln in head:
        d.text((x0 + 8, y), ln, font=SERIF_B(19), fill=INK)
        y += 22
    y += 3
    deck = fit(s["deck"], SANS(11), w - 16, 3, "lead#%d deck" % s["n"], d)
    for ln in deck:
        d.text((x0 + 8, y), ln, font=SANS(11), fill=INK)
        y += 14
    y += 4
    # WHY IT MATTERS: bold label inline with wrapped text (2 lines max)
    lab = "WHY IT MATTERS  "
    lab_w = d.textlength(lab, font=SANS_B(10))
    d.text((x0 + 8, y), lab, font=SANS_B(10), fill=RED)
    why_lines = wrap_lines(s["why"], SANS(10), w - 16, d)
    # re-wrap with the first line shortened by the label width
    first = wrap_lines(s["why"], SANS(10), w - 16 - lab_w - 4, d)
    if len(first) == 1:
        rest = []
    else:
        rest = first[1:]
        first = first[:1]
    d.text((x0 + 8 + lab_w, y), first[0] if first else "", font=SANS(10), fill=INK)
    y += 13
    for ln in rest[:1]:
        d.text((x0 + 8, y), ln, font=SANS(10), fill=INK)
        y += 13
    if len(wrap_lines(s["why"], SANS(10), w - 16, d)) > 2 or len(first) + len(rest) > 2:
        raise Overflow("lead#%d why: >2 lines: %r" % (s["n"], s["why"]))
    # bottom row: source left, status right
    d.text((x0 + 8, y1 - 12), s["src"], font=SANS(9), fill=GREY)
    st = s["status"]
    d.text((x1 - 8, y1 - 12), st, font=SANS_B(9),
           fill=STATUS_COLOR[st], anchor="ra")


def draw_medium(d, box, s):
    x0, y0, x1, y1 = box
    w = x1 - x0
    d.rectangle(box, outline=BORDER, width=1, fill=WHITE)
    paint(d, (x0 + 1, y0 + 1, x1 - 1, y0 + 55), s["art"])
    y = y0 + 58
    d.text((x0 + 6, y), s["kicker"], font=SANS_B(8), fill=RED)
    y += 11
    head = fit(s["head"], SERIF_B(12), w - 12, 2, "med#%d head" % s["n"], d)
    for ln in head:
        d.text((x0 + 6, y), ln, font=SERIF_B(12), fill=INK)
        y += 14
    y += 2
    deck = fit(s["deck"], SANS(9), w - 12, 2, "med#%d deck" % s["n"], d)
    for ln in deck:
        d.text((x0 + 6, y), ln, font=SANS(9), fill=INK)
        y += 11
    d.text((x0 + 6, y1 - 10), s["src"], font=SANS(8), fill=GREY)
    st = s["status"]
    d.text((x1 - 6, y1 - 10), st, font=SANS_B(8),
           fill=STATUS_COLOR[st], anchor="ra")


# VS-FIX 4 Dec 2026 (MAJOR-1, ronde 2): numbered-pin offsets in px, per
# variant and pin number, from a relaxation that enforces >=28.5px between
# any two numbered-pin centres (pin diameter is 16px; the extra margin keeps
# digits clear). Max displacement 16.6px; pins stay near their true city.
# Offsets were computed offline (vs-fix-scratch/pin-offsets.json) and are
# hardcoded here so the render stays fully deterministic.
PIN_OFFSETS = {
    "W": {1: (11.2, -4.6), 2: (0.0, 0.0), 3: (-10.5, 6.4), 4: (0.0, 0.0),
          5: (4.0, -11.5), 6: (3.6, 5.1), 7: (0.0, 0.0), 8: (10.7, 8.9),
          9: (-12.8, 2.7), 10: (0.0, 0.0), 11: (10.5, -6.4),
          12: (-5.9, 8.3), 13: (-10.7, -8.9)},
    "X": {1: (0.0, 0.0), 2: (-10.5, 6.4), 3: (0.0, 0.0), 4: (-0.3, -11.7),
          5: (0.0, 0.0), 6: (-1.6, 2.0), 7: (-13.0, 10.4), 8: (1.8, -0.6),
          9: (-9.1, -8.8), 10: (0.0, 0.0), 11: (10.5, -6.4),
          12: (11.6, 3.7), 13: (10.5, 5.2)},
}
# Teal ALSO ON dots are pushed away from every numbered pin (target 22px,
# vector-sum repulsion, fixed 40 passes, deterministic). In the dense Europe
# cluster a dot wedged between two pins 28.5px apart cannot reach 22px from
# both, so it settles at >=16px -- still outside the 8px pin circle, so the
# digit stays clear. A small deterministic per-dot jitter keeps stacked
# same-city dots from collapsing to a single point.
DOT_MIN_DIST = 22.0


def draw_band(d, variant, leads, medium, also):
    """Bottom band: map (left) + ALSO ON list (right)."""
    y0, y1 = 720, 998
    # ---- map panel
    mx0, mx1 = MX, 448
    d.rectangle([mx0, y0, mx1, y1], outline=BORDER, width=1, fill=WHITE)
    d.text((mx0 + 8, y0 + 6), "WHERE THESE STORIES HAPPENED",
           font=SANS_B(12), fill=INK)
    d.text((mx1 - 8, y0 + 6), "36 DATELINES", font=SANS_B(10), fill=GREY,
           anchor="ra")
    # map area: equirectangular, lon -180..180, lat 85..-60
    px0, py0, px1, py1 = mx0 + 8, y0 + 28, mx1 - 8, y0 + 198

    def proj(lat, lon):
        return (px0 + (lon + 180.0) / 360.0 * (px1 - px0),
                py0 + (85.0 - lat) / 145.0 * (py1 - py0))

    for poly in CONTINENTS:
        pts = [proj(lat, lon) for lon, lat in poly]
        d.polygon(pts, fill=CREAM, outline=TAN)
    # pins: 1-3 red (leads), 4-13 navy (medium), 14-36 teal dots (also on)
    # VS-FIX: numbered pins use PIN_OFFSETS (see above); teal dots are
    # repelled from every numbered pin centre before drawing, so no dot can
    # cover a pin digit (the ronde-1 failure: dots sat exactly on pins 1, 3,
    # 9 and the US East Coast pin).
    offs = PIN_OFFSETS[variant]
    pin_xy = {}
    for s in leads:
        cx, cy = proj(s["lat"], s["lon"])
        dx, dy = offs[s["n"]]
        pin_xy[s["n"]] = (cx + dx, cy + dy)
        d.ellipse([cx + dx - 8, cy + dy - 8, cx + dx + 8, cy + dy + 8],
                  fill=RED, outline=WHITE)
        d.text((cx + dx, cy + dy), str(s["n"]), font=SANS_B(8), fill=WHITE,
               anchor="mm")
    for s in medium:
        cx, cy = proj(s["lat"], s["lon"])
        dx, dy = offs[s["n"]]
        pin_xy[s["n"]] = (cx + dx, cy + dy)
        d.ellipse([cx + dx - 8, cy + dy - 8, cx + dx + 8, cy + dy + 8],
                  fill=NAVY, outline=WHITE)
        d.text((cx + dx, cy + dy), str(s["n"]), font=SANS_B(8), fill=WHITE,
               anchor="mm")
    dot_xy = []
    for i, (lab, _txt, _reg, lat, lon) in enumerate(also):
        cx, cy = proj(lat, lon)
        dot_xy.append([14 + i, cx, cy])
    for _pass in range(40):
        moved = 0.0
        for dot in dot_xy:
            fx = fy = 0.0
            for _n, (px, py) in pin_xy.items():
                dx, dy = dot[1] - px, dot[2] - py
                dist = (dx * dx + dy * dy) ** 0.5 or 0.01
                if dist < DOT_MIN_DIST:
                    f = (DOT_MIN_DIST - dist) / dist
                    fx += dx * f
                    fy += dy * f
            if fx or fy:
                dot[1] += fx
                dot[2] += fy
                moved = max(moved, (fx * fx + fy * fy) ** 0.5)
                dot[1] = min(max(dot[1], px0 + 4), px1 - 4)
                dot[2] = min(max(dot[2], py0 + 4), py1 - 4)
        if moved < 0.01:
            break
    for n, cx, cy in dot_xy:
        # deterministic per-dot spread so same-city dots do not collapse
        # to one point; +-2px cannot push a dot back onto a pin digit.
        jx = (n * 37 % 5) - 2
        jy = (n * 53 % 5) - 2
        d.ellipse([cx + jx - 3.5, cy + jy - 3.5, cx + jx + 3.5, cy + jy + 3.5],
                  fill=TEAL, outline=WHITE)
    # legend + region chips
    ly = y0 + 204
    d.ellipse([mx0 + 8, ly + 2, mx0 + 16, ly + 10], fill=RED)
    d.text((mx0 + 20, ly), "LEAD", font=SANS_B(9), fill=INK)
    d.ellipse([mx0 + 62, ly + 2, mx0 + 70, ly + 10], fill=NAVY)
    d.text((mx0 + 74, ly), "TOP STORY", font=SANS_B(9), fill=INK)
    d.ellipse([mx0 + 148, ly + 2, mx0 + 156, ly + 10], fill=TEAL)
    d.text((mx0 + 160, ly), "ALSO ON", font=SANS_B(9), fill=INK)
    chips = region_counts(leads, medium, also)
    cw = (mx1 - mx0 - 16 - 4 * 6) / 5.0
    for i, (name, cnt) in enumerate(chips):
        cx = mx0 + 8 + (i % 5) * (cw + 6)
        cy = y0 + 224 + (i // 5) * 22
        d.rectangle([cx, cy, cx + cw, cy + 17], fill=CREAM, outline=TAN)
        d.text((cx + cw / 2, cy + 8.5), "%s %d" % (name, cnt),
               font=SANS_B(9), fill=INK, anchor="mm")
    # ---- ALSO ON list
    ax0, ax1 = 460, 1008
    d.text((ax0, y0 + 6), "ALSO ON FRIDAY 4 DECEMBER 2026",
           font=SANS_B(12), fill=INK)
    d.text((ax1, y0 + 6), "23 MORE STORIES", font=SANS_B(10), fill=GREY,
           anchor="ra")
    col_w = (ax1 - ax0 - 8) / 2.0
    pitch = 22  # list pitch in px at 1024 (must stay >= 22)
    for i, (lab, txt, _reg, _lat, _lon) in enumerate(also):
        col = i // 12
        row = i % 12
        x = ax0 + col * (col_w + 8)
        y = y0 + 28 + row * pitch
        d.rectangle([x, y + 3, x + 7, y + 10], fill=RED)
        lx = x + 11
        label = lab + " "
        lw = d.textlength(label, font=SANS_B(10))
        fit_one(label + txt, SANS(10), col_w - 11,
                "also#%d row" % (i + 14), d)
        d.text((lx, y), label, font=SANS_B(10), fill=INK)
        d.text((lx + lw, y), txt, font=SANS(10), fill=INK)
    return pitch


def region_counts(leads, medium, also):
    """Region chips, in display order, each = number of stories."""
    order = ["EUROPE", "AMERICAS", "EAST ASIA", "AFRICA", "MID EAST",
             "S ASIA", "PACIFIC", "SE ASIA", "WORLD"]
    counts = {r: 0 for r in order}
    for s in list(leads) + list(medium):
        counts[s["region"]] += 1
    for (_l, _t, r, _la, _lo) in also:
        counts[r] += 1
    return [(r, counts[r]) for r in order if counts[r] > 0]


def render(variant):
    v = VARIANTS[variant]
    leads, medium, also = v["leads"], v["medium"], v["also"]
    assert len(leads) == 3 and len(medium) == 10 and len(also) == 23
    assert len(leads) + len(medium) + len(also) == 36
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    # top strip
    d.text((MX, 3), "THE WORLD IN ONE DAY \u00b7 NEWS IMAGE",
           font=SANS_B(11), fill=RED)
    # masthead (left) + metric meta (right)
    d.text((MX, 16), "Friday 4 December 2026", font=SERIF_B(50), fill=INK)
    meta_lines = [META[variant],
                  "One day, one page, every story dated 4 Dec",
                  "Drawn scenes, not photographs"]
    my = 24
    d.text((1008, my), meta_lines[0], font=SANS_B(12), fill=INK, anchor="ra")
    d.text((1008, my + 17), meta_lines[1], font=SANS(10), fill=GREY, anchor="ra")
    d.text((1008, my + 32), meta_lines[2], font=SANS_O(10), fill=GREY,
           anchor="ra")
    # red lede band
    d.rectangle([MX, 82, 1008, 112], fill=RED)
    d.text((512, 97), LEDE[variant], font=SANS_B(15), fill=WHITE, anchor="mm")
    # UTC timeline strip (cream, red top rule)
    d.rectangle([MX, 118, 1008, 150], fill=CREAM)
    d.rectangle([MX, 118, 1008, 120], fill=RED)
    cell_w = CW / 6.0
    for i, (lab, txt) in enumerate(TIMELINE):
        cx = MX + i * cell_w
        if i:
            d.line([cx, 122, cx, 146], fill=TAN, width=1)
        d.text((cx + 6, 123), lab, font=SANS_B(9), fill=RED)
        lines = fit(txt, SANS(10), cell_w - 12, 2, "timeline#%d" % i, d)
        ty = 135
        for ln in lines:
            d.text((cx + 6, ty), ln, font=SANS(10), fill=INK)
            ty += 12
    # 3 leads
    lead_w = (CW - 16) / 3.0
    for i, s in enumerate(leads):
        x = MX + i * (lead_w + 8)
        draw_lead(d, (x, 158, x + lead_w, 428), s)
    # 10 medium cards, 2 rows x 5 cols
    med_w = (CW - 4 * 8) / 5.0
    for i, s in enumerate(medium):
        x = MX + (i % 5) * (med_w + 8)
        y = 436 + (i // 5) * 142
        draw_medium(d, (x, y, x + med_w, y + 134), s)
    # bottom band
    pitch = draw_band(d, variant, leads, medium, also)
    # footer
    d.text((MX, 1003), "All stories happened or were first reported on Fri 4 Dec 2026.",
           font=SANS(10), fill=INK)
    d.text((1008, 1003),
           "CONFIRMED 2+ outlets \u00b7 REPORTED 1 outlet \u00b7 CLAIM one side "
           "\u00b7 OFFICIAL primary",
           font=SANS(9), fill=GREY, anchor="ra")
    return img, pitch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="all", choices=["W", "X", "all"])
    ap.add_argument("--out", default=".")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    variants = ["W", "X"] if args.variant == "all" else [args.variant]
    for v in variants:
        img, pitch = render(v)
        path = os.path.join(args.out, "entry-%s.png" % v)
        img.save(path, optimize=True)
        print("variant %s: %s pitch=%dpx" % (v, path, pitch))
    return 0


if __name__ == "__main__":
    sys.exit(main())
