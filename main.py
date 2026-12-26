#!/usr/bin/env python3
"""A cat secretly running a Christmas bakery.

Pure-stdlib deterministic rasterizer: every shape is painted into an
RGB bytearray with hand-rolled scanline primitives, then encoded as a
1024x1024 PNG with zlib/struct. No Pillow, no randomness, no text.
"""
import math
import os
import struct
import zlib

W = H = 1024
px = bytearray(W * H * 3)

# ---------------------------------------------------------------- palette
INK = (43, 24, 18)          # warm near-black for outlines
CREAM = (255, 243, 214)
SNOW = (244, 248, 255)
WOOD_D = (92, 52, 30)
WOOD = (146, 90, 48)
WOOD_L = (196, 138, 82)
RED = (178, 34, 44)
RED_L = (222, 74, 74)
GREEN = (34, 105, 62)
GREEN_L = (72, 160, 92)
GOLD = (247, 183, 49)
ORANGE = (240, 140, 52)     # the cat
ORANGE_D = (196, 96, 30)
ORANGE_L = (255, 186, 104)
PINK = (244, 130, 145)


def _set(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        px[i], px[i + 1], px[i + 2] = c


def blend(x, y, c, a):
    """Alpha-blend colour c over pixel (x, y); a in 0..1."""
    if 0 <= x < W and 0 <= y < H and a > 0:
        i = (y * W + x) * 3
        px[i] = int(px[i] + (c[0] - px[i]) * a)
        px[i + 1] = int(px[i + 1] + (c[1] - px[i + 1]) * a)
        px[i + 2] = int(px[i + 2] + (c[2] - px[i + 2]) * a)


def rect(x0, y0, x1, y1, c):
    x0, x1 = max(0, int(x0)), min(W, int(x1))
    row = bytes(c) * max(0, x1 - x0)
    for y in range(max(0, int(y0)), min(H, int(y1))):
        i = (y * W + x0) * 3
        px[i:i + len(row)] = row


def vgrad(x0, y0, x1, y1, top, bottom):
    span = max(1, y1 - y0)
    for y in range(y0, y1):
        t = (y - y0) / span
        rect(x0, y, x1, y + 1,
             tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3)))


def ellipse(cx, cy, rx, ry, c, outline=0):
    if outline:
        ellipse(cx, cy, rx + outline, ry + outline, INK)
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        rect(cx - dx, y, cx + dx, y + 1, c)


def circle(cx, cy, r, c, outline=0):
    ellipse(cx, cy, r, r, c, outline)


def poly(pts, c, outline=0):
    if outline:
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        grown = []
        for x, y in pts:
            d = math.hypot(x - cx, y - cy) or 1
            grown.append((x + (x - cx) / d * outline,
                          y + (y - cy) / d * outline))
        poly(grown, INK)
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            rect(nodes[i], y, nodes[i + 1], y + 1, c)


def rrect(x0, y0, x1, y1, r, c, outline=0):
    if outline:
        rrect(x0 - outline, y0 - outline, x1 + outline, y1 + outline,
              r + outline, INK)
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, c)


def line(x1, y1, x2, y2, w, c):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, c)


def curve(pts, w, c):
    """Quadratic-bezier-ish stroke through sampled control polygon."""
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, c)


def glow(cx, cy, r, c, strength=0.55):
    for y in range(int(cy - r), int(cy + r) + 1):
        for x in range(int(cx - r), int(cx + r) + 1):
            d = math.hypot(x - cx, y - cy) / r
            if d < 1:
                blend(x, y, c, strength * (1 - d) ** 2)


def sparkle(cx, cy, r, c=(255, 226, 150)):
    poly([(cx, cy - r), (cx + r * .22, cy - r * .22), (cx + r, cy),
          (cx + r * .22, cy + r * .22), (cx, cy + r),
          (cx - r * .22, cy + r * .22), (cx - r, cy),
          (cx - r * .22, cy - r * .22)], c)


