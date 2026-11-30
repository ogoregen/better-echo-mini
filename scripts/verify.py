"""Gate for a built firmware: structure, where bytes changed, and every emulator test.

verify.py STOCK.IMG BUILT.IMG        exits non-zero on the first failure
"""
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from emfw import Firmware, rkcrc32  # noqa: E402
from fwfont import FONTS  # noqa: E402
import emu_format  # noqa: E402
import emu_inforow  # noqa: E402
import emu_modes  # noqa: E402
import emu_paint  # noqa: E402
import emu_reel  # noqa: E402
import emu_volume  # noqa: E402

import config  # noqa: E402
import emu_tape  # noqa: E402
import layoutpatch  # noqa: E402
import reelpatch  # noqa: E402
import volumepatch  # noqa: E402

DIALOG_KEYED = {387, 388, 391, 455}             # dialogs whose stock art uses the 0xF800 key
MODE_ICONS = range(397, 408)                    # keyed blit: pure black would be see-through


def declared_code(stock):
    """File offsets of every code byte a patcher declares; nothing else may change."""
    base = struct.unpack_from('<I', stock, 0x200)[0]

    def off(ovl, addr):
        cload, cexec = struct.unpack_from('<2I', stock, 0x208 + ovl * 32)
        return cload - base + 0x200 + addr - cexec
    spans = [(27, reelpatch.A_ADDR, reelpatch.A_LEN), (27, reelpatch.B_ADDR, reelpatch.B_LEN)]
    spans += [(ovl, start, end - start) for ovl, (start, end, *_) in volumepatch.COPIES.items()]
    L = layoutpatch
    for table, ovl in ((L.BYTES, 27), (L.ALBUM, 27), (L.TAPE, 27)):
        spans += [(ovl, a, len(new) // 2) for a, (old, new) in table.items()]
    for table in (L.VOLUME, L.USB, L.MENU, L.CLOCK, L.CORE):
        spans += [(ovl, a, len(new) // 2) for (ovl, a), (old, new) in table.items()]
    return [(off(ovl, a), n) for ovl, a, n in spans]


def structure(stock, built):
    assert len(built) == len(stock), 'file size changed'
    assert built[:0x200] == stock[:0x200] and built[0x1F8:0x200] == b'RKnanoFW', 'header'
    fe = struct.unpack_from('<I', built, 0x1F4)[0]
    assert built[fe:fe + 0x200] == built[:0x200], 'header copy'
    assert struct.unpack('<I', built[-4:])[0] == rkcrc32(built[:-4]), 'CRC'
    return 'size, header, header copy and CRC'


def changed_regions(stock_path, built_path, stock, built):
    fs, fb = Firmware(stock_path), Firmware(built_path)
    allowed = np.zeros(len(stock), bool)
    for f in FONTS.values():
        allowed[f['off']:f['off'] + 65536 * f['slot']] = True
    for o, n in declared_code(stock):
        allowed[o:o + n] = True
    allowed[fs.table:fs.table + 16 * len(fs.r26)] = True
    for e in fs.r26:
        a = fs.p5_off + e['offset']
        allowed[a:a + e['length']] = True
    allowed[-4:] = True
    diff = np.frombuffer(built, np.uint8) != np.frombuffer(stock, np.uint8)
    bad = np.where(diff & ~allowed)[0]
    assert not len(bad), f'bytes changed outside declared code, fonts and images: first at {hex(bad[0])}'
    ids, n = config.retarget_ids(), 0
    for es, eb in zip(fs.r26, fb.r26):
        assert eb['offset'] == es['offset'], f"image {es['index']}: pixel offset moved"
        if (es['w'], es['h'], es['x'], es['y'], es['length']) != (eb['w'], eb['h'], eb['x'], eb['y'], eb['length']):
            assert es['index'] in ids, f"image {es['index']}: entry changed but not in config.RETARGET"
            assert eb['length'] == eb['w'] * eb['h'] * 2, es['index']
            config.check_retarget(es['index'], es['length'], eb['w'], eb['h'])
            n += 1
    return f'{int(diff.sum())} changed bytes, all in declared code, fonts and images; {n} entries shrunk in place, all allowed'


def images(built_path, stock_path):
    fb, fs = Firmware(built_path), Firmware(stock_path)
    size = lambda i: (fb.r26[i]['w'], fb.r26[i]['h'])
    tape = [np.asarray(fb.get(fb.r26[i]).convert('L')) for i in reelpatch.tape_slots()]
    for i in reelpatch.tape_slots():
        assert size(i) == (106, 60), (i, size(i))            # tape at (107, 79): 213 x 139 on screen
    assert all((a != b).any() for a, b in zip(tape, tape[1:])), 'two tape positions draw the same image'
    for i in range(514, 526):
        assert size(i) == (56, 56), (i, size(i))             # hub tiles at (26|238, 81)
    assert size(453) == (304, 16)                            # title wipe at (8, 22)
    assert 107 + 106 <= 320 and 79 + 60 <= 170 and 238 + 56 <= 320 and 81 + 56 <= 170 and 8 + 304 <= 320
    bg = np.asarray(fb.get(fb.r26[392]).convert('RGB'))
    tile = np.asarray(fb.get(fb.r26[514]).convert('RGB'))
    for x in reelpatch.HUB_TILE_X:
        assert (bg[81:137, x:x + 56] == tile).all(), f'hub tile 0 differs from the player background at x {x}'
    raw = lambda f, i: np.frombuffer(f.data[f.p5_off + f.r26[i]['offset']:][:f.r26[i]['length']], '>u2')
    for i in range(len(fb.r26)):
        if i in DIALOG_KEYED:
            continue
        b = raw(fb, i)
        if (b == 0xF800).any():
            s = raw(fs, i)
            assert len(s) == len(b) and ((b == 0xF800) <= (s == 0xF800)).all(), f'image {i}: new pure-red key pixels'
    for i in MODE_ICONS:
        if fb.r26[i]['w'] * fb.r26[i]['h'] > 1:
            assert not (raw(fb, i) == 0).any(), f'mode icon {i} has see-through black'
    return 'image sizes and positions the code relies on; hub tile = background; no stray transparency'


def paint(built_path):
    album = emu_paint.run(built_path, 0x307D894)
    texts = {d[4].split()[0]: d for d in album if d[0] == 'text'}
    assert texts['TITLE'][1:3] == ((162, 22, 320, 37), 2), texts['TITLE']
    assert texts['ARTIST'][1:3] == ((162, 42, 318, 53), 2), texts['ARTIST']
    assert texts['ALBUM'][1:3] == ((162, 59, 318, 70), 2), texts['ALBUM']
    assert 'GENRE' not in texts, 'genre drawn in the album-art layout'
    fmt = [d for d in album if d[0] == 'text' and d[1] == (100, 4, 220, 19)]
    assert fmt and '|' not in fmt[0][4] and fmt[0][3] == '0xffff', fmt
    player = emu_paint.run(built_path, 0x307E2A8)
    title = [d for d in player if d[0] == 'text' and d[4].startswith('TITLE')][0]
    assert title[1] == (8, 22, 311, 37), title
    assert ('img', 0x8C, 8, 22) in player, 'title wipe patch'
    return 'paint routines: album-art and player layouts draw where intended'


def main(stock_path, built_path):
    stock, built = Path(stock_path).read_bytes(), Path(built_path).read_bytes()
    checks = [lambda: structure(stock, built),
              lambda: changed_regions(stock_path, built_path, stock, built),
              lambda: emu_format.check(stock_path, built_path),
              lambda: images(built_path, stock_path),
              lambda: emu_inforow.check(built_path),
              lambda: paint(built_path)]
    for c in checks:
        print('ok  ', c())
    for name, mod, args in (('reels', emu_reel, (stock_path, built_path)), ('modes', emu_modes, (stock_path, built_path)),
                            ('volume', emu_volume, (built_path,)), ('tape', emu_tape, (built_path,))):
        mod.main(*args)                              # these assert internally
        print('ok  ', name)
    print('all checks passed')


if __name__ == '__main__':
    main(*sys.argv[1:3])
