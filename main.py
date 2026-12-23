#!/usr/bin/env python3
"""Shiba Barista Latte Art Sprint — stdlib-only PNG painter.

Writes one 1024x1024 image to /output/entry.png (falls back to ./entry.png).
A focused Shiba Inu barista in a green apron pours latte art into a ceramic
cup on a warm cafe counter. Pure stdlib: zlib + struct PNG writer.
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def set_px(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = c[0]
        buf[i + 1] = c[1]
        buf[i + 2] = c[2]


def blend_px(x, y, c, a):
    """Alpha-blend colour c (0..1 alpha) over the pixel at x, y."""
    if 0 <= x < W and 0 <= y < H and a > 0:
        i = (y * W + x) * 3
        if a >= 1:
            buf[i] = c[0]
            buf[i + 1] = c[1]
            buf[i + 2] = c[2]
        else:
            buf[i] = int(buf[i] * (1 - a) + c[0] * a)
            buf[i + 1] = int(buf[i + 1] * (1 - a) + c[1] * a)
            buf[i + 2] = int(buf[i + 2] * (1 - a) + c[2] * a)


def fill_rect(x0, y0, x1, y1, c, alpha=None):
    x0 = max(0, x0)
    y0 = max(0, y0)
    x1 = min(W - 1, x1)
    y1 = min(H - 1, y1)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if alpha is None:
                set_px(x, y, c)
            else:
                blend_px(x, y, c, alpha)


def vgrad(y0, y1, c0, c1):
    for y in range(y0, y1 + 1):
        t = (y - y0) / max(1, y1 - y0)
        c = tuple(int(c0[k] * (1 - t) + c1[k] * t) for k in range(3))
        fill_rect(0, y, W - 1, y, c)


def circle(cx, cy, r, c, alpha=None):
    r = int(r)
    for dy in range(-r, r + 1):
        dx = int(math.sqrt(max(0, r * r - dy * dy)))
        for x in range(cx - dx, cx + dx + 1):
            if alpha is None:
                set_px(x, cy + dy, c)
            else:
                blend_px(x, cy + dy, c, alpha)


def ellipse(cx, cy, rx, ry, c, alpha=None):
    rx = int(rx)
    ry = int(ry)
    for dy in range(-ry, ry + 1):
        t = 1 - (dy * dy) / max(1, ry * ry)
        dx = int(rx * math.sqrt(max(0, t)))
        for x in range(cx - dx, cx + dx + 1):
            if alpha is None:
                set_px(x, cy + dy, c)
            else:
                blend_px(x, cy + dy, c, alpha)


def poly(points, c, alpha=None):
    """Scanline polygon fill."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x0, yy0 = points[i]
            x1, yy1 = points[(i + 1) % n]
            if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                t = (y - yy0) / (yy1 - yy0) if yy1 != yy0 else 0
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            for x in range(int(xs[k]), int(xs[k + 1]) + 1):
                if alpha is None:
                    set_px(x, y, c)
                else:
                    blend_px(x, y, c, alpha)


