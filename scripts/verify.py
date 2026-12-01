"""Gate for a built firmware: structure, where bytes changed, the images the code relies on, and
the patched code run in an emulator.

verify.py STOCK.IMG BUILT.IMG        exits non-zero on the first failure
"""
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import config as C  # noqa: E402
import emulate  # noqa: E402
import fonts  # noqa: E402
import layout  # noqa: E402
import reels  # noqa: E402
from firmware import Firmware, rkcrc32  # noqa: E402

MODE_ICONS = range(397, 408)            # keyed blit: pure black would be see-through


def structure(stock, built):
    s, b = stock.data, built.data
    assert len(b) == len(s), 'file size changed'
    assert b[:0x200] == s[:0x200], 'header'
    copy = struct.unpack_from('<I', b, 0x1F4)[0]
    assert b[copy:copy + 0x200] == b[:0x200], 'header copy'
    assert struct.unpack('<I', b[-4:])[0] == rkcrc32(b[:-4]), 'CRC'
    return 'size, header, header copy and CRC'


def changed_regions(stock, built):
    """Only declared code edits, fonts, the image table and image pixels may differ; images keep
    their offsets, and only config.RETARGET entries may shrink."""
    allowed = np.zeros(len(stock.data), bool)
    for a, b in fonts.regions():
        allowed[a:b] = True
    for ovl, addr, old, new in reels.EDITS + layout.EDITS:
        o = stock.code_offset(ovl, addr)
        allowed[o:o + len(new)] = True
    allowed[stock.table:stock.table + 16 * len(stock.images)] = True
    for e in stock.images:
        allowed[stock.pixels + e['offset']:][:e['length']] = True
    allowed[-4:] = True
    diff = np.frombuffer(built.data, np.uint8) != np.frombuffer(stock.data, np.uint8)
    bad = np.flatnonzero(diff & ~allowed)
    assert not len(bad), f'bytes changed outside declared code, fonts and images: first at {bad[0]:#x}'
    shrunk = 0
    for i, (es, eb) in enumerate(zip(stock.images, built.images)):
        assert eb['offset'] == es['offset'], f'image {i}: pixel offset moved'
        if eb != es:
            assert eb['length'] == eb['w'] * eb['h'] * 2, i
            C.check_retarget(i, es['length'], eb['w'], eb['h'])
            shrunk += 1
    return f'{int(diff.sum())} changed bytes, all declared; {shrunk} images shrunk in place, all allowed'


def images(stock, built):
    size = lambda i: (built.images[i]['w'], built.images[i]['h'])
    for i in C.TAPE_SLOTS:
        assert size(i) == (C.TAPE_W, C.TAPE_H), (i, size(i))
    tape = [np.asarray(built.image(i)) for i in C.TAPE_SLOTS]
    assert all((a != b).any() for a, b in zip(tape, tape[1:])), 'two tape positions draw the same image'
    for i in C.HUB_SLOTS:
        assert size(i) == (C.HUB_TILE, C.HUB_TILE), (i, size(i))
    patch = np.asarray(built.image(C.LIST_TEXT_PATCH))      # list rows: text box width, scroll wipe
    assert built.images[C.LIST_TEXT_PATCH] == stock.images[C.LIST_TEXT_PATCH], 'list text patch resized'
    assert (patch == np.asarray(built.image(450))[12, 90]).all(), 'list text patch is not the bar fill'
    bg, tile = np.asarray(built.image(392)), np.asarray(built.image(C.HUB_SLOTS[0]))
    for x in C.HUB_TILE_X:
        y = C.HUB_TILE_Y
        assert (bg[y:y + C.HUB_TILE, x:x + C.HUB_TILE] == tile).all(), f'hub tile 0 differs from the player background at x {x}'

    def raw(fw, i):
        e = fw.images[i]
        return np.frombuffer(fw.data, '>u2', e['length'] // 2, fw.pixels + e['offset'])
    for i in range(len(built.images)):
        b = raw(built, i)
        if i not in C.DIALOG_KEYED and (b == 0xF800).any():
            s = raw(stock, i)
            assert len(s) == len(b) and ((b == 0xF800) <= (s == 0xF800)).all(), f'image {i}: new pure-red key pixels'
    for i in MODE_ICONS:
        if size(i) != (1, 1):
            assert not (raw(built, i) == 0).any(), f'mode icon {i} has see-through black'
    return 'image sizes the code relies on; hub tile = background; no stray transparency'


def main(stock_path, built_path):
    stock, built = Firmware(stock_path), Firmware(built_path)
    for check in (structure, changed_regions, images):
        print('ok  ', check(stock, built))
    emulate.check(stock, built)
    print('all checks passed')


if __name__ == '__main__':
    main(*sys.argv[1:3])
