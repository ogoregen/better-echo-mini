"""The firmware's two bitmap fonts, re-cut from Ark Pixel (BDFs in fonts/).

Each font is 65,536 glyphs indexed by code point. A glyph is `rows` 16-bit big-endian rows
(leftmost pixel = bit 15), then one byte 0x80 | advance, padded to the slot size. The 12 px slot
gets Ark Pixel 10, the 16 px slot Ark Pixel 12. Latin, and Greek and Cyrillic where the BDF has
the whole basic alphabet, are replaced; a glyph whose accent or under-mark overflows the cell is
shortened inside the mark (squeeze). Glyphs that would still lose pixels, blank ones, and
anything the BDF lacks keep the stock glyph.
"""
from pathlib import Path

import numpy as np

FONT_DIR = Path(__file__).resolve().parent.parent / 'fonts'
SLOTS = {12: dict(off=0x18C640, slot=32, rows=12, base=10, ark=10),     # base: stock baseline row
         16: dict(off=0x38E246, slot=33, rows=16, base=13, ark=12)}
LATIN = list(range(0x21, 0x7F)) + list(range(0xA1, 0x250))
SCRIPTS = (range(0x391, 0x3CA), range(0x410, 0x450))                    # basic Greek, Cyrillic


def bdf(size):
    return FONT_DIR / f'ark-pixel-{size}px-proportional-latin.bdf'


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
            enc = adv = bbx = None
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
                v, nbits = int(lines[i], 16), len(lines[i].strip()) * 4
                rows.append([(v >> (nbits - 1 - b)) & 1 for b in range(w)])
            if enc is not None and enc >= 0:
                glyphs[enc] = (np.array(rows, bool).reshape(h, w), xo, yo, adv)
        i += 1
    return glyphs, ascent


def to_cell(glyph, rows, base):
    """Place a BDF glyph in a firmware cell, baseline on row `base`. -> cell, advance, pixels lost"""
    bm, xo, yo, adv = glyph
    cell = np.zeros((rows, 16), bool)
    h, w = bm.shape
    top = base - (yo + h)
    for r in range(h):
        if 0 <= top + r < rows:
            for c in range(w):
                if 0 <= xo + c < 16 and bm[r, c]:
                    cell[top + r, xo + c] = True
    return cell, max(1, min(16, adv)), int(bm.sum() - cell.sum())


def squeeze(glyph, rows, base, cap_top):
    """Shorten a glyph whose mark overflows the cell by deleting rows inside the mark only:
    above the caps, the blank gap(s) under the accent; below the baseline, a blank gap, else the
    mark's first row (cedilla and ogonek stay attached). None if that is not enough."""
    bm, xo, yo, adv = glyph
    h = bm.shape[0]
    top = base - (yo + h)
    over_top, over_bottom = max(0, -top), max(0, top + h - rows)
    drop = []
    if over_top:
        drop += [r for r in range(h) if top + r < cap_top and not bm[r].any()][:over_top]
        if len(drop) < over_top:
            return None
    if over_bottom:
        below = [r for r in range(h) if top + r >= base]
        gaps = [r for r in below if not bm[r].any()]
        pick = (gaps + [r for r in below if r not in gaps])[:over_bottom]
        if len(pick) < over_bottom:
            return None
        drop += pick
    keep = [r for r in range(h) if r not in drop]
    dropped_above = sum(1 for r in drop if top + r < cap_top)
    return bm[keep], xo, base - (top + dropped_above) - len(keep), adv


def cells(glyphs, size):
    """-> {codepoint: (cell, advance)} for every glyph that replaces the stock one."""
    s = SLOTS[size]
    cps = [c for c in LATIN if c in glyphs] + [c for r in SCRIPTS if all(c in glyphs for c in r) for c in r]
    hb, _, hyo, _ = glyphs[ord('H')]
    cap_top = s['base'] - (hyo + hb.shape[0])
    out = {}
    for c in cps:
        cell, adv, lost = to_cell(glyphs[c], s['rows'], s['base'])
        if lost:
            sq = squeeze(glyphs[c], s['rows'], s['base'], cap_top)
            if sq is not None:
                cell, adv, lost = to_cell(sq, s['rows'], s['base'])
        if not lost and cell.any():
            out[c] = (cell, adv)
    return out


def apply(fw):
    for size, s in SLOTS.items():
        for c, (cell, adv) in cells(read_bdf(bdf(s['ark']))[0], size).items():
            o = s['off'] + c * s['slot']
            rows = np.packbits(cell, axis=1)                    # 16 px -> 2 bytes per row, MSB first
            fw.data[o:o + 2 * s['rows']] = rows.tobytes()
            fw.data[o + 2 * s['rows']] = 0x80 | adv


def regions():
    """File offsets of both fonts: (start, end)."""
    return [(s['off'], s['off'] + 65536 * s['slot']) for s in SLOTS.values()]
