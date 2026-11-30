"""Replace the firmware's Latin (and fully covered Greek/Cyrillic) glyphs with Ark Pixel.

fontpatch.py IN.IMG OUT.IMG BDF_12PX_SLOT BDF_16PX_SLOT
Glyphs whose accent or under-mark overflows the slot are shortened inside the mark (see
squeeze); glyphs that would still lose pixels, whitespace, and anything the BDF lacks keep the
stock glyph. Only font bytes change; the CRC is recomputed.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from emfw import rkcrc32  # noqa: E402
from fwfont import FONTS, FwFont, read_bdf, to_cell  # noqa: E402

BASELINE = {12: 10, 16: 13}            # stock baselines (row below 'H')
LATIN = list(range(0x21, 0x7F)) + list(range(0xA1, 0x250))
SCRIPTS = {'Greek': range(0x391, 0x3CA), 'Cyrillic': range(0x410, 0x450)}   # basic alphabets


def squeeze(glyph, rows, base, cap_top):
    """Shorten a glyph whose mark overflows the cell by deleting rows inside the mark only:
    above caps, the blank gap(s) under the accent; below the baseline, a blank gap, else the
    mark's first row (cedilla and ogonek stay attached). None if that is not enough."""
    bm, xo, yo, adv = glyph
    h = bm.shape[0]
    top = base - (yo + h)
    over_top, over_bottom = max(0, -top), max(0, top + h - rows)
    drop = []
    if over_top:
        gaps = [r for r in range(h) if top + r < cap_top and not bm[r].any()]
        drop += gaps[:over_top]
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
    n_top_dropped = sum(1 for r in drop if top + r < cap_top)
    # rows dropped above the caps pull the accent down; rows dropped below pull the mark up
    new_h = len(keep)
    new_yo = base - (top + n_top_dropped) - new_h
    return bm[keep], xo, new_yo, adv


def plan(glyphs, size):
    cps = [c for c in LATIN if c in glyphs]
    for name, rng in SCRIPTS.items():
        if all(c in glyphs for c in rng):
            cps += list(rng)
    keep, use = [], {}
    rows, base = FONTS[size]['rows'], BASELINE[size]
    hb, _, hyo, _ = glyphs[ord('H')]
    cap_top = base - (hyo + hb.shape[0])
    for c in cps:
        cell, adv, clipped = to_cell(glyphs[c], rows, base)
        if clipped:
            sq = squeeze(glyphs[c], rows, base, cap_top)
            if sq is not None:
                cell, adv, clipped = to_cell(sq, rows, base)
        if clipped or not cell.any():
            keep.append(c)
        else:
            use[c] = (cell, adv)
    return use, keep


def main(src, dst, bdf12, bdf16):
    data = bytearray(Path(src).read_bytes())
    stock = bytes(data)
    report = {}
    for size, bdf in ((12, bdf12), (16, bdf16)):
        glyphs, _ = read_bdf(bdf)
        use, keep = plan(glyphs, size)
        f = FwFont(data, size)
        for c, (cell, adv) in use.items():
            f.put(c, cell, adv)
        report[size] = (len(use), [chr(c) for c in keep])
    struct.pack_into('<I', data, len(data) - 4, rkcrc32(bytes(data[:-4])))
    # only font regions (and the CRC) may differ
    allowed = [(FONTS[s]['off'], FONTS[s]['off'] + 65536 * FONTS[s]['slot']) for s in FONTS]
    for i in range(len(stock) - 4):
        if stock[i] != data[i]:
            assert any(a <= i < b for a, b in allowed), hex(i)
    Path(dst).write_bytes(bytes(data))
    for size, (n, keep) in report.items():
        print(f'{size}px slot: {n} glyphs replaced; kept stock for {len(keep)}: {"".join(keep)}')


if __name__ == '__main__':
    main(*sys.argv[1:5])
