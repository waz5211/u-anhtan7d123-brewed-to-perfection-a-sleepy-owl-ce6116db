#!/usr/bin/env python3
"""A tiny sleepy owl barista pours a hilariously crooked latte heart.

Pure standard library: the picture is drawn into an RGB pixel buffer with
small shape helpers and encoded as a PNG by hand (zlib + struct).
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


# ---------------------------------------------------------------- helpers
def blend(x, y, color, alpha=255):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if alpha >= 255:
            buf[i], buf[i + 1], buf[i + 2] = color
        elif alpha > 0:
            a = alpha / 255.0
            buf[i] = int(buf[i] * (1 - a) + color[0] * a)
            buf[i + 1] = int(buf[i + 1] * (1 - a) + color[1] * a)
            buf[i + 2] = int(buf[i + 2] * (1 - a) + color[2] * a)


def hline(x0, x1, y, color, alpha=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    if alpha >= 255:
        row = bytes(color) * (x1 - x0 + 1)
        i = (y * W + x0) * 3
        buf[i:i + len(row)] = row
    else:
        for x in range(x0, x1 + 1):
            blend(x, y, color, alpha)


def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(int(y0), int(y1) + 1):
        hline(x0, x1, y, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        hline(cx - dx, cx + dx, y, color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def rot_ellipse(cx, cy, rx, ry, deg, color, alpha=255):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    ext = int(math.hypot(rx, ry)) + 2
    for y in range(int(cy - ext), int(cy + ext) + 1):
        for x in range(int(cx - ext), int(cx + ext) + 1):
            dx, dy = x - cx, y - cy
            u = dx * ca + dy * sa
            v = -dx * sa + dy * ca
            if (u / rx) ** 2 + (v / ry) ** 2 <= 1:
                blend(x, y, color, alpha)


def polygon(points, color, alpha=255):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            hline(xs[i], xs[i + 1], y, color, alpha)


def thick_line(points, r0, r1, color, alpha=255):
    """Polyline drawn as a chain of circles, radius r0 -> r1."""
    # total length for radius interpolation
    segs = []
    total = 0.0
    for i in range(len(points) - 1):
        d = math.hypot(points[i + 1][0] - points[i][0],
                       points[i + 1][1] - points[i][1])
        segs.append(d)
        total += d
    done = 0.0
    for i in range(len(points) - 1):
        (x0, y0), (x1, y1) = points[i], points[i + 1]
        steps = max(2, int(segs[i] / 2))
        for s in range(steps + 1):
            t = s / steps
            frac = (done + segs[i] * t) / total if total else 0
            r = r0 + (r1 - r0) * frac
            circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color, alpha)
        done += segs[i]


def arc(cx, cy, r, a0, a1, width, color, alpha=255, ry=None):
    ry = r if ry is None else ry
    steps = max(8, int(abs(a1 - a0) * r / 3))
    pts = []
    for s in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * s / steps)
        pts.append((cx + r * math.cos(a), cy + ry * math.sin(a)))
    thick_line(pts, width / 2, width / 2, color, alpha)


def rounded_rect(x0, y0, x1, y1, r, color, alpha=255):
    rect(x0 + r, y0, x1 - r, y1, color, alpha)
    rect(x0, y0 + r, x1, y1 - r, color, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color, alpha)


def heart_points(cx, cy, scale, squash, tilt_deg):
    """A deliberately lopsided heart: huge left lobe, shy right lobe,
    leaning over with a drooping, off-centre tip."""
    pts = []
    tilt = math.radians(tilt_deg)
    for i in range(90):
        t = 2 * math.pi * i / 90
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        y = -y
        # lopsided: fatten the left lobe, shrink the right, drag tip left
        if x < 0:
            x *= 1.45
            y = y * 1.08 - 1.2
        else:
            x *= 0.62
            y = y * 0.88 + 1.6
        x += 0.16 * y          # lean
        # rotate
        xr = x * math.cos(tilt) - y * math.sin(tilt)
        yr = x * math.sin(tilt) + y * math.cos(tilt)
        pts.append((cx + xr * scale, cy + yr * scale * squash))
    return pts


# ---------------------------------------------------------------- palette
CREAM_TOP = (253, 240, 214)
CREAM_BOT = (247, 213, 168)
WALL_LINE = (232, 190, 140)
WINDOW = (255, 226, 160)
WINDOW_SKY = (186, 220, 224)
FRAME = (146, 96, 58)
DARK = (74, 47, 32)
OWL = (150, 99, 63)
OWL_DARK = (112, 70, 43)
OWL_LIGHT = (186, 133, 88)
FACE = (250, 231, 199)
BELLY = (243, 219, 180)
APRON = (84, 138, 133)
APRON_DARK = (60, 105, 101)
APRON_LIGHT = (116, 168, 161)
AMBER = (245, 166, 35)
PUPIL = (46, 30, 22)
BEAK = (240, 138, 48)
CHEEK = (244, 160, 140)
WOOD = (166, 108, 64)
WOOD_DARK = (128, 79, 45)
WOOD_TOP = (196, 138, 84)
MUG = (196, 84, 60)
MUG_DARK = (156, 62, 44)
MUG_LIGHT = (222, 116, 88)
COFFEE = (96, 55, 32)
FOAM = (255, 243, 220)
STEEL = (196, 203, 208)
STEEL_DARK = (138, 148, 156)
STEEL_LIGHT = (232, 238, 240)
MILK = (255, 252, 244)
LAMP = (222, 120, 70)
SAGE = (140, 160, 116)


def draw():
    # ---- warm cafe wall, soft vertical gradient
    for y in range(H):
        t = y / H
        c = tuple(int(CREAM_TOP[i] + (CREAM_BOT[i] - CREAM_TOP[i]) * t)
                  for i in range(3))
        hline(0, W - 1, y, c)
    # faint wall panelling
    for x in range(64, W, 128):
        rect(x, 0, x + 3, 800, WALL_LINE, 90)
    rect(0, 742, W - 1, 748, WALL_LINE, 120)

    # ---- arched morning window, upper left behind the owl
    wx, wy = 196, 300
    ellipse(wx, wy - 92, 128, 128, FRAME)          # arch frame
    rect(wx - 128, wy - 92, wx + 128, wy + 210, FRAME)
    ellipse(wx, wy - 92, 110, 110, WINDOW)
    rect(wx - 110, wy - 92, wx + 110, wy + 192, WINDOW)
    ellipse(wx, wy - 92, 110, 110, WINDOW_SKY, 110)
    circle(wx - 48, wy - 130, 34, (255, 214, 110))  # morning sun
    circle(wx - 48, wy - 130, 48, (255, 214, 110), 60)
    ellipse(wx + 42, wy - 60, 52, 20, (255, 250, 238), 200)  # cloud
    ellipse(wx - 30, wy + 40, 66, 22, (255, 250, 238), 170)
    rect(wx - 5, wy - 200, wx + 5, wy + 192, FRAME)          # muntins
    rect(wx - 110, wy - 6, wx + 110, wy + 4, FRAME)
    rect(wx - 140, wy + 206, wx + 140, wy + 224, FRAME)      # sill
    # little plant on the sill
    polygon([(wx + 62, wy + 206), (wx + 104, wy + 206),
             (wx + 96, wy + 168), (wx + 70, wy + 168)], MUG)
    for dx, dy, ang in ((-16, -34, -35), (0, -46, 0), (16, -34, 35)):
        rot_ellipse(wx + 83 + dx, wy + 150 + dy // 2, 11, 30, ang, SAGE)

    # ---- hanging lamp, upper right
    circle(828, 238, 150, (255, 205, 120), 55)     # glow
    circle(828, 238, 96, (255, 215, 140), 60)
    rect(824, 0, 832, 150, DARK)
    polygon([(828, 138), (736, 248), (920, 248)], LAMP)
    polygon([(828, 138), (736, 248), (790, 248)], (236, 148, 96))
    ellipse(828, 250, 92, 17, (255, 226, 160))
    circle(828, 258, 25, (255, 240, 190))

    # ---- small shelf with cups, upper middle-right (kept quiet)
    rect(560, 196, 716, 208, FRAME)
    for i, col in enumerate((APRON, MUG, AMBER)):
        cx = 592 + i * 52
        rounded_rect(cx - 17, 160, cx + 17, 196, 7, col)
        arc(cx + 20, 178, 11, -70, 70, 6, col)

    # ============================================================ OWL
    ox, oy = 372, 548
    # ruffled ear tufts (zig-zag polygons, slightly uneven)
    polygon([(ox - 178, oy - 196), (ox - 226, oy - 322), (ox - 168, oy - 272),
             (ox - 188, oy - 340), (ox - 112, oy - 262), (ox - 128, oy - 310),
             (ox - 66, oy - 238)], OWL_DARK)
    polygon([(ox + 178, oy - 196), (ox + 214, oy - 306), (ox + 160, oy - 262),
             (ox + 176, oy - 326), (ox + 108, oy - 252), (ox + 122, oy - 296),
             (ox + 66, oy - 238)], OWL_DARK)
    # body with soft dark outline
    ellipse(ox, oy + 6, 222, 282, DARK)
    ellipse(ox, oy, 214, 274, OWL)
    ellipse(ox - 58, oy - 96, 150, 190, OWL_LIGHT, 90)   # top light
    # speckled feather flecks on the sides
    for fx, fy in ((-182, -60), (-192, 30), (-176, 120), (184, -40),
                   (192, 52), (176, 140), (-150, -150), (152, -146)):
        arc(ox + fx, oy + fy, 17, 25, 155, 7, OWL_DARK, 150, ry=12)

    # face disc: two overlapping cream lobes
    ellipse(ox, oy - 118, 172, 150, FACE)
    circle(ox - 76, oy - 138, 92, FACE)
    circle(ox + 76, oy - 138, 92, FACE)
    ellipse(ox, oy - 40, 118, 78, FACE)
    # sleepy brow feathers
    arc(ox - 78, oy - 196, 58, 195, 330, 11, OWL_DARK, 220, ry=34)
    arc(ox + 78, oy - 200, 58, 210, 345, 11, OWL_DARK, 220, ry=34)

    # eyes: left half-shut under a heavy lid, right open, glancing at mug
    ex_l, ex_r, ey = ox - 78, ox + 78, oy - 128
    for ex in (ex_l, ex_r):
        circle(ex, ey, 52, DARK)
        circle(ex, ey, 47, AMBER)
        circle(ex, ey, 47, (255, 196, 80), 70)
    # open right eye, pupil low-right toward the mug
    circle(ex_r + 13, ey + 13, 24, PUPIL)
    circle(ex_r + 21, ey + 4, 8, (255, 255, 255))
    circle(ex_r + 4, ey + 22, 4, (255, 255, 255), 200)
    # half-shut left eye: pupil peeking, lid dragged down over most of it
    circle(ex_l + 8, ey + 16, 22, PUPIL)
    circle(ex_l + 15, ey + 9, 6, (255, 255, 255))
    ellipse(ex_l, ey - 34, 56, 40, OWL)                 # heavy eyelid
    ellipse(ex_l, ey - 44, 56, 34, OWL_LIGHT, 120)
    arc(ex_l, ey - 6, 50, 18, 162, 9, DARK, ry=30)      # lid line
    for lx in (-34, -12, 12, 34):                       # droopy lashes
        thick_line([(ex_l + lx, ey + 16), (ex_l + lx - 4, ey + 30)],
                   4, 2, DARK)
    # a smaller lid sag on the open eye too, for drowsiness
    ellipse(ex_r, ey - 52, 54, 22, OWL, 235)

    # beak + cheeks
    polygon([(ox - 24, oy - 74), (ox + 24, oy - 74), (ox, oy - 34)], BEAK)
    polygon([(ox - 24, oy - 74), (ox, oy - 74), (ox, oy - 34)],
             (248, 164, 84))
    ellipse(ox - 128, oy - 58, 34, 20, CHEEK, 150)
    ellipse(ox + 128, oy - 58, 34, 20, CHEEK, 150)

    # sleepy z's drifting up-left
    for zx, zy, s, a in ((168, 158, 16, 150), (126, 112, 22, 190),
                         (76, 62, 29, 230)):
        col = (122, 102, 150)
        thick_line([(zx - s, zy - s), (zx + s, zy - s), (zx - s, zy + s),
                    (zx + s, zy + s)], 6, 6, col, a)

    # ---- apron over the belly
    polygon([(ox - 104, oy + 6), (ox + 104, oy + 6), (ox + 152, oy + 286),
             (ox - 152, oy + 286)], APRON_DARK)
    polygon([(ox - 96, oy + 2), (ox + 96, oy + 2), (ox + 143, oy + 282),
             (ox - 143, oy + 282)], APRON)
    ellipse(ox, oy + 8, 96, 30, APRON)                  # bib top curve
    thick_line([(ox - 88, oy + 4), (ox - 116, oy - 34)], 9, 9, APRON_DARK)
    thick_line([(ox + 88, oy + 4), (ox + 116, oy - 34)], 9, 9, APRON_DARK)
    rect(ox - 140, oy + 128, ox + 140, oy + 146, APRON_DARK)   # waist tie
    circle(ox + 148, oy + 137, 13, APRON_DARK)          # knot
    polygon([(ox + 148, oy + 146), (ox + 178, oy + 196),
             (ox + 150, oy + 202), (ox + 138, oy + 158)], APRON_DARK)
    # pocket with stitched edge and a tiny spoon peeking out
    rounded_rect(ox - 58, oy + 186, ox + 58, oy + 272, 14, APRON_LIGHT)
    rounded_rect(ox - 48, oy + 196, ox + 48, oy + 262, 10, APRON)
    for sx in range(ox - 42, ox + 44, 14):
        rect(sx, oy + 200, sx + 7, oy + 204, FOAM, 200)
    thick_line([(ox + 30, oy + 196), (ox + 44, oy + 152)], 6, 6, STEEL_DARK)
    ellipse(ox + 47, oy + 142, 11, 16, STEEL)
    # a small embroidered heart on the bib (neat one, for contrast)
    polygon(heart_points(ox, oy + 72, 1.15, 1.0, 0), FOAM, 230)

    # left wing resting at the side
    rot_ellipse(ox - 196, oy + 96, 52, 138, 14, OWL_DARK)
    rot_ellipse(ox - 202, oy + 86, 40, 122, 14, OWL)
    for i in range(3):
        arc(ox - 206, oy + 130 + i * 38, 30, 60, 150, 6, OWL_DARK, 170, ry=18)

    # right wing reaching out to hold the pitcher
    thick_line([(ox + 168, oy + 40), (ox + 252, oy + 6), (ox + 292, oy - 34)],
               46, 30, OWL_DARK)
    thick_line([(ox + 164, oy + 34), (ox + 248, oy), (ox + 288, oy - 38)],
               38, 24, OWL)

    # ============================================================ COUNTER
    polygon([(0, 806), (W, 806), (W, H), (0, H)], WOOD)
    polygon([(0, 806), (W, 806), (W, 846), (0, 846)], WOOD_TOP)
    rect(0, 842, W - 1, 850, WOOD_DARK)
    for x in range(40, W, 118):                          # plank seams
        rect(x, 856, x + 4, H - 1, WOOD_DARK, 130)
    for gx, gy, gl in ((120, 916, 150), (420, 962, 190), (760, 922, 170),
                       (250, 992, 130), (880, 986, 120)):
        thick_line([(gx, gy), (gx + gl, gy + 4)], 3, 3, WOOD_DARK, 90)
    ellipse(512, 828, 520, 16, (255, 226, 180), 70)      # counter sheen

    # saucer shadow + saucer under the mug
    ellipse(722, 850, 196, 30, (90, 52, 30), 110)
    ellipse(722, 838, 188, 30, (250, 238, 218))
    ellipse(722, 834, 188, 28, (255, 248, 232))
    ellipse(722, 836, 128, 19, (238, 220, 196))

    # ============================================================ MUG
    mx, my = 722, 712            # mug centre; top rim ~648, base ~838
    arc(mx + 158, my + 6, 74, -78, 78, 34, MUG_DARK, ry=88)   # handle
    arc(mx + 158, my + 6, 74, -78, 78, 24, MUG, ry=88)
    polygon([(mx - 158, my - 58), (mx + 158, my - 58), (mx + 138, my + 104),
             (mx - 138, my + 104)], MUG_DARK)
    polygon([(mx - 150, my - 58), (mx + 150, my - 58), (mx + 131, my + 100),
             (mx - 131, my + 100)], MUG)
    ellipse(mx, my + 100, 131, 26, MUG)                  # rounded base
    polygon([(mx - 150, my - 58), (mx - 92, my - 58), (mx - 80, my + 100),
             (mx - 131, my + 100)], MUG_LIGHT, 130)      # side light
    ellipse(mx, my + 108, 118, 18, MUG_DARK, 160)
    # a cream stripe and dots on the mug
    polygon([(mx - 146, my + 34), (mx + 146, my + 34), (mx + 142, my + 58),
             (mx - 142, my + 58)], FOAM, 235)
    for dx in (-96, -48, 0, 48, 96):
        circle(mx + dx, my + 84, 9, FOAM, 220)
    # rim + coffee surface
    ellipse(mx, my - 58, 158, 46, MUG_DARK)
    ellipse(mx, my - 60, 150, 42, (255, 240, 222))
    ellipse(mx, my - 60, 138, 37, COFFEE)
    ellipse(mx - 34, my - 68, 76, 16, (128, 80, 48), 150)  # coffee sheen

    # ---- THE crooked heart: big, lopsided, leaning, drooping tip
    polygon(heart_points(mx + 4, my - 54, 4.5, 0.52, 20), FOAM)
    # a couple of stray foam blobs trailing from the shy lobe
    circle(mx + 86, my - 72, 11, FOAM)
    circle(mx + 108, my - 64, 7, FOAM)
    circle(mx - 104, my - 48, 8, FOAM, 230)

    # ============================================================ PITCHER
    # tilted steel pitcher, spout low-left over the mug, wing gripping it
    px, py = 612, 540
    arc(px + 62, py - 26, 40, -95, 85, 15, STEEL_DARK, ry=48)  # handle
    polygon([(px - 66, py - 62), (px + 58, py - 84), (px + 74, py + 44),
             (px + 30, py + 78), (px - 44, py + 70), (px - 78, py + 6)],
            STEEL_DARK)
    polygon([(px - 58, py - 58), (px + 52, py - 79), (px + 66, py + 40),
             (px + 26, py + 70), (px - 38, py + 62), (px - 68, py + 4)],
            STEEL)
    polygon([(px - 58, py - 58), (px - 20, py - 64), (px - 8, py + 66),
             (px - 38, py + 62), (px - 68, py + 4)], STEEL_LIGHT, 150)
    # spout lip pointing down toward the mug
    polygon([(px - 58, py - 58), (px - 104, py - 22), (px - 70, py + 8),
             (px - 62, py - 30)], STEEL_DARK)
    polygon([(px - 58, py - 54), (px - 96, py - 24), (px - 68, py + 2)],
            STEEL_LIGHT)
    # milk surface inside the tilted mouth
    rot_ellipse(px - 2, py - 66, 56, 15, -10, MILK)
    rot_ellipse(px - 2, py - 66, 56, 15, -10, STEEL_DARK, 0)
    # wing-tip feathers wrapped over the handle
    for i, (fx, fy) in enumerate(((58, -58), (74, -34), (78, -8))):
        rot_ellipse(px + fx, py + fy, 12, 27, 24, OWL if i else OWL_DARK)
    circle(px + 44, py - 66, 20, OWL)

    # ---- milk stream: a wobbly white arc from spout to coffee
    stream = []
    for i in range(21):
        t = i / 20
        x = (px - 92) + (mx - 52 - (px - 92)) * t + 26 * math.sin(t * math.pi)
        y = (py - 16) + (my - 66 - (py - 16)) * t * t
        stream.append((x, y))
    thick_line(stream, 7, 10, (226, 214, 198))
    thick_line(stream, 5, 7, MILK)
    circle(mx - 52, my - 62, 13, MILK)                   # splash blob
    circle(mx - 30, my - 72, 6, MILK)

    # ---- steam curls rising off the mug
    for sx, phase in ((mx + 66, 0.0), (mx + 118, 1.6)):
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((sx + 20 * math.sin(phase + t * 5.2),
                        my - 96 - t * 150))
        thick_line(pts, 9, 5, (255, 255, 255), 130)

    # soft vignette corners
    for cx, cy in ((0, 0), (W, 0), (0, H), (W, H)):
        circle(cx, cy, 300, (120, 70, 40), 26)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)                                    # filter: none
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png")
    except OSError:
        write_png(os.path.join(os.getcwd(), "entry.png"))


if __name__ == "__main__":
    main()
