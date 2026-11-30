"""THE WORLD TODAY - Sunday 29 November 2026 in one image.

A deterministic, standard-library-only Python program. It draws a
newspaper front page (1024x1024) summing up the world's news of
Sunday 29 November 2026 and writes it to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png, or ./out/entry.png).

39 dated stories: the Spain election lead, twelve illustrated
cards, twenty-six one-line briefs, a UTC timeline, a day-in-numbers
strip and an explicit "left out as older news" box. Every story on
the page happened or was first reported on 29 November 2026.
Stories first reported earlier sit only in the left-out box, never
in the main grid. Each story carries a source tag: CONFIRMED
(officials or several outlets) or REPORTED (named outlets, not
independently confirmed). Drone counts are each side's claims.

Sunday 29 Nov: US stock markets were CLOSED (weekend), so there is
no 29 Nov market close on the page - the only market figure is the
Friday 27 Nov Brent settlement, dated as such, in the OPEC+ card.

Pure stdlib: zlib + struct for the PNG, a hand-built 5x7 bitmap
font, and small vector scenes drawn from code. No network, no
files read, no randomness at all: two runs write byte-identical
PNGs.
"""

import math
import os
import struct
import zlib

W, H = 1024, 1024

PAPER = (247, 242, 228)
INK = (18, 18, 18)
RED = (178, 32, 38)
NAVY = (30, 76, 120)
DEEP = (15, 40, 66)
GOLD = (186, 136, 12)
GREY = (110, 108, 100)
PALE = (214, 208, 192)
GREEN = (44, 112, 64)
ORANGE = (216, 108, 26)
SKY = (140, 182, 218)
SEA = (54, 112, 152)
SAND = (226, 200, 142)
WHITE = (255, 255, 255)
CREAM = (250, 246, 236)
DARKRED = (120, 20, 24)
TEAL = (18, 110, 104)
PURPLE = (96, 60, 140)


# ---------------------------------------------------------------- PNG writer

def _chunk(kind, payload):
    blob = struct.pack(">I", len(payload)) + kind + payload
    blob += struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    return blob


def save_png(path, rows):
    """rows: list of H bytearrays, each W*3 RGB bytes."""
    raw = bytearray()
    for row in rows:
        raw.append(0)
        raw.extend(row)
    packed = zlib.compress(bytes(raw), 6)
    header = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n"
    data += _chunk(b"IHDR", header)
    data += _chunk(b"IDAT", packed)
    data += _chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(data)


# ---------------------------------------------------------------- canvas