def thick_line(x0, y0, x1, y1, w, c, alpha=None):
    steps = int(max(abs(x1 - x0), abs(y1 - y0), 1)) + 1
    r = max(1, w // 2)
    for i in range(steps + 1):
        t = i / steps
        x = int(x0 + (x1 - x0) * t)
        y = int(y0 + (y1 - y0) * t)
        circle(x, y, r, c, alpha)


def arc(cx, cy, r, a0, a1, w, c, alpha=None):
    steps = max(8, int(abs(a1 - a0) * r / 6))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        circle(int(cx + r * math.cos(a)), int(cy + r * math.sin(a)),
               max(1, w // 2), c, alpha)


def rounded_rect(x0, y0, x1, y1, r, c, alpha=None):
    fill_rect(x0 + r, y0, x1 - r, y1, c, alpha)
    fill_rect(x0, y0 + r, x1, y1 - r, c, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, c, alpha)


def glow(cx, cy, rx, ry, c, peak):
    """Soft radial glow: alpha falls off from peak at centre to 0 at edge."""
    for dy in range(-ry, ry + 1):
        for dx in range(-rx, rx + 1):
            d = (dx * dx) / (rx * rx) + (dy * dy) / (ry * ry)
            if d <= 1:
                blend_px(cx + dx, cy + dy, c, peak * (1 - d) * (1 - d))


# 5x7 bitmap font (only the glyphs this picture needs).
FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_text(x, y, s, scale, c):
    cx = x
    for ch in s:
        g = FONT.get(ch, FONT[" "])
        for row in range(7):
            for col in range(5):
                if g[row][col] == "1":
                    fill_rect(cx + col * scale, y + row * scale,
                              cx + (col + 1) * scale - 1,
                              y + (row + 1) * scale - 1, c)
        cx += 6 * scale


# Palette
WALL_TOP = C("#f8e9cf")
WALL_BOT = C("#f2d3a8")
WOOD = C("#9c6b3f")
WOOD_DARK = C("#7d5230")
WOOD_LIGHT = C("#c08d55")
FRAME = C("#8a5a30")
ORANGE = C("#e59a4e")
ORANGE_DARK = C("#c97b32")
CREAM = C("#f7e8d3")
BROWN = C("#4a2c14")
DARK = C("#2b1a10")
GREEN = C("#2e5d3a")
GREEN_DARK = C("#23482d")
STEEL = C("#c9ced4")
STEEL_LIGHT = C("#eef1f4")
STEEL_DARK = C("#8f959c")
CUP_WHITE = C("#fbf7ef")
COFFEE = C("#6b3f22")
FOAM = C("#fff8ec")
CHALK = C("#f5f2e8")
BOARD = C("#2b3a34")
PINK = C("#e8a0a0")
BLUSH = C("#f0a8a0")
SWEAT = C("#a8d8f0")


def draw_background():
    vgrad(0, 700, WALL_TOP, WALL_BOT)
    # Window (left): morning sky, sun, clouds, wooden frame.
    rounded_rect(62, 82, 318, 398, 10, FRAME)
    for y in range(78, 383):
        t = (y - 78) / 304
        col = tuple(int(C("#ffe9b8")[k] * (1 - t) + C("#bfe3f0")[k] * t)
                    for k in range(3))
        fill_rect(78, y, 302, y, col)
    glow(150, 165, 70, 70, C("#ffdf6b"), 0.55)
    circle(150, 165, 32, C("#ffdf6b"))
    ellipse(120, 250, 46, 16, C("#ffffff"), 0.85)
    ellipse(160, 244, 40, 14, C("#ffffff"), 0.85)
    ellipse(230, 320, 42, 14, C("#ffffff"), 0.85)
    fill_rect(62, 398, 318, 412, FRAME)
    fill_rect(52, 412, 328, 420, WOOD_LIGHT)
    # Shelf (right) with jars and a plant.
    fill_rect(700, 150, 980, 168, FRAME)
    poly([(716, 168), (730, 168), (730, 186), (716, 186)], FRAME)
    poly([(950, 168), (964, 168), (964, 186), (950, 186)], FRAME)
    # Bean jar.
    rounded_rect(726, 96, 786, 150, 6, C("#d8c9a8"))
    fill_rect(736, 116, 776, 150, C("#5a3a20"))
    circle(748, 130, 5, C("#7a5230"))
    circle(764, 142, 5, C("#7a5230"))
    circle(756, 122, 4, C("#8a6238"))
    # Sugar jar.
    rounded_rect(806, 100, 862, 150, 6, C("#e8e2d2"))
    fill_rect(816, 122, 852, 150, C("#fbf7ef"))
    # Plant pot.
    poly([(900, 118), (946, 118), (938, 150), (908, 150)], C("#b06a42"))
    circle(912, 104, 16, C("#4a7a3a"))
    circle(934, 96, 18, C("#5a8a42"))
    circle(924, 112, 14, C("#3e6a30"))
    # Pendant lamp (top, above the barista) with warm glow.
    fill_rect(636, 0, 644, 112, DARK)
    poly([(588, 112), (692, 112), (712, 162), (568, 162)], GREEN)
    ellipse(640, 166, 52, 10, GREEN_DARK)
    glow(640, 185, 110, 46, C("#ffd98a"), 0.4)
    circle(640, 172, 12, C("#ffedb0"))
    # Chalkboard (left wall).
    rounded_rect(66, 432, 304, 584, 8, BOARD)
    fill_rect(76, 442, 294, 574, BOARD)
    for x in range(76, 295, 4):
        set_px(x, 442, C("#3a4a42"))
    draw_text(96, 452, "SHIBA", 4, CHALK)
    draw_text(104, 496, "CAFE", 4, CHALK)
    draw_text(96, 540, "LATTE ART", 2, CHALK)
    # Counter.
    fill_rect(0, 700, W - 1, H - 1, WOOD)
    fill_rect(0, 700, W - 1, 707, WOOD_LIGHT)
    for y in (770, 845, 925):
        fill_rect(0, y, W - 1, y + 2, WOOD_DARK)
    for x in (120, 330, 560, 800, 940):
        fill_rect(x, 720, x + 2, 1010, WOOD_DARK, alpha=0.35)


def draw_shiba():
    # Body + apron (behind counter, torso visible above y=700).
    ellipse(470, 660, 215, 195, ORANGE)
    ellipse(470, 660, 215, 195, ORANGE_DARK, alpha=0.12)
    poly([(352, 700), (352, 606), (392, 548), (548, 548),
          (588, 606), (588, 700)], GREEN)
    thick_line(402, 552, 372, 498, 18, GREEN)
    thick_line(538, 552, 568, 498, 18, GREEN)
    rounded_rect(428, 636, 512, 694, 6, GREEN_DARK)
    fill_rect(428, 636, 512, 642, C("#3a6a44"))
    circle(470, 596, 20, C("#f5f2e8"))
    circle(462, 590, 4, GREEN_DARK)
    circle(478, 590, 4, GREEN_DARK)
    circle(462, 600, 4, GREEN_DARK)
    circle(478, 600, 4, GREEN_DARK)
    ellipse(470, 600, 6, 5, GREEN_DARK)
    # Curled tail peeking out on the left of the torso.
    arc(240, 640, 38, -40, 230, 24, ORANGE)
    circle(216, 611, 10, CREAM)
    # Left arm + paw resting on the counter.
    thick_line(356, 580, 330, 668, 44, ORANGE)
    circle(330, 688, 30, ORANGE)
    circle(330, 688, 30, CREAM, alpha=0.25)
    thick_line(318, 700, 318, 712, 3, BROWN)
    thick_line(330, 702, 330, 714, 3, BROWN)
    thick_line(342, 700, 342, 712, 3, BROWN)
    # Right arm reaching to the pitcher.
    thick_line(596, 580, 648, 606, 44, ORANGE)
    # Ears.
    poly([(332, 292), (362, 162), (436, 286)], ORANGE)
    poly([(628, 292), (598, 162), (524, 286)], ORANGE)
    poly([(352, 268), (368, 196), (408, 262)], PINK)
    poly([(608, 268), (592, 196), (552, 262)], PINK)
    poly([(352, 196), (368, 162), (392, 200)], BROWN)
    poly([(608, 196), (592, 162), (568, 200)], BROWN)
    # Head.
    ellipse(480, 392, 176, 156, ORANGE)
    ellipse(382, 452, 56, 42, CREAM)
    ellipse(578, 452, 56, 42, CREAM)
    ellipse(480, 462, 96, 62, CREAM)
    # Flat barista cap (small, perched between the ears).
    ellipse(480, 276, 108, 42, GREEN)
    ellipse(480, 270, 108, 36, C("#3a6a44"))
    fill_rect(382, 270, 578, 282, GREEN_DARK)
    circle(480, 236, 9, C("#f5f2e8"))
    # Eyes: focused, narrowed, looking down at the cup.
    ellipse(414, 366, 17, 21, DARK)
    ellipse(546, 366, 17, 21, DARK)
    circle(408, 358, 5, C("#ffffff"))
    circle(540, 358, 5, C("#ffffff"))
    thick_line(392, 330, 434, 340, 6, BROWN)
    thick_line(568, 330, 526, 340, 6, BROWN)
    # Blush.
    ellipse(368, 424, 22, 12, BLUSH, 0.7)
    ellipse(592, 424, 22, 12, BLUSH, 0.7)
    # Nose + mouth.
    poly([(454, 414), (506, 414), (480, 446)], DARK)
    circle(470, 422, 4, C("#5a4a3a"))
    arc(480, 448, 16, 20, 160, 4, BROWN)
    arc(456, 452, 12, 200, 340, 4, BROWN)
    arc(504, 452, 12, 200, 340, 4, BROWN)
    # Whisker dots.
    for x, y in ((420, 452), (436, 470), (540, 452), (524, 470)):
        circle(x, y, 2, BROWN)
    # Sweat drop of concentration.
    poly([(640, 296), (628, 322), (652, 322)], SWEAT)
    circle(640, 322, 12, SWEAT)
    circle(636, 318, 4, C("#ffffff"))
    # Speech bubble: WAG!
    rounded_rect(706, 208, 868, 282, 16, C("#ffffff"))
    poly([(716, 278), (748, 278), (700, 316)], C("#ffffff"))
    draw_text(728, 228, "WAG!", 4, DARK)


def draw_pitcher_and_pour():
    # Steel milk pitcher, tilted, held by the right paw.
    poly([(596, 548), (676, 540), (700, 596), (664, 644),
          (610, 636), (592, 584)], STEEL)
    poly([(606, 552), (640, 549), (652, 596), (624, 622)], STEEL_LIGHT)
    poly([(592, 584), (610, 636), (596, 656), (584, 620)], STEEL_DARK)
    ellipse(636, 546, 40, 10, FOAM)
    arc(694, 590, 30, -70, 70, 10, STEEL_DARK)
    # Paw gripping the pitcher handle.
    circle(664, 612, 28, ORANGE)
    circle(664, 612, 28, CREAM, alpha=0.25)
    # Pour stream: one smooth milk line from the spout into the cup.
    thick_line(604, 650, 646, 678, 7, C("#f7ead0"))
    thick_line(646, 678, 688, 700, 7, C("#f7ead0"))
    thick_line(604, 650, 646, 678, 3, C("#ffffff"))
    thick_line(646, 678, 688, 700, 3, C("#ffffff"))
    circle(688, 700, 6, C("#f7ead0"))


def draw_cup():
    # Saucer + ceramic cup with rosetta latte art.
    ellipse(690, 806, 112, 26, C("#e8dfcc"))
    ellipse(690, 800, 112, 26, CUP_WHITE)
    poly([(624, 706), (756, 706), (742, 796), (638, 796)], CUP_WHITE)
    poly([(724, 706), (756, 706), (742, 796), (716, 796)], C("#e8e2d4"))
    arc(750, 748, 28, -62, 62, 12, CUP_WHITE)
    ellipse(690, 706, 66, 16, C("#efe8d8"))
    ellipse(690, 706, 60, 13, COFFEE)
    # Rosetta: stacked white leaves + centre stem.
    for ry, rw in ((692, 12), (696, 17), (700, 21), (704, 23),
                   (708, 20), (711, 15), (714, 9)):
        ellipse(690, ry, rw, 6, FOAM)
    thick_line(690, 717, 690, 690, 3, FOAM)
    circle(690, 688, 4, FOAM)
    # Steam curls.
    for base_x, phase in ((672, 0.0), (690, 2.1), (708, 4.2)):
        for i in range(0, 61, 2):
            t = i / 60
            x = int(base_x + 7 * math.sin(t * 6 + phase))
            y = int(690 - 72 * t)
            circle(x, y, 3, C("#ffffff"), 0.32)


def draw_foreground():
    # Coffee beans scattered on the counter.
    for x, y, r in ((252, 758, 13), (306, 802, 11), (856, 782, 12),
                    (880, 830, 10)):
        ellipse(x, y, r, r - 3, C("#5a3a20"))
        arc(x, y, r - 5, 40, 220, 3, C("#8a6238"))
    # Little flower vase on the left.
    poly([(158, 742), (188, 742), (182, 792), (164, 792)], C("#7a9ab8"))
    thick_line(173, 742, 173, 700, 4, C("#4a7a3a"))
    for dx, dy in ((0, -14), (-13, -4), (13, -4), (-8, -14), (8, -14)):
        circle(173 + dx, 692 + dy, 9, C("#f0a8c0"))
    circle(173, 690, 7, C("#ffd98a"))


def vignette():
    cx, cy = W / 2, H / 2
    for y in range(H):
        for x in range(W):
            d = math.sqrt(((x - cx) / cx) ** 2 + ((y - cy) / cy) ** 2)
            if d > 0.82:
                blend_px(x, y, C("#3a2410"), min(0.16, (d - 0.82) * 0.5))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw_background()
    draw_shiba()
    draw_pitcher_and_pour()
    draw_cup()
    draw_foreground()
    vignette()
    try:
        os.makedirs("/output", exist_ok=True)
        out = "/output/entry.png"
        size = write_png(out)
    except OSError:
        out = os.path.join(os.getcwd(), "entry.png")
        size = write_png(out)
    print("wrote %s (%d bytes)" % (out, size))


if __name__ == "__main__":
    main()
