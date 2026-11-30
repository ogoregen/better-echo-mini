"""Mono theme for the Echo Mini: renders replacement images for the Midnight Black slot.

Usage: theme.py STOCK_DUMP_DIR OUT_DIR
Writes OUT_DIR/NNNN.png for every image it replaces.
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import icons  # noqa: E402
import pixeltext  # noqa: E402
import reelpatch  # noqa: E402

SS = 4
W, H = 320, 170

WHITE, LIGHT, MID, DIM, FAINT = 255, 200, 120, 70, 38
# accent red; kept off pure (255,0,0), which the firmware treats as transparent in dialogs
RED = (228, 38, 38)
SEL_FILL = (40, 40, 40)      # selection (lists, Yes/No): a neutral grey in RGB565 (32 read too dim)
STOCK_SEL = (57, 56, 57)     # stock selection-bar grey: icons with this background sit on the bar
RED_VARIANTS = set(range(429, 435)) | set(range(482, 492))   # selected-row icons, red in this theme

# The player's body is the cassette shell: a cassette scaled to the 80 mm body is 0.79x, i.e.
# 5.6 px per cassette-mm on this 7.17 px/mm screen. 5.0 is used: the largest scale at which a hub
# and its rim (58 px) fit the firmware's 60 px reel strip. On the player the hub line sits at
# y 109, where it falls on the device (screen 7.5 mm below the body's top edge).
# Sources: Maxell-based CAD shell (printables.com/model/176745), DIN drive-hole figures quoted in
# US4541587, replacement hub (printables.com/model/523076), body size (hifiverse.io).
MM = 5.0                     # px per cassette-mm
HUB_SPACING = 42.45
HUB_R = 11.0                 # tape core (22 mm hub)
BORE_R = 5.3                 # drive bore, tooth roots
TOOTH_TIP_R = 3.95           # DIN tooth-tip circle 7.8-8.0
TOOTH_W = 1.5
HUB_HOLE_R = 5.5             # opening in the shell face
WINDOW_MM = (21.2, 12.0)
TAPE_AREA = 87.5e3 * 0.016  # C60: 87.5 m of 16 um tape, cross-section in mm^2


def pack_r(frac):
    """Radius (mm) of a pack holding `frac` of the tape on a 22 mm hub."""
    return math.sqrt(HUB_R ** 2 + frac * TAPE_AREA / math.pi)


# Midnight Black's player draws two layers (reelpatch.py): the 12 stock-style hub frames, then
# one of TAPE_STATES window images picked from song progress. The window images live in
# Cherry Blossom's reel/volume slots, shrunk to TAPE_BOX. Other screens show mid-song packs.
TAPE_SLOTS = reelpatch.tape_slots()      # 50 positions, in order (reelpatch.py)
HUB_SLOTS = range(514, 526)       # 12 hub tiles, 5 deg apart, at the stock redraw rate
HUB_TILE = 56                     # only a 56x56 box per hub changes between frames: reelpatch.py draws
HUB_TILE_X = (26, 238)            # one tile at each hub (x 26 and 238, y 81) instead of a 320x60 strip
TAPE_STATES = len(TAPE_SLOTS)
PLAYER_HUB_Y = 109           # player reel strip y 79-139 (reelpatch.py moves it from y 55)
# status-bar images shrunk to 1x1 (EQ badge and filter label, every theme)
STATUS_RETARGET = set(range(504, 512)) | set(range(574, 579)) | {395, 396, 536, 537, 512, 513, 562, 538, 539, 453}   # + play/pause, SD, knob
REEL_Y = 84.5                # other screens: fixed by their reel strips (y 54-116)
# hub centres on whole pixels (true spacing would give 53.875 / 266.125), so both hubs render
# identically and one tile image serves both
REEL_L, REEL_R = round(160 - HUB_SPACING * MM / 2), round(160 + HUB_SPACING * MM / 2)


def centred(w_mm, h_mm, hub_y=REEL_Y):
    return (160 - w_mm * MM / 2, hub_y - h_mm * MM / 2, 160 + w_mm * MM / 2, hub_y + h_mm * MM / 2)


WINDOW = centred(*WINDOW_MM)
TAPE_BOX = tuple(round(v) for v in centred(*WINDOW_MM, PLAYER_HUB_Y))   # tape-window overlay
BLOCK = range(380, 693)          # Midnight Black slot
DIALOG_KEYED = (387, 388, 391, 455)


# ---------- drawing on a supersampled grayscale canvas ----------

def col(v):
    return None if v is None else (v, v, v) if isinstance(v, (int, np.integer)) else tuple(v)


class Canvas:
    def __init__(self, w=W, h=H, bg=0):
        self.w, self.h = w, h
        self.im = Image.new('RGB', (w * SS, h * SS), col(bg))
        self.d = ImageDraw.Draw(self.im)
        self.texts = []

    @staticmethod
    def s(v):
        return v * SS

    def line(self, pts, fill=WHITE, w=1.0):
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=col(fill), width=max(1, round(w * SS)), joint='curve')

    def circle(self, cx, cy, r, outline=None, fill=None, w=1.0):
        box = [(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS]
        self.d.ellipse(box, fill=col(fill), outline=col(outline), width=max(1, round(w * SS)) if outline is not None else 0)

    def rrect(self, x0, y0, x1, y1, r, outline=None, fill=None, w=1.0):
        self.d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], radius=r * SS, fill=col(fill),
                                 outline=col(outline), width=max(1, round(w * SS)) if outline is not None else 0)

    def crisp_rrect(self, x0, y0, x1, y1, r, outline=WHITE, fill=None):
        """1 px outline exactly on pixel columns x0..x1-1 and rows y0..y1-1 (integers)."""
        self.d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], radius=r * SS,
                                 fill=col(fill), outline=col(outline), width=SS)

    def poly(self, pts, fill=WHITE):
        self.d.polygon([(x * SS, y * SS) for x, y in pts], fill=col(fill))

    def arc(self, cx, cy, r, a0, a1, fill=WHITE, w=1.0):
        box = [(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS]
        self.d.arc(box, a0, a1, fill=col(fill), width=max(1, round(w * SS)))

    def text(self, cx, cy, s, size=12, fill=WHITE):
        """Ark Pixel text (the firmware's font), stamped after the shapes are downsampled."""
        self.texts.append((cx, cy, s, size, fill))

    def done(self):
        im = self.im.resize((self.w, self.h), Image.BOX)       # exact area average: aligned lines stay 1 px
        if not self.texts:
            return im
        a = np.asarray(im).copy()
        for cx, cy, s, size, fill in self.texts:
            pixeltext.stamp(a, s, size, cx, cy, col(fill))
        return Image.fromarray(a)


# ---------- icons (line style, centred on cx,cy, nominal size s) ----------

def icon(c, kind, cx, cy, s, fill=WHITE, bg=0):
    k = s / 16.0
    sw = max(1.1, 1.35 * k)
    P = lambda x, y: (cx + x * k, cy + y * k)
    if kind == 'folder':
        c.poly([P(-7, -5), P(-2.5, -5), P(-1, -3), P(7, -3), P(7, 6), P(-7, 6)], fill=fill)
        c.poly([P(-7 + 1.4, -3.6 + 1.6), P(7 - 1.4, -3.6 + 1.6), P(7 - 1.4, 6 - 1.4), P(-7 + 1.4, 6 - 1.4)], fill=bg)
    elif kind == 'playlist':
        for i, L in enumerate((14, 14, 8)):
            y = -5 + i * 4.5
            c.line([P(-7, y), P(-7 + L, y)], fill, sw)
        note(c, *P(4.5, 4.5), 6 * k, fill, bg)
    elif kind == 'note':
        # two beamed notes
        c.circle(*P(-4, 4.5), 2.6 * k, fill=fill)
        c.circle(*P(4, 3), 2.6 * k, fill=fill)
        c.line([P(-1.6, 4.5), P(-1.6, -5)], fill, sw)
        c.line([P(6.4, 3), P(6.4, -6.5)], fill, sw)
        c.poly([P(-1.6 - sw / 2 / k, -5), P(6.4 + sw / 2 / k, -6.5 - 0.1), P(6.4 + sw / 2 / k, -3.6), P(-1.6 - sw / 2 / k, -2.1)], fill=fill)
    elif kind == 'playset':
        c.circle(*P(-1.5, -0.5), 6.5 * k, outline=fill, w=sw)
        c.poly([P(-3.6, -3.8), P(-3.6, 2.8), P(2.2, -0.5)], fill=fill)
        c.circle(*P(5.2, 5), 3.8 * k, fill=bg)
        gear(c, *P(5.2, 5), 3.2 * k, fill, bg, teeth=6)
    elif kind == 'gear':
        gear(c, cx, cy, 7 * k, fill, bg, teeth=8)
    elif kind == 'person':
        c.circle(*P(0, -3.5), 3.2 * k, outline=fill, w=sw)
        c.arc(*P(0, 7.5), 6.5 * k, 180, 360, fill, sw)
    elif kind == 'disc':
        c.circle(cx, cy, 6.8 * k, outline=fill, w=sw)
        c.circle(cx, cy, 1.8 * k, fill=fill)
        c.arc(cx, cy, 4.3 * k, 200, 250, fill, max(1, sw * .8))
    elif kind == 'bars':
        for i, hgt in enumerate((7, 12, 5, 10)):
            x = -5.4 + i * 3.6
            c.rrect(*P(x - 1, 6 - hgt), *P(x + 1, 6), 0.4 * k, fill=fill)
    elif kind == 'monitor':
        c.rrect(*P(-7, -6), *P(7, 3.5), 1 * k, outline=fill, w=sw)
        c.line([P(0, 3.5), P(0, 6.5)], fill, sw)
        c.line([P(-3.5, 6.5), P(3.5, 6.5)], fill, sw)
    elif kind == 'speaker':
        c.poly([P(-6, -2), P(-3, -2), P(1, -5.5), P(1, 5.5), P(-3, 2), P(-6, 2)], fill=fill)
        c.arc(*P(1, 0), 3.5 * k, -50, 50, fill, sw)
        c.arc(*P(1, 0), 6.5 * k, -50, 50, fill, sw)
    else:
        raise ValueError(kind)


def note(c, x, y, s, fill, bg):
    k = s / 6
    c.circle(x - 1.2 * k, y + 1.6 * k, 1.5 * k, fill=fill)
    c.line([(x + 0.2 * k, y + 1.6 * k), (x + 0.2 * k, y - 3.8 * k)], fill, max(1, 1.0 * k))
    c.line([(x + 0.2 * k, y - 3.8 * k), (x + 2.4 * k, y - 2.6 * k)], fill, max(1, 1.0 * k))


def gear(c, cx, cy, r, fill, bg, teeth=8):
    pts = []
    n = teeth * 4
    for i in range(n):
        a = 2 * math.pi * (i - 0.5) / n          # teeth centred on the axes: symmetric, not crooked
        rr = r if (i % 4) in (0, 1) else r * 0.74
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    c.poly(pts, fill=fill)
    c.circle(cx, cy, r * 0.56, fill=bg)
    c.circle(cx, cy, r * 0.56, outline=fill, w=max(1, r * 0.12))
    c.circle(cx, cy, r * 0.22, fill=fill)
    c.circle(cx, cy, r * 0.22 - max(.6, r * .1), fill=bg)


# ---------- the cassette ----------

def pack(c, cx, cy, frac):
    pr, hr = pack_r(frac) * MM, HUB_R * MM
    c.circle(cx, cy, pr, fill=30)                # a solid mass of tape; finer rings would alias
    # winding rings 3 px apart: finer ones alias on the pixel grid into ghost arcs that curve
    # the wrong way, so the spools seem centred on the window instead of their reels
    for rr in np.arange(hr + 1.2, pr - 0.6, 3.0):
        c.circle(cx, cy, rr, outline=FAINT + 22, w=1.0)
    c.circle(cx, cy, pr, outline=MID, w=0.9)
    c.circle(cx, cy, hr, fill=0, outline=DIM, w=0.9)


def hub(c, cx, cy, t, color=RED):
    """Toothed drive bore seen through the shell's hub hole. t in [0,1): phase of one loop;
    6-fold, so a sixth of a turn per loop (stock: 5deg/frame), counter-clockwise as on a deck."""
    c.circle(cx, cy, HUB_HOLE_R * MM + 1.2, fill=0, outline=WHITE, w=1.1)   # fixed rim, like the window's
    br, tr, hw = BORE_R * MM, TOOTH_TIP_R * MM, TOOTH_W * MM / 2
    c.circle(cx, cy, br, outline=color, w=1.1)
    for j in range(6):
        a = math.radians(-(t * 60) + j * 60)
        ca, sa = math.cos(a), math.sin(a)
        px, py = -sa, ca
        r0 = br + 0.4
        c.poly([(cx + ca * r0 + px * hw * 1.15, cy + sa * r0 + py * hw * 1.15),
                (cx + ca * r0 - px * hw * 1.15, cy + sa * r0 - py * hw * 1.15),
                (cx + ca * tr - px * hw * .85, cy + sa * tr - py * hw * .85),
                (cx + ca * tr + px * hw * .85, cy + sa * tr + py * hw * .85)], fill=color)


def cassette(t=0.0, *, played=0.5, window='tape', usb_tabs=None, hub_color=RED,
             hub_y=REEL_Y, reels=True, show_packs=True):
    c = Canvas()

    if reels:
        # the window and the two hub holes carry the cassette; no label-opening outline
        wx0, wy0, wx1, wy1 = (round(v) for v in centred(*WINDOW_MM, hub_y))
        packs = Canvas()
        pack(packs, REEL_L, hub_y, 1 - played)     # supply
        pack(packs, REEL_R, hub_y, played)         # take-up
        mask = Image.new('L', c.im.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([c.s(wx0 + 1), c.s(wy0 + 1), c.s(wx1 - 1) - 1, c.s(wy1 - 1) - 1],
                                               radius=c.s(1.2 * MM - 1), fill=255)
        if show_packs:
            c.im.paste(packs.im, (0, 0), mask)
        c.crisp_rrect(wx0, wy0, wx1, wy1, 1.2 * MM, outline=WHITE)
        hub(c, REEL_L, hub_y, t, hub_color)
        hub(c, REEL_R, hub_y, t, hub_color)
        if window == 'text':
            c.crisp_rrect(126, round(hub_y - 9.5), 194, round(hub_y + 9.5), 4, outline=DIM, fill=0)
    if usb_tabs is not None:
        # above the reels, in the player's title band, clear of the animated reel strip
        ty0 = 36 if hub_y == PLAYER_HUB_Y else 124
        for i, (label_, x0, x1) in enumerate((('USB DATA', 58, 156), ('USB DAC', 164, 262))):
            if i == usb_tabs:            # selection as everywhere else: the flat grey, white text
                c.crisp_rrect(x0, ty0, x1, ty0 + 23, 5, outline=SEL_FILL, fill=SEL_FILL)
            c.text((x0 + x1) / 2, ty0 + 11.5, label_, 12, WHITE)
    return c


def big_icon(a, kind, cx, cy, size):
    """A drawn icon (icon()) at full resolution, anti-aliased, white on the black window.
    (Snapped to 1-bit or upscaled from 11 px pixel art, these big icons looked worse.)"""
    n = int(size * 2)
    c = Canvas(n, n)
    icon(c, kind, n / 2, n / 2, size, WHITE, 0)
    v = np.asarray(c.done().convert('L'))
    y0, x0 = int(round(cy - n / 2)), int(round(cx - n / 2))
    region = a[y0:y0 + n, x0:x0 + n]
    region[:] = np.maximum(region, v[..., None])


def menu_page(tab):
    """Main menu: the cassette where the player has it, and only the current section's icon, in
    the window. Each page turns the hubs a step (12 deg), so scrolling turns the reels."""
    # page order is Music Playback (tab 2), Music Settings, System Settings, File Browser, Media
    # Library; Music Playback sits at the boot animation's final angle (0)
    c = cassette(((tab - 2) % 5) / 5, hub_y=PLAYER_HUB_Y, show_packs=False)
    a = np.asarray(c.done().convert('RGB')).copy()
    # the page name in Ark 16 (bigger than the firmware's 16 px slot can draw; its label is blacked
    # out: layoutpatch.MENU). 2x Ark 12 was tried: its 2 px strokes outweighed the 1 px artwork.
    # centred between the status bar and the cassette (y 20-79). FiiO's English strings.
    names = ['File Browser', 'Media Library', 'Music Playback', 'Music Settings', 'System Settings']
    pixeltext.stamp(a, names[tab], 16, 160, 49.5, 255)
    kinds = ['folder', 'playlist', 'note', 'playset', 'gear']
    big_icon(a, kinds[tab], 160, PLAYER_HUB_Y, 30)
    # position in the loop: five 5 px dots under the cassette, the current one red
    cur = [2, 3, 4, 0, 1].index(tab)
    for k in range(5):
        x0, y0 = 158 + (k - 2) * 12, 150
        ring = np.array([[c == '#' for c in r] for r in ('.###.', '#...#', '#...#', '#...#', '.###.')])
        disc = np.array([[c == '#' for c in r] for r in ('.###.', '#####', '#####', '#####', '.###.')])
        a[y0:y0 + 5, x0:x0 + 5][disc if k == cur else ring] = RED if k == cur else (MID,) * 3
    return Image.fromarray(a)


def lum(a):
    return a[..., 0] * .299 + a[..., 1] * .587 + a[..., 2] * .114


def border_mode(a):
    b = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    vals, counts = np.unique(b.reshape(-1, 3), axis=0, return_counts=True)
    return vals[counts.argmax()]


def mono(img, ref=None):
    """Map stock art to white-on-black by colour distance from its own background."""
    a = np.asarray(img.convert('RGB')).astype(np.float32)
    if ref is None:
        ref = border_mode(a)
    ref = np.asarray(ref, np.float32)
    flat = np.abs(a - a.reshape(-1, 3)[0]).max() < 6
    if flat:                         # a solid swatch: keep its brightness
        v = lum(a) / 255.0
    else:
        d = np.sqrt(((a - ref) ** 2).sum(-1))
        v = np.clip(d / 260.0, 0, 1) ** 0.8
    return Image.fromarray(np.round(v * 255).astype(np.uint8), 'L')


def status_bar(stock_bg):
    """Status strip (rows 0-19): black, with the speaker stock bakes in redrawn as the settings
    volume icon (icons.py), centred where stock's sat (x 8-20, y 5-14). Strips without one stay empty."""
    a = np.asarray(stock_bg.convert('L'))[:20]
    out = np.zeros((20, W), np.uint8)
    if (a[:, :40] > 150).any():
        art = np.array([[c == '#' for c in row] for row in icons.ART['volume']])
        out[5:5 + art.shape[0], 9:9 + art.shape[1]][art] = WHITE
    return Image.fromarray(out)


def boot_frames(n=42):
    """Like a deck powering on: the label face fades in with grey hubs, the hubs light red,
    then they spin up and settle on the music page's angle (two sixth-turns = 0 degrees)."""
    def face(t, hub_color):
        return np.asarray(cassette(t, window='tape', hub_color=hub_color, hub_y=PLAYER_HUB_Y,
                                   show_packs=False).done()).astype(np.float32)   # as the menu it hands over to

    grey = (MID, MID, MID)
    still = face(0, grey)
    frames = [np.zeros((H, W, 3), np.float32)] * 2                    # the two logo slots
    fade = range(12)
    frames += [still * ((k + 1) / len(fade)) ** 1.5 for k in fade]
    light = range(6)
    for k in light:
        u = (k + 1) / len(light)
        hc = tuple(round(g + (r - g) * u) for g, r in zip(grey, RED))
        frames.append(face(0, hc))
    spin = n - len(frames)
    for k in range(spin):
        u = (k + 1) / spin
        frames.append(face(2 * (3 * u * u - 2 * u ** 3), RED))         # smoothstep over 120 degrees
    return [Image.fromarray(np.clip(f, 0, 255).astype(np.uint8)) for f in frames]


def battery_screen(level):
    c = Canvas()
    x0, y0, x1, y1 = 112, 64, 200, 106
    c.rrect(x0, y0, x1, y1, 6, outline=WHITE, w=1.6)
    c.rrect(x1 + 2, 78, x1 + 7, 92, 1.5, fill=WHITE)
    for i in range(4):
        bx = x0 + 6 + i * 20.5
        if i < level:
            c.rrect(bx, y0 + 6, bx + 16.5, y1 - 6, 2, fill=WHITE)
        else:
            c.rrect(bx, y0 + 6, bx + 16.5, y1 - 6, 2, outline=FAINT, w=0.9)
    return c.done()


def poweroff_screen():
    """The boot in reverse: hubs back to grey, face fading."""
    c = cassette(0, window='tape', hub_color=(MID, MID, MID), hub_y=PLAYER_HUB_Y, show_packs=False)
    a = (np.asarray(c.done()).astype(np.float32) * 0.6).astype(np.uint8)
    return Image.fromarray(a)


def vinyl_bg():
    """Album-art player layout (the album-art display setting). The art (136x127 at 17,22)
    covers the left, so the background is just a fine frame around it."""
    c = Canvas()
    c.crisp_rrect(15, 20, 155, 151, 3, outline=DIM)
    return c.done()


def art_placeholder():
    """Shown in the art area when a track has none: a dim note, nothing else."""
    c = Canvas(136, 127)
    icon(c, 'note', 68, 63.5, 28, DIM, 0)
    return c.done()


def dialog(w, h, stock):
    c = Canvas(w, h)
    c.crisp_rrect(0, 0, w, h, 4, outline=WHITE, fill=0)
    return c.done()


def lowpower(stock):
    c = Canvas(240, 100)
    c.crisp_rrect(0, 0, 240, 100, 4, outline=WHITE, fill=0)
    x0, y0 = 99, 40
    c.rrect(x0, y0, x0 + 38, y0 + 20, 3, outline=WHITE, w=1.3)
    c.rrect(x0 + 39.5, y0 + 6, x0 + 42.5, y0 + 14, 1, fill=WHITE)
    c.rrect(x0 + 3.5, y0 + 3.5, x0 + 8.5, y0 + 16.5, 1, fill=RED)
    return c.done()


def buttons(selected):
    """Yes/No pair: the selected button gets the list selection fill, the other nothing."""
    c = Canvas(188, 28)
    x0, x1 = ((31, 80), (108, 157))[selected]
    c.crisp_rrect(x0, 1, x1, 27, 5, outline=SEL_FILL, fill=SEL_FILL)
    return c.done()


def select_bar(w, h):
    """Solid bar: icons drawn over it carry the same fill, so their exact offset doesn't matter."""
    c = Canvas(w, h)
    c.crisp_rrect(0, 0, w, h, min(3, h / 2), outline=SEL_FILL, fill=SEL_FILL)
    return c.done()


def time_box(stock):
    """Clock-setting screen: stock box layout, mono, with the stock labels kept."""
    a = np.asarray(stock.convert('RGB')).astype(int)
    box = (np.abs(a - a[40, 100]).sum(-1) < 12)   # inside the first box
    c = Canvas()
    ys, xs = np.where(box)
    # boxes are on a 3x2 grid; find their extents from runs
    def runs(v):
        idx = np.where(v)[0]
        out, s = [], idx[0]
        for p, q in zip(idx, idx[1:]):
            if q != p + 1:
                out.append((s, p)); s = q
        out.append((s, idx[-1]))
        return out
    cols = runs(box.any(0))
    rows = runs(box.any(1))
    for (y0, y1) in rows:
        for (x0, x1) in cols:
            c.crisp_rrect(x0, y0, x1 + 1, y1 + 1, 3, outline=MID)
    labels = (('YY', 'MM', 'DD'), ('HH', 'MM', 'SS'))
    for r, (y0, y1) in enumerate(rows):
        for k, (x0, x1) in enumerate(cols):
            c.text((x0 + x1) / 2 + .5, y1 + 11, labels[r][k], 12, LIGHT)
    return c.done(), rows, cols


def time_box_sel(n=40):
    c = Canvas(n, n)
    c.crisp_rrect(0, 0, n, n, 4, outline=WHITE)
    c.crisp_rrect(1, 1, n - 1, n - 1, 3, outline=WHITE)
    return c.done()


def usb_bg(stock):
    a = np.zeros((H, W, 3), np.uint8)
    big_icon(a, 'monitor', 160, 88, 34)
    return Image.fromarray(a)


def rebacked(a, new_bg, tol=90):
    """Swap an icon's outside background for new_bg: flood-fill from the corners over pixels
    close to the corner colour, so closed shapes (badge frames, heart outlines) keep their
    insides."""
    a = a.astype(int).copy()
    h, w = a.shape[:2]
    bg = a[0, 0].copy()
    near = np.abs(a - bg).sum(-1) < tol
    seen = np.zeros((h, w), bool)
    stack = [(y, x) for y, x in ((0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1)) if near[y, x]]
    while stack:
        y, x = stack.pop()
        if seen[y, x]:
            continue
        seen[y, x] = True
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < h and 0 <= xx < w and near[yy, xx] and not seen[yy, xx]:
                stack.append((yy, xx))
    a[seen] = new_bg
    return Image.fromarray(a.astype(np.uint8))


def tint(img, rgb=RED):
    """White-on-black art -> the same shape in `rgb`."""
    m = np.asarray(img.convert('L')).astype(np.float32)[..., None] / 255.0
    return Image.fromarray(np.round(m * np.asarray(rgb, np.float32)).astype(np.uint8), 'RGB')


def strip_disc(img):
    """Stock list/settings icons sit on a shaded grey disc; keep only the bright glyph."""
    v = np.asarray(img).astype(np.float32)
    mid = ((v > 45) & (v < 160)).mean()
    bright = (v > 200).mean()
    if not (mid > 0.35 and 0.03 < bright < 0.35):
        return img
    out = np.clip((v - 150) / 105, 0, 1) * 255
    return Image.fromarray(np.round(out).astype(np.uint8))


def battery_icon(level, charging=False):
    """20x12 status-bar battery as pixel art, `level` 0-4 bars."""
    a = np.zeros((12, 20), np.uint8)
    box(a, 0, 1, 16, 10, WHITE)                  # body, clipped corners
    a[4:8, 17:19] = WHITE                        # terminal
    bars = np.zeros_like(a, bool)
    for i in range(level):
        bars[3:9, 3 + i * 3:5 + i * 3] = True    # bars 2 px wide, 1 px apart
    a[bars] = WHITE
    if charging and level == 0:                  # small bolt
        for y, xs in ((3, (8, 9)), (4, (7, 8)), (5, (6, 7, 8, 9, 10)), (6, (8, 9)), (7, (7, 8)), (8, (7,))):
            a[y, list(xs)] = WHITE
    if charging and level:                       # charging: the bars are red (live)
        rgb = np.repeat(a[..., None], 3, -1)
        rgb[bars] = RED
        return Image.fromarray(rgb)
    return Image.fromarray(a)


# ---------- pixel fonts for badge text (crisp: every pixel fully on or off) ----------

F3 = {  # 3x5 (N and Q are 4 wide)
    'A': ['.#.', '#.#', '###', '#.#', '#.#'], 'B': ['##.', '#.#', '##.', '#.#', '##.'],
    'C': ['.##', '#..', '#..', '#..', '.##'], 'D': ['##.', '#.#', '#.#', '#.#', '##.'],
    'E': ['###', '#..', '##.', '#..', '###'], 'H': ['#.#', '#.#', '###', '#.#', '#.#'],
    'I': ['#', '#', '#', '#', '#'], 'J': ['..#', '..#', '..#', '#.#', '.#.'],
    'N': ['#..#', '##.#', '#.##', '#..#', '#..#'], 'O': ['.#.', '#.#', '#.#', '#.#', '.#.'],
    'P': ['##.', '#.#', '##.', '#..', '#..'], 'Q': ['.##.', '#..#', '#..#', '#.##', '.###'],
    'R': ['##.', '#.#', '##.', '#.#', '#.#'], 'S': ['.##', '#..', '.#.', '..#', '##.'],
    'T': ['###', '.#.', '.#.', '.#.', '.#.'], 'U': ['#.#', '#.#', '#.#', '#.#', '###'],
    'Z': ['###', '..#', '.#.', '#..', '###'],
}
def text_width(s, font, gap=1):
    return sum(len(font[ch][0]) for ch in s) + gap * (len(s) - 1)


def pixel_text(a, s, font, x, y, v, gap=1):
    for ch in s:
        g = font[ch]
        for r, row in enumerate(g):
            for k, px in enumerate(row):
                if px == '#':
                    a[y + r, x + k] = v
        x += len(g[0]) + gap


def box(a, x0, y0, x1, y1, v, fill=None):
    """1px box with clipped corners (reads as rounded at this size)."""
    if fill is not None:
        a[y0:y1 + 1, x0:x1 + 1] = fill
    a[y0, x0 + 1:x1] = v
    a[y1, x0 + 1:x1] = v
    a[y0 + 1:y1, x0] = v
    a[y0 + 1:y1, x1] = v
    if fill is not None:
        for yy, xx in ((y0, x0), (y0, x1), (y1, x0), (y1, x1)):
            a[yy, xx] = 0


def quality_badge(w, h, label, solid):
    a = np.zeros((h, w), np.uint8)
    tw = text_width(label, F3)
    tx, ty = (w - tw) // 2, (h - 5) // 2
    if solid:
        box(a, 0, 0, w - 1, h - 1, WHITE, fill=WHITE)
        pixel_text(a, label, F3, tx, ty, 0)
    else:
        box(a, 0, 0, w - 1, h - 1, WHITE)
        pixel_text(a, label, F3, tx, ty, WHITE)
    return Image.fromarray(a)


# ---------- play-mode icons (status bar slot at x 267) ----------
# The player draws these with a black-is-transparent blit, and shuffle/A-B land on top of the
# loop icon. A backing of the darkest non-zero colour keeps each one opaque, so nothing shows
# through; on the black bar it reads as black.
NEAR_BLACK = 4                                   # RGB565 0x0020

LOOP = ['..........#....',    # 15x13; arrowheads leave the corners open
        '..........##...',
        '.############..',
        '#.........##...',
        '#.........#...#',
        '#.............#',
        '#.............#',
        '#.............#',
        '#...#.........#',
        '...##.........#',
        '..############.',
        '...##..........',
        '....#..........']
LOOP_OPEN = ['..........#....',     # loop once: the arrow leaves, nothing comes back
             '..........##...',
             '.############..',
             '#.........##...',
             '#.........#....',
             '#..............',
             '#..............',
             '#..............',
             '#..............',
             '#..............',
             '.########......']
ORDER = ['..........#..',     # 13x11: two arrows, sequential play
         '..........##.',
         '#############',
         '..........##.',
         '..........#..',
         '.............',
         '..........#..',
         '..........##.',
         '#############',
         '..........##.',
         '..........#..']
SHUFFLE = ['...........#...',    # 15x11: the paths cross left of centre, clear of the heads
           '...........##..',
           '###.....######.',
           '...#...#...##..',
           '....#.#....#...',
           '.....#.........',
           '....#.#....#...',
           '...#...#...##..',
           '###.....######.',
           '...........##..',
           '...........#...']
ONE = ['.#.', '##.', '.#.', '.#.', '###']


def stamp(a, rows, x, y, v=WHITE):
    for r, row in enumerate(rows):
        for k, px in enumerate(row):
            if px == '#':
                a[y + r, x + k] = v


def mode_icon(size, rows, y, glyph=None, x=0):
    a = np.full(size[::-1], NEAR_BLACK, np.uint8)
    stamp(a, rows, x, y)
    if glyph:
        stamp(a, glyph, 6, y + 4)
    return Image.fromarray(a)


def ab_icon(state):
    """16x13 A-B badge in the quality badge's style: 0 waiting, 1 A set, 2 looping A-B."""
    a = np.full((13, 16), NEAR_BLACK, np.uint8)
    lit = [WHITE if state >= 1 else MID, WHITE if state >= 2 else MID]
    ink = NEAR_BLACK if state == 2 else None          # pure black would be see-through
    box(a, 0, 1, 14, 11, WHITE, fill=WHITE if state == 2 else NEAR_BLACK)
    for yy, xx in ((1, 0), (1, 14), (11, 0), (11, 14)):
        a[yy, xx] = NEAR_BLACK
    pixel_text(a, 'A', F3, 2, 4, lit[0] if ink is None else ink)
    a[6, 6:9] = lit[0] if ink is None else ink
    pixel_text(a, 'B', F3, 10, 4, lit[1] if ink is None else ink)
    return Image.fromarray(a)


# ---------- settings controls, pixel by pixel ----------

RING = ['....####....',
        '..##....##..',
        '.#........#.',
        '.#........#.',
        '#..........#',
        '#..........#',
        '#..........#',
        '#..........#',
        '.#........#.',
        '.#........#.',
        '..##....##..',
        '....####....']
DOT = ['.####.', '######', '######', '######', '######', '.####.']
PAGE = ['#######....',            # file icon: page with a folded corner
        '#.....##...',
        '#.....#.#..',
        '#.....#..#.',
        '#.....####.',
        '#.........#'] + ['#.........#'] * 8 + ['###########']
NOTE = ['..##.', '..#.#', '..#..', '..#..', '###..', '###..']
PICTURE = ['....##.', '....##.', '..#....', '.###.#.', '#######']
PILL = ['.#####.'] + ['#######'] * 13 + ['.#####.']


def rgb_canvas(w, h, bg):
    return np.tile(np.asarray(bg, np.uint8), (h, w, 1))


def stamp_rgb(a, rows, x, y, colour):
    for r, row in enumerate(rows):
        for k, px in enumerate(row):
            if px == '#':
                a[y + r, x + k] = colour


def radio(size, chosen, bg):
    """Option ring; the chosen option gets a red dot (the current state, like the page dot)."""
    w, h = size
    a = rgb_canvas(w, h, bg)
    y = 2 if h == 16 else 1                      # the stock rings' offsets
    stamp_rgb(a, RING, 1, y, (255, 255, 255))
    if chosen:
        stamp_rgb(a, DOT, 4, y + 3, RED)
    return Image.fromarray(a)


def file_icon(glyph, gw):
    a = rgb_canvas(16, 16, (0, 0, 0))
    stamp_rgb(a, PAGE, 2, 0, (255, 255, 255))
    stamp_rgb(a, glyph, 3 + (9 - gw) // 2, 13 - len(glyph), (255, 255, 255))
    return Image.fromarray(a)


def eq_column(selected):
    """24x127 EQ band: a 2 px track; the band being edited gets a brighter track and a red marker."""
    a = np.zeros((127, 24, 3), np.uint8)
    a[15:, 11:13] = (MID,) * 3 if selected else (DIM,) * 3     # starts where stock's does: clear of the marker
    if selected:
        for r, half in enumerate((6, 5, 4, 3, 2, 1)):
            a[r, 12 - half:12 + half] = RED
    return Image.fromarray(a)


def eq_knob(selected):
    """24x11 EQ slider knob: outlined at rest, solid red while its band is edited."""
    a = np.zeros((11, 24, 3), np.uint8)
    track = (MID,) * 3 if selected else (DIM,) * 3
    a[0, 11:13] = track
    a[9:, 11:13] = track
    body = np.zeros((8, 20), np.uint8)
    body[:, :] = 1
    for yy, xx in ((0, 0), (0, 19), (7, 0), (7, 19)):
        body[yy, xx] = 0
    if selected:
        a[1:9, 2:22][body == 1] = RED
        a[4:6, 8:16] = 0
    else:
        inner = np.zeros((8, 20), bool)
        inner[1:7, 1:19] = True
        a[1:9, 2:22][(body == 1) & ~inner] = (255, 255, 255)
        a[4:6, 8:16] = (255, 255, 255)
    return Image.fromarray(a)


def busy_bar(seg_x0):
    """90x16 indeterminate progress frame: outline plus a 40 px segment (stock positions)."""
    c = Canvas(90, 16)
    c.crisp_rrect(1, 1, 88, 13, 3, outline=WHITE)
    a = np.asarray(c.done().convert('RGB')).copy()
    a[4:11, max(4, seg_x0 + 2):min(86, seg_x0 + 38)] = 255
    return Image.fromarray(a)


def build(stock_dir, out_dir):
    stock_dir, out_dir = Path(stock_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {int(p.name[:4]): p for p in stock_dir.glob('[0-9]*.png')}
    S = lambda i: Image.open(files[i]).convert('RGB')
    sizes = {int(r['index']): (int(r['w']), int(r['h'])) for r in
             csv.DictReader(open(stock_dir / 'index.tsv'), delimiter='\t')}
    out = {}

    # 1. everything in the slot: generic conversion as the baseline
    for i in BLOCK:
        out[i] = mono(S(i))
        if max(sizes[i]) <= 24:
            out[i] = strip_disc(out[i])
        w, h = sizes[i]
        if h <= 24 and w <= 60:
            # stock icons carry drop shadows and bar-coloured fills that turn into grey
            # halos and boxes on the black bar; real edges and dimmed states are >= 70
            m = np.asarray(out[i]).copy()
            m[m < 70] = 0
            out[i] = Image.fromarray(m)
    out[414] = Image.new('L', sizes[414], 0)
    out[456] = Image.fromarray(np.round(lum(np.asarray(S(456)).astype(np.float32))).astype(np.uint8))
    for lvl, (a, b) in enumerate(zip(range(408, 413), range(636, 641))):
        out[a] = battery_icon(lvl)
        out[b] = battery_icon(lvl, charging=True)
    # list browser: overlays sit on the panel colour, so the panel is the reference
    s435 = S(435)
    m = np.asarray(mono(s435, ref=np.asarray(s435)[60, 40])).copy()
    m[np.asarray(s435).max(-1) < 10] = 0      # outside the panels stays black
    out[435] = Image.fromarray(m)

    # status strips on full-screen backgrounds
    for i in BLOCK:
        if sizes[i] == (W, H):
            m = np.asarray(out[i]).copy()
            m[m < 26] = 0                        # shading seams between stock panels
            img = Image.fromarray(m)
            img.paste(status_bar(S(i)), (0, 0))
            out[i] = img

    def with_status(img, stock_i):
        img = img.copy()
        img.paste(status_bar(S(stock_i)), (0, 0))
        return img

    # 2. cassette family
    player = lambda t, played=0.5: cassette(t, played=played, hub_y=PLAYER_HUB_Y).done()
    out[392] = with_status(player(0), 392)
    ty = PLAYER_HUB_Y - HUB_TILE // 2
    for k, i in enumerate(HUB_SLOTS):                    # 5 deg per tick (12 frames, 6-fold hub)
        frame = player(k / len(HUB_SLOTS))
        tiles = [np.asarray(frame.crop((x, ty, x + HUB_TILE, ty + HUB_TILE))) for x in HUB_TILE_X]
        assert (tiles[0] == tiles[1]).all(), 'hubs must render identically to share one tile'
        out[i] = Image.fromarray(tiles[0])
    for s_, i in enumerate(TAPE_SLOTS):
        out[i] = player(0, (s_ + 0.5) / TAPE_STATES).crop(TAPE_BOX)

    pages = {382: 2, 383: 1, 384: 0, 385: 4, 386: 3}
    for i, tab in pages.items():
        out[i] = with_status(menu_page(tab), i)

    # volume: the cassette exactly where the player has it (layoutpatch moves the volume reel
    # frames to y 79); stock tick scale kept in place (the firmware lights the ticks); the VOL
    # label moves 18 px down under the reels, with the firmware's swapped "- VOL +" image
    s526 = S(526)
    # level 0: all tape on the left reel, as tape image 0 (volumepatch.py draws the level's tape)
    v0 = cassette(hub_y=PLAYER_HUB_Y, played=0.5 / TAPE_STATES).done()
    v0 = np.asarray(v0.convert('RGB')).copy()
    # the "+ VOL -" label in Ark Pixel at stock's word positions, 18 px lower (under the reels)
    vol_cy = (130 + 141) / 2 + 18
    for word, cx in (('+', 125.5), ('VOL', 162.5), ('-', 198)):
        pixeltext.stamp(v0, word, 12, cx, vol_cy, 255)
    # "/120" after the volume number (drawn by the firmware at x 127-166, y 40): dim, on the
    # number's baseline; the volume scale tops out at 120
    pixeltext.stamp(v0, '/120', 12, 180.5, 54.5, MID)
    v0 = Image.fromarray(v0)
    out[526] = with_status(v0, 526)
    for k, i in enumerate(range(527, 532)):
        out[i] = cassette(k / 5, hub_y=PLAYER_HUB_Y, show_packs=False).done().crop(
            (0, TAPE_BOX[1], 320, TAPE_BOX[1] + 59))

    # USB select (DATA / DAC) and the DAC player
    # reels at the player's position; the strips are drawn at y 79 (layoutpatch.py)
    usb_strip = (0, TAPE_BOX[1], 320, TAPE_BOX[1] + 62)
    for i, sel in ((681, 0), (680, 1)):
        out[i] = with_status(cassette(0, usb_tabs=sel, hub_y=PLAYER_HUB_Y).done(), i)
    for k, i in enumerate(range(682, 687)):
        out[i] = cassette(k / 5, hub_y=PLAYER_HUB_Y).done().crop(usb_strip)

    def dac(t):
        c = cassette(t, window='text', hub_y=PLAYER_HUB_Y)
        c.text(160, PLAYER_HUB_Y, 'USB DAC', 12, WHITE)
        return c.done()
    out[687] = with_status(dac(0), 687)
    for k, i in enumerate(range(688, 693)):
        out[i] = dac(k / 5).crop(usb_strip)

    # 3. vinyl style
    vb = vinyl_bg()
    out[641] = with_status(vb, 641)
    out[644] = out[641].crop((162, 28, 320, 45))
    for i, (x, y) in zip((645, 646, 647), ((198, 59), (198, 81), (198, 104))):
        w, h = sizes[i]
        out[i] = out[641].crop((x, y, x + w, y + h))
    out[642] = Image.new('L', sizes[642], 0)
    out[664] = art_placeholder()

    # status bar: EQ badge and digital-filter label are dropped. Shrunk to a single pixel above
    # the text row so redraws can't wipe the format line or the quality badge (layoutpatch.py).
    for i in list(range(504, 512)) + list(range(574, 579)) + [395, 396, 536, 537]:   # + play/pause, SD card
        out[i] = Image.new('L', (1, 1), 0)
    for i, lab, solid in ((630, 'SQ', False), (631, 'HR', True), (632, 'DSD', True)):
        out[i] = quality_badge(*sizes[i], lab, solid)
    out[633] = Image.new('L', sizes[633], 0)            # patch behind the quality badge
    # play modes: loop icons (16x16 at y 2) ink at y 3-15; order/shuffle/A-B are drawn at y 3
    # (layoutpatch.py), A-B shrunk from 36 to 16 px so it no longer runs into the quality badge
    out[399] = mode_icon(sizes[399], LOOP, 1)               # Repeat All
    out[397] = mode_icon(sizes[397], LOOP, 1, ONE)          # Repeat (one)
    out[398] = mode_icon(sizes[398], LOOP_OPEN, 1)          # Loop Once
    out[401] = mode_icon(sizes[401], LOOP, 1, F3['A'])      # unused in V4.0.0, kept consistent
    out[400] = mode_icon(sizes[400], LOOP_OPEN, 1, F3['A'])
    out[403] = mode_icon(sizes[403], ORDER, 1, x=1)          # Sequential (13 px art centred in 15)
    out[404] = mode_icon(sizes[404], SHUFFLE, 1)
    for k, i in enumerate(range(405, 408)):
        out[i] = ab_icon(k)
        STATUS_RETARGET.add(i)

    # red accents: only for live/active things
    for i in BLOCK:                            # icons drawn on the selection bar
        w, h = sizes[i]
        if h <= 24 and w <= 24 and tuple(np.asarray(S(i))[0, 0]) == STOCK_SEL:
            m = np.asarray(out[i].convert('L')).astype(np.float32)[..., None] / 255.0
            glyph = np.asarray(RED if i in RED_VARIANTS else (255, 255, 255), np.float32)
            rgb = np.asarray(SEL_FILL, np.float32) * (1 - m) + glyph * m
            out[i] = Image.fromarray(np.round(rgb).astype(np.uint8), 'RGB')
    out[532] = Image.new('RGB', sizes[532], RED)          # lit level ticks (not drawn since volumepatch.py)
    out[533] = Image.new('RGB', sizes[533], RED)
    out[408] = tint(out[408])                  # empty battery
    out[643] = out[641].crop((294, 103, 315, 116))

    # text baked into images, in Ark Pixel like the firmware's own text. Tiles keep their stock
    # size and the stock glyph's place, so the firmware's spacing still lines up.
    for d in range(10):
        out[492 + d] = Image.fromarray(pixeltext.glyph_tile(str(d), 12, (7, 10), 0, 0))     # player times
        out[604 + d] = Image.fromarray(pixeltext.glyph_tile(str(d), 12, (9, 12), 1, 2))     # status bar
        out[648 + d] = Image.fromarray(pixeltext.glyph_tile(str(d), 12, (7, 13), 1, 2))
        out[670 + d] = Image.fromarray(pixeltext.glyph_tile(str(d), 12, (12, 19), 1, 1, scale=2))   # volume
    for k, ch in enumerate('0123456789-:'):          # large clock digits: Ark Pixel 10 at 2x (8x14)
        out[592 + k] = Image.fromarray(pixeltext.glyph_tile(ch, 10, (10, 16), 0 if ch == '-' else 1, 1,
                                                            scale=2, align='cap'))
    out[502] = Image.fromarray(pixeltext.glyph_tile('/', 10, (4, 9), 0, 0))
    out[503] = Image.fromarray(pixeltext.glyph_tile(':', 12, (2, 9), -1, 3))
    out[614] = Image.fromarray(pixeltext.glyph_tile('/', 10, (4, 9), 0, 0))
    out[658] = Image.fromarray(pixeltext.glyph_tile('L', 12, (7, 13), 1, 2))
    out[659] = Image.fromarray(pixeltext.glyph_tile('R', 12, (8, 13), 1, 2))
    vl = np.zeros((16, 99, 3), np.uint8)                       # swapped "- VOL +" (stock word positions)
    for word, cx in (('-', 17), ('VOL', 52.5), ('+', 87.5)):
        pixeltext.stamp(vl, word, 12, cx, 7, 255)
    out[534] = Image.fromarray(vl)

    # settings controls, redrawn pixel by pixel (the generic conversion left soft halos, lost
    # the reds and blacked out the balance knob)
    for i in (436, 437, 443, 444):
        out[i] = radio(sizes[i], i in (436, 437), SEL_FILL)
    for i in (438, 445):
        out[i] = radio(sizes[i], i == 438, (0, 0, 0))
    out[439] = file_icon(PICTURE, 7)
    out[440] = file_icon(NOTE, 5)
    out[661] = Image.fromarray(np.where(np.array([[c == '#' for c in r] for r in PILL])[..., None],
                                        np.uint8(255), np.uint8(0)).repeat(3, -1))
    out[662] = Image.fromarray(np.where(np.array([[c == '#' for c in r] for r in PILL])[..., None],
                                        np.asarray(RED, np.uint8), np.uint8(0)))
    out[665], out[667] = eq_column(True), eq_column(False)
    out[666], out[668] = eq_knob(True), eq_knob(False)
    eqbg = np.asarray(out[669].convert('RGB')).copy()      # EQ: the band columns (665/667, drawn
    for k in range(5):                                     # at x 38 + 55k, y 26) replace the stock
        eqbg[26:158, 45 + 55 * k:54 + 55 * k] = 0          # tracks, whose ends stuck out below them
    # EQ scale in Ark Pixel 10 at stock's label boxes (dB levels right-aligned at x 35)
    for text, (x0, y0, x1, y1) in (('+10', (19, 45, 35, 53)), ('0', (31, 93, 35, 101)),
                                   ('-10', (21, 142, 35, 150)), ('dB', (286, 142, 298, 150)),
                                   ('100', (43, 160, 59, 168)), ('300', (96, 160, 114, 168)),
                                   ('1K', (153, 160, 166, 168)), ('3K', (208, 160, 221, 168)),
                                   ('10K', (257, 160, 276, 168))):
        eqbg[y0 - 1:y1 + 2, x0 - 1:x1 + 2] = 0
        w = pixeltext.width(text, 10)
        cx = x1 + 1 - w / 2 if x1 == 35 else (x0 + x1 + 1) / 2
        pixeltext.stamp(eqbg, text, 10, cx, (y0 + y1 + 1) / 2, LIGHT)
    out[669] = Image.fromarray(eqbg)
    bal = np.asarray(out[660].convert('RGB')).copy()      # balance panel: drop stock's panel edge,
    bal[:5], bal[-5:], bal[:, :5], bal[:, -5:] = 0, 0, 0, 0  # which doubled the list divider
    for text, (x0, y0, x1, y1) in (('L', (15, 67, 19, 77)), ('R', (160, 67, 165, 76))):
        bal[y0 - 1:y1 + 2, x0 - 1:x1 + 2] = 0
        pixeltext.stamp(bal, text, 12, (x0 + x1 + 1) / 2, (y0 + y1 + 1) / 2, 255)
    out[660] = Image.fromarray(bal)
    for i, x0 in zip(range(457, 461), (2, 17, 32, 47)):
        out[i] = busy_bar(x0)
    # list and settings icons: one pixel drawing per symbol, every state at one offset (icons.py).
    # Stock tiles drawn on the selection bar have a grey ground (white grounds are self-contained
    # icon tiles); now-playing ones and filled hearts are red.
    for art, ids in icons.GROUPS:
        at = icons.offset(art, [sizes[i] for i in ids])
        for i in ids:
            on_bar = 45 < lum(np.asarray(S(i)).astype(np.float32)[0, 0]) < 120
            red = i in RED_VARIANTS or art == 'heart_full'
            out[i] = icons.tile(sizes[i], SEL_FILL if on_bar else (0, 0, 0),
                                RED if red else (255, 255, 255), art, at)

    # 4. boxes, bars, buttons
    for i in (387, 388, 455):
        out[i] = dialog(240, 100, S(i))
    out[391] = lowpower(S(391))
    out[389] = buttons(1)
    out[390] = buttons(0)
    for i in range(446, 455):
        out[i] = select_bar(*sizes[i])
    out[453] = Image.new('L', (304, 16), 0)    # unused bar slot -> title wipe patch, box x 8-311 y 22
    # list/settings background: plain black (stock's panel shading and row rules don't survive mono)
    out[435] = with_status(Image.new('L', (W, H), 0), 435)

    # other themes get the same status-bar layout (shared code): EQ/filter gone, and the heart
    # and the badge-erase patch re-backed with their status-bar colour
    for off in (0, 626, 1252, 939):
        bar = tuple(int(v) for v in np.asarray(S(79 + off))[10, 100])
        for i in list(range(191 + off, 199 + off)) + list(range(261 + off, 266 + off)) + [223 + off, 224 + off]:
            out[i] = Image.new('RGB', (1, 1), bar)
            STATUS_RETARGET.add(i)
        for i in list(range(312 + off, 316 + off)) + [320 + off]:     # hearts, badge-erase patch
            out[i] = rebacked(np.asarray(S(i)), bar)                    # (badges fill their tile)

    # other themes' player backgrounds: artist/album/genre icons go (centred text lines now)
    for i in (79, 79 + 626, 79 + 1252, 79 + 939):
        a = np.asarray(S(i)).copy()
        body = a[137, 112].copy()
        for x0, x1 in ((36, 49), (121, 132), (204, 219)):
            a[131:145, x0:x1] = body
        out[i] = Image.fromarray(a)

    # progress bar: hidden (its 1x1 column images are black; only the times remain)
    out[415] = Image.new('L', (1, 1), 0)
    out[416] = Image.new('L', (1, 1), 0)
    out[512] = Image.new('L', (1, 1), 0)                 # progress knob and its erase patch
    out[513] = Image.new('L', (1, 1), 0)
    out[562] = Image.new('L', (1, 1), 0)                 # the bar's position marker (both bar routines)
    # headphones-plugged icon and its 15x14 eraser, drawn by core code at (49, 3): gone; at full
    # size either would also wipe the first digit of the track count (x 59)
    out[538] = Image.new('L', (1, 1), 0)
    out[539] = Image.new('L', (1, 1), 0)
    tb, _, _ = time_box(S(590))
    # the boxes' top edge is row 19, under the status strip: paste the strip first, then the boxes
    out[590] = Image.fromarray(np.maximum(np.asarray(with_status(Image.new('RGB', (W, H)), 590).convert('RGB')),
                                          np.asarray(tb.convert('RGB'))))
    out[591] = time_box_sel(sizes[591][0])
    out[381] = with_status(usb_bg(S(381)), 381)

    # 5. shared: boot, power-off, charging (all themes see these)
    for k, f in enumerate(boot_frames(42)):
        out[k] = f
    out[42] = poweroff_screen()
    # firmware-update screen (English; 44 is the Chinese one, left stock): FiiO's two lines,
    # in Ark Pixel at stock's line centres
    up = np.zeros((H, W, 3), np.uint8)
    pixeltext.stamp(up, 'Updating...', 12, 160, 54, 255, scale=2)
    pixeltext.stamp(up, "Don't power off", 12, 160, 95, 255)
    out[43] = Image.fromarray(up)
    # clock screensaver (shared, ov0 0x3066dea): black, no flip cards; digits drawn at x 60/102
    # and 182/224, y 72 as Ark Pixel at 6x (30x54), centred in their 42x56 tiles; dim colon
    ss = np.zeros((H, W, 3), np.uint8)
    for y in (87, 107):                       # colon: two 6 px dots centred on the digits (y 73-126)
        ss[y:y + 6, 160:166] = MID
    out[45] = Image.fromarray(ss)
    for d in range(10):
        out[52 + d] = Image.fromarray(pixeltext.glyph_tile(str(d), 12, (42, 56), 6, 1, scale=6))
    for i, word in ((62, 'AM'), (63, 'PM')):
        a = np.zeros((sizes[i][1], sizes[i][0], 3), np.uint8)
        pixeltext.stamp(a, word, 12, sizes[i][0] / 2, sizes[i][1] / 2, 255)
        out[i] = Image.fromarray(a)
    # clock setting: arrows at the field being edited (64 up, 65 down), red on black
    for i, up in ((64, True), (65, False)):
        a = np.zeros((9, 18, 3), np.uint8)
        for r, half in enumerate((0, 1, 2, 3, 4, 5) if up else (5, 4, 3, 2, 1, 0)):
            a[1 + r, 8 - half:9 + half + 1] = RED
        out[i] = Image.fromarray(a)
    for lvl, i in enumerate(range(46, 51)):
        out[i] = battery_screen(lvl)

    # 6. write, restoring the dialog corner transparency keys
    for i, img in out.items():
        rgb = img.convert('RGB')
        assert rgb.size == sizes[i] or i in TAPE_SLOTS or i in HUB_SLOTS or i in (415, 416) or i in STATUS_RETARGET, (i, rgb.size, sizes[i])
        if i in DIALOG_KEYED:
            st = np.asarray(S(i))
            key = (st[..., 0] == 255) & (st[..., 1] == 0) & (st[..., 2] == 0)
            a = np.asarray(rgb).copy()
            a[key] = (255, 0, 0)
            rgb = Image.fromarray(a)
        rgb.save(out_dir / f'{i:04d}.png')
    print(len(out), 'images written to', out_dir)


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