class Page:
    """A 1024x1024 RGB canvas stored as one bytearray per row."""

    def __init__(self):
        row = bytes(PAPER) * W
        self.rows = [bytearray(row) for _ in range(H)]

    def set(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            i = x * 3
            r = self.rows[y]
            r[i] = c[0]
            r[i + 1] = c[1]
            r[i + 2] = c[2]

    def fill(self, x, y, w, h, c):
        """Fill a rectangle, clipped to the page."""
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(W, x + w)
        y1 = min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        seg = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            self.rows[yy][x0 * 3:x1 * 3] = seg

    def hline(self, x, y, w, c, t=1):
        self.fill(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.fill(x, y, t, h, c)

    def frame(self, x, y, w, h, c, t=1):
        self.hline(x, y, w, c, t)
        self.hline(x, y + h - t, w, c, t)
        self.vline(x, y, h, c, t)
        self.vline(x + w - t, y, h, c, t)

    def line(self, x0, y0, x1, y1, c):
        """Bresenham line."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            self.set(x, y, c)
            if x == x1 and y == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def disc(self, cx, cy, r, c):
        """Filled circle via per-row spans."""
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            self.fill(cx - dx, cy + dy, 2 * dx + 1, 1, c)

    def ring(self, cx, cy, r, c, t=2):
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            dx2 = int(math.sqrt(max(0, (r - t) * (r - t) - dy * dy))) if abs(dy) < r - t else 0
            self.fill(cx - dx, cy + dy, dx - dx2, 1, c)
            self.fill(cx + dx2 + 1, cy + dy, dx - dx2, 1, c)

    def vgrad(self, x, y, w, h, top, bottom):
        """Vertical gradient, row by row."""
        if h <= 0:
            return
        for i in range(h):
            f = i / max(1, h - 1)
            c = tuple(int(top[k] + (bottom[k] - top[k]) * f) for k in range(3))
            self.fill(x, y + i, w, 1, c)

    def poly(self, pts, c):
        """Fill a simple polygon by scanline spans."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(H, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                self.fill(int(xs[j]), y, int(xs[j + 1]) - int(xs[j]) + 1, 1, c)

    def speckle(self, x, y, w, h, c, step, off):
        """Deterministic star/speckle dots on a grid hash."""
        for yy in range(y, y + h, step):
            for xx in range(x, x + w, step):
                v = (xx * 374761393 + yy * 668265263 + off * 974634211) & 0xFFFFFFFF
                v ^= v >> 13
                if v % 7 < 2:
                    self.set(xx, yy, c)


# ---------------------------------------------------------------- 5x7 font
# Each glyph is 7 rows of 5 pixels ('#' on, '.' off). Only capitals,
# digits and the punctuation the page needs are defined; all page
# text is written in capitals.

GLYPHS = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    ";": (".....", ".##..", ".##..", ".....", ".##..", ".##..", ".#..."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "(": ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ")": (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    "/": ("....#", "....#", "...#.", "...#.", "..#..", ".#...", "#...."),
    "%": ("#...#", "#..#.", "...#.", "..#..", ".#...", "#..#.", "#...#"),
    "$": ("..#..", ".####", "#.#.#", ".###.", "..#.#", "####.", "..#.."),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "&": (".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    "*": (".....", ".#.#.", "..#..", "#####", "..#..", ".#.#.", "....."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    '"': (".#.#.", ".#.#.", ".#.#.", ".....", ".....", ".....", "....."),
    ">": ("...#.", "..#..", ".#...", "#....", ".#...", "..#..", "...#."),
    "<": (".#...", "..#..", "...#.", "....#", "...#.", "..#..", ".#..."),
    "~": (".....", ".....", ".##.#", "#.#.#", ".....", ".....", "....."),
    "•": (".....", ".....", ".###.", ".###.", ".###.", ".....", "....."),
}


def text_w(s, scale=1):
    """Pixel width of s at the given scale (6 px per char cell)."""
    return len(s) * 6 * scale - scale


def draw_text(p, x, y, s, c=INK, scale=1):
    """Draw s with its top-left at (x, y). Unknown chars become space."""
    cx = x
    for ch in s:
        g = GLYPHS.get(ch, GLYPHS[" "])
        for row in range(7):
            bits = g[row]
            for col in range(5):
                if bits[col] == "#":
                    p.fill(cx + col * scale, y + row * scale, scale, scale, c)
        cx += 6 * scale
    return cx


def text_centred(p, cx, y, s, c=INK, scale=1):
    draw_text(p, cx - text_w(s, scale) // 2, y, s, c, scale)


def wrap(s, width_chars):
    """Greedy word wrap to lines of at most width_chars characters."""
    lines = []
    for raw in s.split("\n"):
        words = raw.split()
        if not words:
            lines.append("")
            continue
        cur = words[0]
        for w in words[1:]:
            if len(cur) + 1 + len(w) <= width_chars:
                cur += " " + w
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def draw_para(p, x, y, lines, c=INK, scale=1, lh=None):
    """Draw pre-wrapped lines; returns the y below the last line."""
    if lh is None:
        lh = 7 * scale + 3
    yy = y
    for ln in lines:
        draw_text(p, x, yy, ln, c, scale)
        yy += lh
    return yy


# ---------------------------------------------------------------- sections

def masthead(p):
    """Title block, y 12..92."""
    p.fill(16, 12, 992, 2, RED)
    draw_text(p, 16, 20, "SUNDAY EDITION", GREY, 1)
    draw_text(p, 1024 - 16 - text_w("39 DATED STORIES • ALL EVENTS 29 NOV 2026", 1),
              20, "39 DATED STORIES • ALL EVENTS 29 NOV 2026", GREY, 1)
    text_centred(p, 512, 32, "THE WORLD TODAY", INK, 6)
    text_centred(p, 512, 76, "SUNDAY 29 NOVEMBER 2026", RED, 2)
    p.fill(16, 92, 992, 3, INK)
    p.fill(16, 97, 992, 1, INK)


def section_bar(p, y, label, right=""):
    """Dark bar with a section label; returns y below the bar."""
    p.fill(16, y, 992, 18, DEEP)
    draw_text(p, 24, y + 5, label, WHITE, 1)
    if right:
        draw_text(p, 1024 - 24 - text_w(right, 1), y + 5, right, SAND, 1)
    return y + 18


def lead(p, y):
    """Lead story block, y..y+150. Returns y below."""
    x, w = 16, 992
    # left text column
    tx, tw = x + 8, 560
    draw_text(p, tx, y + 4, "SPAIN DECIDES  •  LEAD STORY", RED, 1)
    draw_text(p, tx, y + 18, "SPAIN SWINGS RIGHT", INK, 3)
    draw_text(p, tx, y + 42, "SANCHEZ CONCEDES", INK, 3)
    draw_text(p, tx, y + 66, "AFTER 8 YEARS", INK, 3)
    deck = ("THE PEOPLE'S PARTY WINS THE SNAP ELECTION WITH ~134 SEATS; "
            "VOX SURGES TO ~52 AND ENTERS NATIONAL GOVERNMENT FOR THE "
            "FIRST TIME SINCE FRANCO. THE PP-VOX BLOC HOLDS 186 OF 350 "
            "SEATS - ABOVE THE 176 MAJORITY. TURNOUT ~80%, THE HIGHEST "
            "IN ~40 YEARS.")
    draw_para(p, tx, y + 94, wrap(deck, 92), INK, 1, 10)
    # right: seat bar chart
    ax, aw = 600, 400
    p.fill(ax, y + 4, aw, 118, CREAM)
    p.frame(ax, y + 4, aw, 118, PALE, 1)
    draw_text(p, ax + 10, y + 10, "CONGRESS OF DEPUTIES - 350 SEATS", DEEP, 1)
    bars = [("PP", 134, NAVY), ("PSOE", 115, RED), ("VOX", 52, GREEN),
            ("REST", 49, GREY)]
    by = y + 28
    for name, seats, col in bars:
        draw_text(p, ax + 10, by, name, INK, 1)
        bw = int(seats * 1.6)
        p.fill(ax + 52, by, bw, 9, col)
        draw_text(p, ax + 56 + bw, by, str(seats), INK, 1)
        by += 15
    # majority marker at 176 seats
    mx = ax + 52 + int(176 * 1.6)
    p.vline(mx, y + 26, 62, DARKRED, 2)
    draw_text(p, mx - 26, y + 90, "MAJORITY 176", DARKRED, 1)
    draw_text(p, ax + 10, y + 104, "PP + VOX BLOC: 186 SEATS", RED, 1)
    p.fill(x, y + 128, w, 2, RED)
    draw_text(p, x + 8, y + 134, "CONFIRMED - REUTERS / WSJ / CNN / THE TIMES  •  SANCHEZ CONCEDED ~23:20 CET",
              GREY, 1)
    return y + 150


def card(p, x, y, w, h, kicker, head, deck, tag, art):
    """One illustrated card (h=100). Art strip, kicker, head, 2-line deck."""
    p.fill(x, y, w, h, CREAM)
    p.frame(x, y, w, h, PALE, 1)
    art(p, x + 1, y + 1, w - 2, 28)
    draw_text(p, x + 8, y + 32, kicker, RED, 1)
    draw_para(p, x + 8, y + 42, wrap(head, 26)[:2], INK, 2, 15)
    draw_para(p, x + 8, y + 74, wrap(deck, 50)[:2], INK, 1, 9)
    draw_text(p, x + 8, y + h - 9, tag, GREY, 1)


def briefs(p, y, items):
    """Two columns of one-line briefs. Returns y below (y+142)."""
    draw_text(p, 16, y, "MORE TODAY - 26 BRIEFS", RED, 1)
    draw_text(p, 1024 - 16 - text_w("ALL FIRST REPORTED 29 NOV 2026", 1), y,
              "ALL FIRST REPORTED 29 NOV 2026", GREY, 1)
    p.fill(16, y + 10, 992, 2, RED)
    for i, item in enumerate(items):
        cx = 16 if i < 13 else 516
        cy = y + 16 + (i % 13) * 10
        draw_text(p, cx, cy, "•", RED, 1)
        draw_text(p, cx + 10, cy, item, INK, 1)
    return y + 16 + 13 * 10 + 2


def timeline(p, y, items):
    """UTC timeline, two rows of five. Returns y below (y+36)."""
    draw_text(p, 16, y, "THE DAY, HOUR BY HOUR (UTC)", RED, 1)
    p.fill(16, y + 10, 992, 2, GOLD)
    for i, item in enumerate(items):
        col = i % 5
        row = i // 5
        cx = 16 + col * 199
        cy = y + 15 + row * 11
        draw_text(p, cx, cy, item, INK, 1)
    return y + 15 + 2 * 11 + 2


def numbers(p, y, items):
    """Day-in-numbers strip: six big figures. Returns y below (y+38)."""
    draw_text(p, 16, y, "THE DAY IN NUMBERS", RED, 1)
    p.fill(16, y + 10, 992, 2, RED)
    col_w = 992 // 6
    for i, (big, small) in enumerate(items):
        cx = 16 + i * col_w
        if i:
            p.vline(cx - 4, y + 14, 20, PALE, 1)
        draw_text(p, cx + 4, y + 14, big, RED, 2)
        draw_text(p, cx + 4, y + 30, small, INK, 1)
    return y + 38


def leftout(p, y, lines):
    """Explicit box for stories first reported before 29 Nov."""
    p.fill(16, y, 992, 32, (232, 222, 200))
    p.frame(16, y, 992, 32, GREY, 1)
    draw_text(p, 24, y + 3, "DATE CHECK - LEFT OUT AS OLDER NEWS:", DARKRED, 1)
    draw_para(p, 24, y + 13, lines, GREY, 1, 9)
    return y + 32


def footer(p, y):
    """Sources + legend. y=985: sources 2 lines, legend line, rule 1014."""
    draw_para(p, 16, y, wrap(
        "SOURCES: REUTERS • AP • CNN • BBC • AL JAZEERA • AFP • XINHUA • "
        "USGS • FIA • NPR • UN NEWS • QNA • H.UA • KYIV INDEPENDENT • FIELD "
        "LEVEL MEDIA • THE TIMES • WSJ • NBC SPORTS • MENAFN • UNHCR • CBS "
        "• BRIEFPixel • NEWSBASE", 164), GREY, 1, 8)
    draw_text(p, 16, y + 18,
              "LEGEND: CONFIRMED = OFFICIALS OR SEVERAL OUTLETS  •  REPORTED = NAMED OUTLETS  •  ALL 39 STORIES DATED 29 NOV 2026",
              INK, 1)
    p.fill(16, 1014, 992, 2, INK)


# ---------------------------------------------------------------- card art
# Each art draws inside a (w x 28) strip at (x, y). Simple flat scenes.

def art_drones(p, x, y, w, h):
    p.vgrad(x, y, w, h, (16, 24, 48), (52, 70, 110))
    p.speckle(x, y, w, 14, WHITE, 9, 3)
    # city silhouette
    for i, bh in enumerate((10, 16, 8, 20, 12, 18, 9)):
        bx = x + 8 + i * 20
        p.fill(bx, y + h - bh, 14, bh, (10, 14, 30))
    # drones: small crosses with lights
    for dx, dy in ((60, 6), (120, 10), (180, 5), (240, 9), (290, 6)):
        p.fill(x + dx, y + dy, 7, 1, WHITE)
        p.fill(x + dx + 3, y + dy - 2, 1, 5, WHITE)
        p.disc(x + dx + 3, y + dy, 1, RED)
    # interception burst
    p.disc(x + 150, y + 14, 5, GOLD)
    p.disc(x + 150, y + 14, 2, WHITE)


def art_ceasefire(p, x, y, w, h):
    p.vgrad(x, y, w, h, SKY, (214, 232, 240))
    # front line: dashed red line across the middle
    for xx in range(x + 6, x + w - 6, 14):
        p.fill(xx, y + 15, 8, 2, RED)
    # two flags planted either side of the line
    for fx, col in ((70, NAVY), (240, GOLD)):
        p.vline(x + fx, y + 4, 14, INK, 1)
        p.fill(x + fx + 1, y + 4, 16, 8, col)
    # white dove-ish shape: circle + wing triangle
    p.disc(x + 160, y + 10, 5, WHITE)
    p.poly([(x + 155, y + 10), (x + 140, y + 4), (x + 142, y + 14)], WHITE)
    p.poly([(x + 165, y + 10), (x + 180, y + 5), (x + 178, y + 14)], WHITE)


def art_oil(p, x, y, w, h):
    p.vgrad(x, y, w, h, (240, 214, 160), SAND)
    # pumpjack silhouette
    p.fill(x + 40, y + 6, 4, 20, INK)
    p.line(x + 40, y + 6, x + 90, y + 12, INK)
    p.line(x + 90, y + 12, x + 90, y + 22, INK)
    p.line(x + 40, y + 6, x + 20, y + 24, INK)
    p.line(x + 20, y + 24, x + 62, y + 24, INK)
    # barrels
    for bx in (130, 160, 190):
        p.fill(x + bx, y + 12, 18, 14, DARKRED)
        p.fill(x + bx, y + 16, 18, 1, WHITE)
        p.fill(x + bx, y + 21, 18, 1, WHITE)
    # price tag
    p.fill(x + 250, y + 4, 56, 18, WHITE)
    p.frame(x + 250, y + 4, 56, 18, INK, 1)
    draw_text(p, x + 254, y + 9, "$95.44", INK, 1)


def art_gaza(p, x, y, w, h):
    p.vgrad(x, y, w, h, (232, 200, 170), (240, 226, 200))
    # damaged skyline
    for i, (bw, bh) in enumerate(((22, 18), (16, 24), (26, 12), (18, 20), (24, 15))):
        bx = x + 8 + i * 34
        p.fill(bx, y + h - bh, bw, bh, (96, 84, 70))
        p.fill(bx + 4, y + h - bh, 4, 4, INK)
    # aid tent + cross
    p.poly([(x + 230, y + 26), (x + 246, y + 8), (x + 262, y + 26)], WHITE)
    p.fill(x + 252, y + 12, 3, 9, RED)
    p.fill(x + 249, y + 15, 9, 3, RED)
    p.disc(x + 292, y + 8, 6, GOLD)


def art_meeting(p, x, y, w, h):
    p.vgrad(x, y, w, h, (226, 232, 240), (200, 212, 226))
    # two podiums
    p.fill(x + 60, y + 14, 34, 12, NAVY)
    p.fill(x + 220, y + 14, 34, 12, DARKRED)
    # two figures
    for fx, col in ((77, NAVY), (237, DARKRED)):
        p.disc(x + fx, y + 8, 5, col)
        p.fill(x + fx - 6, y + 13, 12, 3, col)
    # handshake arcs meeting in the middle
    p.line(x + 96, y + 16, x + 150, y + 10, INK)
    p.line(x + 218, y + 16, x + 164, y + 10, INK)
    p.disc(x + 157, y + 10, 3, GOLD)


def art_taiwan(p, x, y, w, h):
    p.fill(x, y, w, h, SEA)
    # island
    p.poly([(x + 120, y + 24), (x + 150, y + 4), (x + 185, y + 6),
            (x + 200, y + 18), (x + 170, y + 26), (x + 140, y + 26)], GREEN)
    # surrounding ships and planes
    for sx, sy in ((40, 18), (90, 8), (250, 20), (285, 8)):
        p.fill(x + sx, y + sy, 12, 3, WHITE)
        p.fill(x + sx + 4, y + sy - 3, 3, 3, WHITE)
    for px, py in ((70, 5), (230, 5), (270, 16)):
        p.fill(x + px, y + py, 8, 1, WHITE)
        p.fill(x + px + 3, y + py - 2, 1, 5, WHITE)


def art_myanmar(p, x, y, w, h):
    p.vgrad(x, y, w, h, (240, 220, 200), (220, 190, 150))
    # mountains
    p.poly([(x, y + 28), (x + 80, y + 4), (x + 160, y + 28)], (150, 120, 90))
    p.poly([(x + 120, y + 28), (x + 220, y + 2), (x + 318, y + 28)], (120, 96, 70))
    # memorial candles
    for cx in (60, 160, 260):
        p.fill(x + cx, y + 20, 3, 8, WHITE)
        p.disc(x + cx + 1, y + 18, 2, GOLD)
    p.disc(x + 160, y + 8, 4, RED)


def art_protest(p, x, y, w, h):
    p.vgrad(x, y, w, h, (238, 226, 210), (220, 205, 185))
    # placards
    for px, col in ((40, RED), (140, NAVY), (240, GREEN)):
        p.vline(x + px + 8, y + 4, 12, INK, 1)
        p.fill(x + px, y + 2, 20, 9, col)
    # crowd heads
    for i in range(14):
        cx = x + 12 + i * 22
        p.disc(cx, y + 22, 5, (60, 48, 40) if i % 3 else (90, 70, 55))
        p.fill(cx - 6, y + 26, 12, 3, (60, 48, 40) if i % 3 else (90, 70, 55))


def art_football(p, x, y, w, h):
    p.fill(x, y, w, h, GREEN)
    for i in range(6):
        p.fill(x + i * 54, y, 27, h, (52, 128, 74))
    p.fill(x, y + 13, w, 1, WHITE)
    p.fill(x, y + 14, w, 1, WHITE)
    # scoreboard
    p.fill(x + 120, y + 3, 78, 12, INK)
    draw_text(p, x + 126, y + 6, "ARS 2-2 MCI", WHITE, 1)
    # ball
    p.disc(x + 260, y + 20, 6, WHITE)
    p.disc(x + 260, y + 20, 2, INK)


def art_f1(p, x, y, w, h):
    p.vgrad(x, y, w, h, (30, 30, 36), (70, 70, 80))
    # chequered band
    for i in range(12):
        for j in range(2):
            if (i + j) % 2 == 0:
                p.fill(x + i * 10, y + j * 6, 10, 6, WHITE)
            else:
                p.fill(x + i * 10, y + j * 6, 10, 6, INK)
    # speed lines + car
    for sy in (18, 22, 26):
        p.fill(x + 180, y + sy, 60, 1, GOLD)
    p.fill(x + 250, y + 14, 52, 8, RED)
    p.fill(x + 262, y + 8, 22, 6, RED)
    p.disc(x + 260, y + 23, 4, INK)
    p.disc(x + 292, y + 23, 4, INK)
    draw_text(p, x + 130, y + 16, "+31.476s", GOLD, 1)


def art_space(p, x, y, w, h):
    p.fill(x, y, w, h, (10, 14, 34))
    p.speckle(x, y, w, h, WHITE, 11, 5)
    # orbit ring
    p.ring(x + 160, y + 14, 11, GOLD, 1)
    # capsule
    p.fill(x + 150, y + 10, 20, 8, WHITE)
    p.fill(x + 150, y + 10, 5, 8, RED)
    p.fill(x + 168, y + 12, 6, 4, ORANGE)
    # small planet, top left of the strip
    p.disc(x + 40, y + 8, 6, SEA)
    p.disc(x + 40, y + 8, 4, (60, 140, 180))
    draw_text(p, x + 250, y + 10, "15:42 UTC", WHITE, 1)


def art_nfl(p, x, y, w, h):
    p.fill(x, y, w, h, (120, 90, 50))
    for i in range(8):
        p.fill(x + i * 40, y, 20, h, (140, 108, 60))
    # yard lines
    for lx in (60, 140, 220, 300):
        p.vline(x + lx, y, h, WHITE, 1)
    # goalposts
    p.vline(x + 30, y + 4, 18, (220, 200, 60), 2)
    p.vline(x + 46, y + 4, 18, (220, 200, 60), 2)
    p.hline(x + 30, y + 4, 18, (220, 200, 60), 2)
    # ball
    p.fill(x + 250, y + 16, 18, 8, (90, 50, 20))
    p.fill(x + 257, y + 18, 4, 4, WHITE)


# ---------------------------------------------------------------- the day's stories
# Headlines wrap at 26 chars (2 lines, scale 2); decks at 50 chars
# (2 lines, scale 1). Every story happened or was first reported on
# Sunday 29 November 2026; see news-image-20261129-research.md.

CARDS = [
    ("UKRAINE WAR • DRONES",
     "RUSSIA CLAIMS 1,017 DRONES DOWNED IN ONE NIGHT",
     "SECOND STRAIGHT NIGHT OVER 1,000 CLAIMED - 2,263 IN TWO NIGHTS. AT LEAST 4 KILLED.",
     "CLAIMED COUNTS - AP / REUTERS", art_drones),
    ("UKRAINE WAR • DIPLOMACY",
     "ZELENSKY OFFERS 'VERY BIG COMPROMISE'",
     "KYIV READY FOR A CEASEFIRE ALONG THE CURRENT FRONT LINE - NO ANNEXATION RECOGNISED.",
     "CONFIRMED - AL JAZEERA", art_ceasefire),
    ("ENERGY • OPEC+",
     "OPEC+ PUNTS ON 2027: QUOTAS FROZEN TO MARCH",
     "NO 2027 QUOTA TABLE PUBLISHED; CAPACITY FIGHT DEFERRED TO 6 JUN 2027. BRENT $95.44 FRI.",
     "CONFIRMED - REUTERS", art_oil),
    ("GAZA • CEASEFIRE",
     "GAZA: 1 KILLED SUNDAY; UN 'OUTRAGED' OVER MSF DEATHS",
     "TWO MORE DIE OF WOUNDS. 1,705+ DEAD SINCE THE TRUCE; THE 17TH MSF STAFFER KILLED.",
     "CONFIRMED - AP / UN NEWS", art_gaza),
    ("ISRAEL • POLITICS",
     "NETANYAHU OFFERS EISENKOT FIRST TURN AS PM",
     "RIVALS MEET IN TEL AVIV AFTER NEITHER BLOC WON 61 SEATS - NETANYAHU 53, EISENKOT 48.",
     "CONFIRMED - NPR / AP", art_meeting),
    ("CHINA • TAIWAN",
     "BEIJING: 'REUNIFICATION' CANNOT BE STOPPED",
     "CHINA ANSWERS TAIWAN'S LOCAL VOTE: DPP DOUBLED ITS HAUL TO 10 OF 22 RACES, LOST TAIPEI.",
     "CONFIRMED - REUTERS", art_taiwan),
    ("MYANMAR • AIRSTRIKES",
     "MYANMAR TOLL RISES ABOVE 70, AP REPORTS",
     "21 DEAD AT A WEDDING, AT LEAST 24 IN MRAUK-U HOMES, 29 AT A SCHOOL AND MONASTERY.",
     "REPORTED - AP / AFP / BBC", art_myanmar),
    ("EUROPE • PROTESTS",
     "TIRANA TURNS VIOLENT FOR A SECOND DAY",
     "TEAR GAS AND WATER CANNON AS 12 MORE ARE HURT. TENS OF THOUSANDS RALLY IN TBILISI.",
     "CONFIRMED - REUTERS", art_protest),
    ("FOOTBALL • PREMIER LEAGUE",
     "ARSENAL 2-2 MAN CITY: TIMBER RESCUES LEADERS",
     "83RD-MINUTE EQUALISER; VAR DENIES CITY A LAST-GASP PENALTY. ARSENAL STAY 6 CLEAR.",
     "CONFIRMED - REUTERS", art_football),
    ("FORMULA 1 • QATAR GP",
     "ANTONELLI WINS QATAR BY 31.476 SECONDS",
     "NEW CHAMPION TAKES HIS 10TH WIN OF THE SEASON; VERSTAPPEN CONFIRMED RUNNER-UP.",
     "CONFIRMED - FIA / REUTERS", art_f1),
    ("SPACE • CHINA",
     "PAKISTAN'S FIRST ASTRONAUT LEAVES ORBIT",
     "SHENZHOU-23 UNDOCKS 15:42 UTC WITH ZEESHAN ALI ABOARD - FIRST PAKISTANI IN ORBIT.",
     "CONFIRMED - REUTERS / XINHUA", art_space),
    ("NFL • SUNDAY",
     "GIANTS RALLY PAST COLTS ON 67-YARD RETURN",
     "GIPSON'S PUNT-RETURN TD SEALS 34-30. PATRIOTS ROUT CHARGERS 35-10; TEXANS WIN IN OT.",
     "CONFIRMED - FIELD LEVEL MEDIA", art_nfl),
]

BRIEFS = [
    "ECUADOR VOTES: 13.8M ELECT 222 MAYORS; OPPOSITION BARRED",
    "JORDAN UPHOLDS DEATH SENTENCES OVER CHURCH ATTACK; TOLL 10",
    "IRAQ JAILS 7 MORE FRENCH ISIS MEMBERS FOR LIFE; 35 OF 47 HELD",
    "SUDAN ARMY SAYS 150 RSF VEHICLES DESTROYED IN A WEEK",
    "SAUDI-LED COALITION VOWS RESPONSE TO HOUTHI ATTACKS",
    "YEMEN ARMY CLAIMS 87 HOUTHIS 'NEUTRALISED' IN 779 RAIDS",
    "UKRAINE HITS RUSSIAN REFINERY AND FUEL DEPOTS OVERNIGHT",
    "UKRAINIAN DRONE CRASHES ON TEA FARM IN TURKIYE'S RIZE",
    "RUSSIAN DRONES KILL 2 IN VINNYTSIA, HURT 11 IN KHARKIV",
    "CENTCOM CALLS IRAN HORMUZ CLAIMS 'FABRICATED LIES'",
    "REPORT: IRAN USED STARLINK IN ATTACKS ON US FORCES",
    "WORLD COURT REJECTS ARGENTINA BID OVER FALKLANDS OIL",
    "AP: ICC 'CAME UP SHORT' VETTING JUDGE CANDIDATES",
    "NATWEST SET TO NAME EX-BBVA CFO GOMEZ BRAVO FINANCE CHIEF",
    "INDIA'S SP GROUP SEEKS TATA BUYBACK TO RAISE $2.69BN",
    "THOUSANDS MARCH IN PUERTO RICO OVER COST OF LIVING",
    "GUNMEN KILL 11 COAL MINERS IN PAKISTAN'S BALOCHISTAN",
    "THOUSANDS PROTEST IN SWEDEN OVER ISRAEL'S GAZA ATTACKS",
    "MODI REAFFIRMS INDIA BACKS TWO-STATE SOLUTION",
    "UN RAPPORTEUR ALBANESE ARRIVES IN MEXICO AFTER BAR",
    "EU GAVE 91,615 RESIDENCE PERMITS TO US CITIZENS IN 2025",
    "SURVIVOR SERIES: BLOODLINE, TEAM FLAIR WIN WARGAMES",
    "FEENEY WINS FIRST SUPERCARS TITLE IN ADELAIDE FINALE",
    "GAUTHIER TIES NHL MONTHLY GOALS RECORD WITH 20 IN NOV",
    "MLS: DALLAS BEAT PORTLAND ON PENS; LAFC FORCE GAME 3",
    "CINCINNATI SACKS FOOTBALL COACH SATTERFIELD",
]

TIMELINE = [
    "07:00 NETANYAHU-EISENKOT MEET",
    "09:08 ZELENSKY CEASEFIRE TALK",
    "10:30 TWO DIE OF WOUNDS IN GAZA",
    "13:00 OPEC+ MEETINGS BEGIN",
    "13:17 RUSSIA CLAIMS 1,017 DRONES",
    "15:42 SHENZHOU-23 UNDOCKS",
    "18:00 ANTONELLI WINS QATAR GP",
    "18:20 ARSENAL 2-2 MAN CITY FT",
    "19:00 SPAIN POLLS CLOSE",
    "22:20 SANCHEZ CONCEDES",
]

NUMBERS = [
    ("186", "PP+VOX BLOC, 176 NEEDED"),
    ("1,017", "DRONES CLAIMED DOWNED"),
    ("~80%", "SPAIN TURNOUT, 40-YR HIGH"),
    ("31.476S", "ANTONELLI WIN MARGIN"),
    ("150", "RSF VEHICLES DESTROYED"),
    ("5 DAYS", "PAKISTAN'S 1ST ASTRONAUT"),
]

LEFTOUT = ("BLACK FRIDAY $13.1BN • TAIWAN ELECTIONS • MACY'S PARADE • "
           "LA QUAKE • MAN UTD 0-4 BRENTFORD • FRANCE MARCHES • MSF CLINIC "
           "STRIKE (FRI) • PALMEIRAS WIN LIBERTADORES • EL NINO FLOODS • "
           "KAMCHATKA M6.7 QUAKE • UGANDA EBOLA TRIAL • AMAZON STRIKES • "
           "FRIDAY MARKET CLOSES - ALL FIRST REPORTED BEFORE 29 NOV.")


# ---------------------------------------------------------------- assembly

def build_page():
    p = Page()
    masthead(p)                       # 12..99
    y = lead(p, 101)                  # 101..263
    y = section_bar(p, 255, "THE DAY IN TWELVE PICTURES",
                    "1 LEAD + 12 CARDS + 26 BRIEFS = 39 STORIES")  # ..285
    col_w, gap, ch = 320, 8, 100
    for i, (kicker, head, deck, tag, art) in enumerate(CARDS):
        cx = 16 + (i % 3) * (col_w + gap)
        cy = 277 + (i // 3) * (ch + 4)
        card(p, cx, cy, col_w, ch, kicker, head, deck, tag, art)
    y = briefs(p, 693, BRIEFS)        # ..841
    y = timeline(p, 845, TIMELINE)    # ..884
    y = numbers(p, 888, NUMBERS)      # ..926
    y = leftout(p, 930, wrap(LEFTOUT, 160))  # ..962
    footer(p, 966)                    # sources, legend, rule at 1014
    return p


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if not out_dir:
        out_dir = "/output" if os.path.isdir("/output") else "out"
    os.makedirs(out_dir, exist_ok=True)
    page = build_page()
    save_png(os.path.join(out_dir, "entry.png"), page.rows)
    print("wrote", os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
