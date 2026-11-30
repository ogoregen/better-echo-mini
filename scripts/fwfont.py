"""Echo Mini firmware bitmap fonts (V4.0.0 layout) and BDF import.

Each font is 65,536 glyphs indexed by code point. A glyph is `rows` 16-bit big-endian rows
(leftmost pixel = bit 15), then one byte `0x80 | advance`, padded to the slot size.
"""
import struct
from pathlib import Path

import numpy as np

FONTS = {12: dict(off=0x18C640, slot=32, rows=12), 16: dict(off=0x38E246, slot=33, rows=16)}


class FwFont:
    def __init__(self, data, size):
        self.data, self.size = data, size
        f = FONTS[size]
        self.off, self.slot, self.rows = f['off'], f['slot'], f['rows']

    def get(self, cp):
        """-> (bool array rows x 16, advance)"""
        o = self.off + cp * self.slot
        g = self.data[o:o + self.slot]
        bits = np.array([[(((g[2 * r] << 8) | g[2 * r + 1]) >> (15 - b)) & 1 for b in range(16)]
                         for r in range(self.rows)], bool)
        return bits, g[2 * self.rows] & 0x7F

    def put(self, cp, bits, advance):
        assert bits.shape == (self.rows, 16) and 0 < advance <= 16
        o = self.off + cp * self.slot
        for r in range(self.rows):
            v = 0
            for b in range(16):
                v |= int(bits[r, b]) << (15 - b)
            struct.pack_into('>H', self.data, o + 2 * r, v)
        self.data[o + 2 * self.rows] = 0x80 | advance


def baseline(font):
    """Row just below the bottom of 'H' (the baseline) in a firmware font."""
    bits, _ = font.get(ord('H'))
    return int(np.where(bits.any(1))[0].max()) + 1


def read_bdf(path):
    """-> {codepoint: (bitmap bool array, xoff, yoff, advance)}, font ascent"""
    glyphs, ascent = {}, None
    lines = Path(path).read_text(errors='replace').splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith('FONT_ASCENT'):
            ascent = int(ln.split()[1])
        if ln.startswith('STARTCHAR'):
            enc = adv = None
            bbx = None
            i += 1
            while not lines[i].startswith('BITMAP'):
                k = lines[i].split()
                if k[0] == 'ENCODING':
                    enc = int(k[1])
                elif k[0] == 'DWIDTH':
                    adv = int(k[1])
                elif k[0] == 'BBX':
                    bbx = tuple(map(int, k[1:5]))
                i += 1
            w, h, xo, yo = bbx
            rows = []
            for _ in range(h):
                i += 1
                v = int(lines[i], 16)
                nbits = len(lines[i].strip()) * 4
                rows.append([(v >> (nbits - 1 - b)) & 1 for b in range(w)])
            if enc is not None and enc >= 0:
                glyphs[enc] = (np.array(rows, bool).reshape(h, w), xo, yo, adv)
        i += 1
    return glyphs, ascent


def to_cell(glyph, rows, base):
    """Place a BDF glyph in a firmware cell with its baseline on row `base`."""
    bm, xo, yo, adv = glyph
    cell = np.zeros((rows, 16), bool)
    h, w = bm.shape
    top = base - (yo + h)
    for r in range(h):
        y = top + r
        if 0 <= y < rows:
            for c in range(w):
                x = xo + c
                if 0 <= x < 16 and bm[r, c]:
                    cell[y, x] = True
    clipped = bm.sum() - cell.sum()
    return cell, max(1, min(16, adv)), int(clipped)


def render(text, glyph_fn, rows, scale=1, fg=(255, 255, 255)):
    """Lay text out like the player: glyph after glyph by advance."""
    cells = [glyph_fn(ord(ch)) for ch in text]
    width = sum(a for _, a in cells) or 1
    img = np.zeros((rows, width, 3), np.uint8)
    x = 0
    for bits, adv in cells:
        w = min(16, width - x)
        img[:, x:x + w][bits[:, :w]] = fg
        x += adv
    return img
