"""Ark Pixel text for art baked into images, so it matches the firmware's own (Ark Pixel) text.

Every pixel is fully on or off. Sizes: 10 and 12, the two the firmware uses, and 16 for the
menu's page names (from release 2026.09.01; later releases dropped 16 px).
"""
from functools import cache

import numpy as np

import fonts

CAP = {10: 7, 12: 9, 16: 11}                   # cap / digit height in rows


@cache
def font(size):
    return fonts.read_bdf(fonts.bdf(size))


def mask(s, size, scale=1):
    """-> (bool mask, baseline row). Laid out by advance, like the firmware."""
    g, asc = font(size)
    rows = asc + 4
    m = np.zeros((rows, sum(g[ord(ch)][3] for ch in s) + 2), bool)
    x = 0
    for ch in s:
        bm, xo, yo, adv = g[ord(ch)]
        h, w = bm.shape
        top = asc - (yo + h)
        m[top:top + h, x + xo:x + xo + w] |= bm
        x += adv
    if scale > 1:
        m = m.repeat(scale, 0).repeat(scale, 1)
    return m, asc * scale


def width(s, size):
    cols = np.where(mask(s, size)[0].any(0))[0]
    return cols[-1] - cols[0] + 1


def stamp(a, s, size, cx, cy, colour, scale=1):
    """Draw `s` into RGB array `a`, ink centred on cx and the capitals centred on cy."""
    m, base = mask(s, size, scale)
    cols = np.where(m.any(0))[0]
    cap = CAP[size] * scale
    x0 = int(round(cx - (cols[0] + cols[-1] + 1) / 2))
    y0 = int(round(cy - cap / 2)) - (base - cap)
    ys, xs = np.where(m)
    ys, xs = ys + y0, xs + x0
    ok = (ys >= 0) & (ys < a.shape[0]) & (xs >= 0) & (xs < a.shape[1])
    a[ys[ok], xs[ok]] = colour


def glyph_tile(ch, size, tile, left, top, scale=1, bg=(0, 0, 0), ink=(255, 255, 255), align=None):
    """One glyph in a tile of `tile` (w, h): its advance box starts at column `left`, its
    capitals (or, for a symbol, its own top unless align='cap') at row `top`. Keeps the
    glyph's side bearing."""
    g, asc = font(size)
    bm, xo, yo, adv = g[ord(ch)]
    w, h = tile
    a = np.tile(np.asarray(bg, np.uint8), (h, w, 1))
    bm = bm.repeat(scale, 0).repeat(scale, 1)
    y = top + (CAP[size] - (yo + bm.shape[0] // scale)) * scale if ch.isalnum() or align == 'cap' else top
    x = left + xo * scale
    a[y:y + bm.shape[0], x:x + bm.shape[1]][bm] = ink
    return a