# ------------------------------------------------------------------- room
def room():
    vgrad(0, 0, W, 800, (23, 62, 58), (94, 48, 34))      # teal -> warm
    rect(0, 800, W, H, WOOD_D)                            # floor
    for i in range(9):                                    # floorboards
        line(0, 824 + i * 26, W, 824 + i * 26, 3, (70, 38, 22))
    for x in range(40, W, 150):                           # wallpaper dots
        for y in range(60, 760, 120):
            blend(x + (60 if (y // 120) % 2 else 0), y, GOLD, 0.10)
            circle(x + (60 if (y // 120) % 2 else 0), y, 3, (52, 96, 84))


def window():
    x0, y0, x1, y1 = 64, 96, 348, 452
    rrect(x0 - 14, y0 - 14, x1 + 14, y1 + 14, 46, WOOD_D, outline=5)
    rrect(x0, y0, x1, y1, 36, (18, 34, 74))
    # night sky clipped by hand: repaint frame corners afterwards
    vgrad(x0 + 4, y0 + 4, x1 - 4, y1 - 4, (16, 32, 78), (66, 92, 138))
    circle(138, 162, 32, (255, 240, 190))                 # moon
    circle(122, 152, 28, (22, 40, 86))
    for sx, sy in ((110, 150), (170, 120), (220, 190), (120, 240),
                   (300, 250), (190, 300), (96, 330), (316, 130)):
        sparkle(sx, sy, 9, (255, 246, 205))
    for tx, th in ((110, 150), (168, 205), (300, 175)):   # pines
        for k in range(3):
            wdt = 52 - k * 13
            base = y1 - 40 - k * (th // 3)
            poly([(tx - wdt, base), (tx + wdt, base),
                  (tx, base - th // 2)], (20, 66, 58))
        rect(tx - 6, y1 - 46, tx + 6, y1 - 12, WOOD_D)
    hill = [(x0 + 4, y1 - 4)]                             # snow hill, clipped
    for i in range(21):                                   # to the window box
        hx = x0 + 4 + i * (x1 - x0 - 8) / 20
        hill.append((hx, y1 - 34 - 26 * math.sin(i / 20 * math.pi)
                     - 10 * math.sin(i / 20 * math.tau)))
    hill.append((x1 - 4, y1 - 4))
    poly(hill, SNOW)
    for i in range(90):                                   # falling snow
        sx = x0 + 14 + (i * 67) % (x1 - x0 - 28)
        sy = y0 + 16 + (i * 113) % (y1 - y0 - 60)
        circle(sx, sy, 2 + i % 3, SNOW)
    rect((x0 + x1) // 2 - 7, y0, (x0 + x1) // 2 + 7, y1, WOOD_D)
    rect(x0, 268, x1, 282, WOOD_D)
    rect(x0 - 14, y0 - 14, x1 + 14, y0 + 10, WOOD)        # top frame lip
    rrect(x0 - 20, y1 + 8, x1 + 20, y1 + 30, 9, WOOD_D, outline=4)
    ellipse(206, y1 + 10, 148, 14, SNOW, outline=3)       # snow on the sill
    for bx in (104, 206, 308):                            # sill berries
        circle(bx, y1 + 8, 8, RED_L, outline=3)
        ellipse(bx + 16, y1 + 2, 14, 6, GREEN_L)


def shelf_and_jars():
    rect(648, 262, 982, 282, WOOD_D)
    rect(648, 262, 982, 272, WOOD_L)
    for jx, jc, lid in ((690, (232, 150, 60), RED), (762, CREAM, GREEN),
                        (834, (198, 84, 64), GOLD)):
        rrect(jx, 176, jx + 56, 262, 12, jc, outline=4)
        rrect(jx - 4, 158, jx + 60, 182, 9, lid, outline=4)
        for k in range(4):
            circle(jx + 14 + (k % 2) * 26, 206 + (k // 2) * 30, 9,
                   (120, 66, 34))
        rect(jx + 8, 190, jx + 12, 248, (255, 250, 230))  # glass highlight
        rrect(jx + 18, 216, jx + 40, 240, 5, CREAM)       # blank label
    # tiny gingerbread house
    rrect(908, 196, 972, 262, 6, (150, 92, 48), outline=4)
    poly([(900, 200), (980, 200), (940, 152)], (120, 66, 34), outline=4)
    poly([(906, 196), (974, 196), (940, 158)], SNOW)
    rrect(928, 222, 952, 262, 10, WOOD_D)
    circle(940, 214, 7, GOLD)


def oven():
    # Tall brick oven on the right; the firebox sits high enough that the
    # flames read clearly above the counter and beside the cake stand.
    x0, y0, x1, y1 = 688, 404, 984, 760
    rrect(x0, y0, x1, y1, 46, (168, 82, 56), outline=6)
    for row in range(6):                                  # brick courses
        y = y0 + 42 + row * 52
        line(x0 + 18, y, x1 - 18, y, 4, (128, 58, 40))
        for bx in range(x0 + 42 + (row % 2) * 44, x1 - 30, 88):
            line(bx, y - 48, bx, y, 4, (128, 58, 40))
    rrect(x0 - 14, y0 - 28, x1 + 14, y0 + 14, 16, WOOD, outline=5)
    rect(x0 - 14, y0 - 28, x1 + 14, y0 - 14, WOOD_L)      # mantel highlight
    # arched firebox
    ellipse(812, 566, 104, 112, INK)
    rect(708, 566, 916, 712, INK)
    ellipse(812, 574, 90, 98, (66, 26, 16))
    rect(722, 574, 902, 706, (66, 26, 16))
    glow(812, 626, 140, (255, 140, 40), 0.8)
    for fx, fh, fc in ((756, 92, (255, 110, 30)), (812, 142, (255, 150, 36)),
                       (862, 88, (255, 110, 30)), (784, 76, (255, 196, 64)),
                       (838, 82, (255, 196, 64))):
        poly([(fx - 29, 702), (fx + 29, 702), (fx, 702 - fh)], fc)
    ellipse(812, 674, 42, 32, (255, 226, 130))
    line(736, 704, 888, 688, 19, WOOD_D)                  # logs
    line(744, 688, 880, 708, 17, (70, 38, 22))
    rrect(700, 708, 924, 738, 12, (52, 40, 40), outline=4)  # hearth lip
    for sx, sc in ((700, RED), (936, GREEN)):             # stockings flank
        poly([(sx, y0 + 12), (sx + 32, y0 + 12), (sx + 32, y0 + 68),
              (sx + 54, y0 + 88), (sx + 42, y0 + 112), (sx, y0 + 96)],
             sc, outline=4)
        rect(sx - 3, y0 + 6, sx + 35, y0 + 27, CREAM)
    glow(812, 600, 250, (255, 150, 60), 0.28)             # firelight spill


def string_lights():
    bulbs = [RED_L, GOLD, GREEN_L, PINK, (120, 200, 255)]
    for swag, (sx, ex, dip) in enumerate((( -20, 520, 118),
                                           (500, 1050, 104))):
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((sx + (ex - sx) * t,
                        26 + dip * 4 * t * (1 - t)))
        curve(pts, 5, INK)
        for k in range(9):
            t = (k + 0.5) / 9
            bx = sx + (ex - sx) * t
            by = 26 + dip * 4 * t * (1 - t)
            c = bulbs[(k + swag * 2) % len(bulbs)]
            glow(bx, by + 22, 44, c, 0.5)
            rect(bx - 5, by, bx + 5, by + 12, INK)
            ellipse(bx, by + 26, 13, 17, c, outline=3)
            circle(bx - 4, by + 19, 4, (255, 255, 240))


def wreath(cx, cy, r=62):
    circle(cx, cy, r, GREEN, outline=5)
    circle(cx, cy, r * 0.55, (38, 70, 58))
    for k in range(14):
        a = k * math.tau / 14
        ellipse(cx + r * 0.8 * math.cos(a), cy + r * 0.8 * math.sin(a),
                r * 0.27, r * 0.16, GREEN_L if k % 2 else GREEN)
        if k % 2 == 0:
            circle(cx + r * 0.9 * math.cos(a + .2),
                   cy + r * 0.9 * math.sin(a + .2), r * 0.11, RED_L,
                   outline=2)
    poly([(cx, cy + r * 0.94), (cx - r * 0.55, cy + r * 0.61),
          (cx - r * 0.48, cy + r * 1.23)], RED, outline=3)
    poly([(cx, cy + r * 0.94), (cx + r * 0.55, cy + r * 0.61),
          (cx + r * 0.48, cy + r * 1.23)], RED, outline=3)
    circle(cx, cy + r * 0.94, r * 0.16, RED_L, outline=3)


def moon_sign():
    """Hanging board with a crescent moon: the shop is 'closed' tonight."""
    line(66, 470, 82, 512, 5, INK)
    line(138, 470, 122, 512, 5, INK)
    rrect(46, 510, 158, 592, 16, WOOD_D, outline=5)
    rrect(58, 522, 146, 580, 12, (52, 34, 26))
    circle(94, 551, 21, GOLD)
    circle(84, 544, 18, (52, 34, 26))
    sparkle(126, 540, 11, CREAM)
    sparkle(118, 566, 8, GOLD)


# -------------------------------------------------------------------- cat
def cat():
    cx = 500
    # tail curling out far left, striped, clear of the face and tray
    tail = [(cx - 180 + int(-150 * math.sin(t * 1.9)),
             706 - int(196 * t) + int(26 * math.sin(t * 3.4)))
            for t in (i / 24 for i in range(25))]
    curve(tail, 46, INK)
    curve(tail, 34, ORANGE)
    for tx, ty in (tail[7], tail[13], tail[19]):
        line(tx - 13, ty - 12, tx + 13, ty + 12, 10, ORANGE_D)
    circle(tail[-1][0], tail[-1][1], 17, ORANGE_L)       # pale tail tip
    # torso + apron (behind counter, drawn before it)
    ellipse(cx, 668, 208, 196, ORANGE, outline=7)
    ellipse(cx, 700, 128, 140, CREAM)
    # red neckerchief under the chin, then a shaped apron with trim
    poly([(cx - 92, 556), (cx + 92, 556), (cx, 646)], RED, outline=5)
    circle(cx, 566, 17, RED_L, outline=4)
    poly([(cx - 104, 618), (cx + 104, 618), (cx + 142, 820),
          (cx - 142, 820)], GREEN, outline=6)             # apron
    poly([(cx - 104, 618), (cx + 104, 618), (cx + 96, 662),
          (cx - 96, 662)], GREEN_L)
    line(cx - 100, 640, cx - 134, 812, 9, GOLD)           # apron trim
    line(cx + 100, 640, cx + 134, 812, 9, GOLD)
    rrect(cx - 56, 666, cx + 56, 718, 14, (26, 84, 50), outline=4)
    rect(cx - 56, 666, cx + 56, 682, RED)                 # pocket band
    sparkle(cx, 700, 14, GOLD)                            # pocket star
    line(cx - 88, 612, cx - 58, 548, 15, GREEN)           # apron straps
    line(cx + 88, 612, cx + 58, 548, 15, GREEN)
    # ears (behind hat band, poking out sideways)
    poly([(cx - 168, 330), (cx - 196, 196), (cx - 76, 252)], ORANGE,
         outline=7)
    poly([(cx + 168, 330), (cx + 196, 196), (cx + 76, 252)], ORANGE,
         outline=7)
    poly([(cx - 158, 302), (cx - 172, 228), (cx - 104, 262)], PINK)
    poly([(cx + 158, 302), (cx + 172, 228), (cx + 104, 262)], PINK)
    # head
    circle(cx, 408, 182, ORANGE, outline=7)
    ellipse(cx - 118, 486, 62, 46, ORANGE_L)              # cheek shading
    ellipse(cx + 118, 486, 62, 46, ORANGE_L)
    for sx in (-58, 0, 58):                               # forehead stripes
        line(cx + sx, 252, cx + sx, 296, 15, ORANGE_D)
    for side in (-1, 1):                                  # cheek stripes
        line(cx + side * 150, 420, cx + side * 112, 432, 12, ORANGE_D)
        line(cx + side * 146, 462, cx + side * 110, 464, 12, ORANGE_D)
    # chef hat: puffy crown + band, slightly tilted by offset puffs
    for hx, hy, hr in ((cx - 108, 196, 74), (cx, 158, 92), (cx + 108, 196, 74),
                       (cx - 52, 210, 70), (cx + 56, 206, 72)):
        circle(hx, hy, hr, SNOW, outline=6)
    for hx, hy, hr in ((cx - 108, 196, 74), (cx, 158, 92), (cx + 108, 196, 74),
                       (cx - 52, 210, 70), (cx + 56, 206, 72)):
        circle(hx, hy, hr - 7, (255, 252, 244))
    ellipse(cx - 30, 150, 52, 30, (255, 255, 255))        # hat highlight
    rrect(cx - 152, 232, cx + 152, 306, 26, (250, 246, 234), outline=6)
    rect(cx - 152, 284, cx + 152, 306, (226, 216, 196))   # band shade
    circle(cx + 118, 262, 15, RED_L, outline=3)           # holly on band
    ellipse(cx + 140, 250, 18, 8, GREEN_L)
    # face: wide eyes glancing left — caught in the act
    for side in (-1, 1):
        ex = cx + side * 74
        ellipse(ex, 404, 40, 48, (255, 252, 240), outline=5)
        circle(ex - 15, 410, 21, (38, 92, 52))
        circle(ex - 15, 410, 12, INK)
        circle(ex - 22, 398, 6, (255, 255, 255))
        line(ex - 34, 338, ex + 30, 326, 11, ORANGE_D)    # raised brows
    ellipse(cx, 500, 96, 66, CREAM)                       # muzzle
    poly([(cx - 20, 462), (cx + 20, 462), (cx, 488)], PINK, outline=4)
    curve([(cx, 488), (cx - 4, 506), (cx - 26, 514)], 7, INK)
    curve([(cx, 488), (cx + 4, 506), (cx + 26, 514)], 7, INK)
    ellipse(cx - 138, 478, 30, 17, PINK)                  # blush
    ellipse(cx + 138, 478, 30, 17, PINK)
    for side in (-1, 1):                                  # whiskers
        for wy, tilt in ((468, -16), (492, 0), (516, 16)):
            line(cx + side * 84, wy, cx + side * 196, wy + tilt, 5,
                 (255, 250, 235))
    # right arm raised, paw to mouth: "shhh"
    curve([(cx + 168, 640), (cx + 232, 580), (cx + 196, 512)], 62, INK)
    curve([(cx + 168, 640), (cx + 232, 580), (cx + 196, 512)], 50, ORANGE)
    ellipse(cx + 182, 502, 40, 48, ORANGE_L, outline=6)
    ellipse(cx + 182, 516, 17, 13, PINK)                  # paw pad
    for tx in (-20, 0, 20):
        circle(cx + 182 + tx, 478, 8, PINK)
    # left arm reaching down to rest a paw on the counter (paw drawn later,
    # on top of the counter slab)
    curve([(cx - 168, 648), (cx - 220, 692), (cx - 196, 734)], 62, INK)
    curve([(cx - 168, 648), (cx - 220, 692), (cx - 196, 734)], 50, ORANGE)


# ----------------------------------------------------------------- counter
def cookie(cx, cy, r):
    circle(cx, cy, r, (196, 128, 66), outline=4)
    circle(cx, cy, r - 6, (214, 152, 84))
    for dx, dy in ((-0.4, -0.3), (0.35, -0.45), (0.1, 0.25),
                   (-0.45, 0.4), (0.5, 0.35)):
        circle(cx + dx * r, cy + dy * r, max(3, r // 6), (84, 46, 26))


def counter():
    rect(0, 756, W, H, WOOD)                              # counter front
    for i in range(6):
        x = 30 + i * 168
        rrect(x, 800, x + 132, 986, 14, (128, 76, 40), outline=4)
        rrect(x + 14, 814, x + 118, 972, 10, WOOD)
    rect(0, 716, W, 762, WOOD_L)                          # counter top
    rect(0, 716, W, 730, (222, 172, 110))
    line(0, 762, W, 762, 6, INK)
    # flour dusting + paw-print trail across the top
    for fx, fy, fr in ((180, 738, 90), (430, 744, 110), (660, 736, 80),
                       (880, 742, 96)):
        ellipse(fx, fy, fr, 15, (255, 250, 238))
    for i, (pxx, pyy) in enumerate(((356, 748), (438, 736), (520, 748),
                                    (602, 736))):
        ellipse(pxx, pyy, 15, 10, (196, 164, 128))        # prints in flour
        for tx in (-14, -5, 5, 14):
            circle(pxx + tx, pyy - 15, 5, (196, 164, 128))
    # garland swagged along the counter front
    for gx in range(24, W, 34):
        gy = 786 + int(20 * math.sin(gx / 130))
        ellipse(gx, gy, 24, 15, GREEN if (gx // 34) % 2 else GREEN_L)
        if (gx // 34) % 3 == 0:
            circle(gx, gy + 8, 8, RED_L, outline=2)
            circle(gx + 16, gy + 14, 6, GOLD, outline=2)
    # cookie tray, front left, still steaming
    ellipse(196, 712, 158, 34, (150, 158, 168), outline=5)
    ellipse(196, 704, 146, 29, (196, 204, 214))
    for cxk, cyk, rk in ((112, 694, 34), (196, 682, 38), (280, 694, 34),
                         (152, 714, 32), (242, 714, 32)):
        cookie(cxk, cyk, rk)
    for sx in (140, 212, 282):                            # steam curls
        pts = [(sx + int(14 * math.sin(t / 9)), 640 - t) for t in range(56)]
        curve(pts, 7, (255, 252, 244))
    # rolling pin resting on a flattened dough round
    ellipse(478, 734, 72, 16, (246, 228, 190), outline=4)
    line(348, 748, 448, 730, 34, INK)
    line(348, 748, 448, 730, 26, (222, 178, 120))
    line(322, 752, 352, 748, 15, WOOD_D)
    line(444, 730, 474, 726, 15, WOOD_D)
    # flour sack with a tiny mouse peeking out (the secret customer)
    poly([(588, 738), (604, 640), (696, 640), (712, 738)], (232, 216, 182),
         outline=5)
    rrect(600, 632, 700, 664, 12, (214, 194, 158), outline=4)  # folded top
    ellipse(650, 640, 42, 13, SNOW, outline=3)
    circle(650, 700, 17, RED_L, outline=3)                # sack seal
    sparkle(650, 700, 11, GOLD)
    circle(716, 690, 26, (150, 150, 162), outline=4)      # mouse head
    circle(696, 664, 14, (150, 150, 162), outline=4)
    circle(736, 664, 14, (150, 150, 162), outline=4)
    circle(696, 664, 7, PINK)
    circle(736, 664, 7, PINK)
    circle(706, 688, 5, INK)
    circle(728, 688, 5, INK)
    circle(717, 702, 6, PINK)
    curve([(742, 712), (782, 726), (806, 714)], 6, PINK)  # mouse tail
    # cake stand with a frosted mini cake, front right (kept narrow so the
    # oven flames stay visible beside it)
    line(912, 738, 912, 700, 13, (150, 158, 168))
    ellipse(912, 742, 46, 11, (150, 158, 168), outline=4)
    ellipse(912, 696, 82, 17, (210, 216, 226), outline=4)
    rrect(856, 632, 968, 694, 13, (150, 84, 48), outline=5)
    for dx in range(-44, 48, 22):                         # frosting drips
        ellipse(912 + dx, 640, 14, 16, SNOW)
    rect(856, 624, 968, 644, SNOW)
    for bx in (882, 912, 942):
        circle(bx, 618, 12, RED_L, outline=3)
        ellipse(bx + 12, 610, 12, 6, GREEN_L)
    # mug of cocoa with marshmallows, in front of the tray
    curve([(300, 680), (334, 692), (300, 716)], 17, INK)
    curve([(300, 680), (330, 692), (300, 716)], 10, RED)
    rrect(236, 664, 304, 732, 14, RED, outline=5)
    ellipse(270, 666, 34, 11, (96, 52, 30))
    circle(254, 662, 11, SNOW, outline=2)
    circle(282, 664, 10, SNOW, outline=2)
    sparkle(270, 700, 13, GOLD)
    # the cat's left paw planted in the flour on the counter slab
    ellipse(304, 738, 34, 19, ORANGE, outline=5)
    for tx in (-18, -6, 6, 18):
        line(304 + tx, 728, 304 + tx, 738, 5, ORANGE_D)
    ellipse(304, 746, 13, 7, PINK)                        # pad in the flour
    # candy canes + a gingerbread figure decorating the counter panels
    for gx in (82, 418, 754):
        curve([(gx, 934), (gx, 864), (gx + 16, 844), (gx + 40, 852),
               (gx + 42, 876)], 19, INK)
        curve([(gx, 934), (gx, 864), (gx + 16, 844), (gx + 40, 852),
               (gx + 42, 876)], 13, SNOW)
        for gy in (872, 898, 922):
            line(gx - 7, gy, gx + 8, gy - 9, 9, RED_L)
    for fx, fy in ((264, 896), (936, 896)):               # floury prints
        ellipse(fx, fy, 17, 13, (240, 226, 200))          # on the panels
        for tx in (-16, -6, 6, 16):
            circle(fx + tx, fy - 19, 6, (240, 226, 200))
    circle(618, 852, 21, (168, 104, 56), outline=4)       # gingerbread head
    line(618, 872, 618, 922, 30, (168, 104, 56))
    line(592, 886, 644, 886, 17, (168, 104, 56))
    line(618, 918, 596, 952, 17, (168, 104, 56))
    line(618, 918, 640, 952, 17, (168, 104, 56))
    circle(610, 848, 4, CREAM)
    circle(626, 848, 4, CREAM)
    circle(618, 892, 6, RED_L)
    circle(618, 910, 6, GREEN_L)


def finish():
    glow(500, 470, 470, (255, 178, 92), 0.20)             # warm centre
    for sx, sy, sr in ((392, 120, 15), (640, 96, 12), (120, 560, 13),
                       (920, 360, 12), (356, 620, 11)):
        sparkle(sx, sy, sr)
    # gentle vignette
    for y in range(H):
        for x in range(0, W, 4):
            d = math.hypot(x - 512, y - 512) / 724
            if d > 0.72:
                a = min(0.34, (d - 0.72) * 0.9)
                for k in range(4):
                    blend(x + k, y, (20, 10, 8), a)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += px[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    room()
    window()
    shelf_and_jars()
    wreath(836, 330, 46)
    oven()
    moon_sign()
    cat()
    counter()
    string_lights()
    finish()
    here = os.path.dirname(os.path.abspath(__file__))
    targets = [os.path.join(here, "entry.png"), "entry.png"]
    if os.path.isdir("/output"):
        targets.append("/output/entry.png")
    seen = set()
    for path in targets:
        real = os.path.realpath(path)
        if real not in seen:
            seen.add(real)
            print(path, write_png(path), "bytes")


if __name__ == "__main__":
    main()
