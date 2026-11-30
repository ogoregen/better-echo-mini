"""Run the player's artist/album/genre routine (overlay 27, 0x307cb30) in Unicorn.

emu_inforow.py STOCK.IMG PATCHED.IMG
Records each text draw: which string, box, alignment, and whether it went to a scroller.
"""
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                               UC_ARM_REG_R3, UC_ARM_REG_SP)

sys.path.insert(0, str(Path(__file__).parent))
from fwcode import Code  # noqa: E402

FN, TAGS, RET = 0x307CB30, 0x304A970, 0x30EFFF0
TEXT, WIDTH = 0x3063BC0, 0x306384E
SCROLLERS = {0x30644CE: 'artist-scroller', 0x306454C: 'album-scroller', 0x30645E4: 'genre-scroller'}
STUBS = {0x30646EC, 0x3064662, 0x3068FDC}
CLEAR_FLAG = 0x306901E
FIELDS = {'artist': 0x15E, 'album': 0x25C, 'genre': 0x35A}


def runner(img):
    c = Code(img)
    ex, buf = c.code(27)

    def run(tags, char_w=5):
        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        uc.mem_map(0x3000000, 0x100000)
        uc.mem_write(ex, buf)
        for k, off in FIELDS.items():
            uc.mem_write(TAGS + off, (tags[k] + '\0').encode('utf-16-le'))
        uc.reg_write(UC_ARM_REG_SP, 0x30E0000)
        uc.reg_write(UC_ARM_REG_LR, RET | 1)
        draws = []

        def string(p):
            out = []
            for k in range(80):
                v = struct.unpack('<H', uc.mem_read(p + 2 * k, 2))[0]
                if not v:
                    break
                out.append(chr(v))
            return ''.join(out)

        def hook(uc, addr, size, _):
            if addr == RET:
                uc.emu_stop()
                return
            if addr == WIDTH:
                uc.reg_write(UC_ARM_REG_R0, len(string(uc.reg_read(UC_ARM_REG_R0))) * char_w)
            elif addr == TEXT:
                rect = struct.unpack('<4h', uc.mem_read(uc.reg_read(UC_ARM_REG_R0), 8))
                draws.append(('static', string(uc.reg_read(UC_ARM_REG_R2)), rect, uc.reg_read(UC_ARM_REG_R3)))
            elif addr in SCROLLERS:
                rect = struct.unpack('<4h', uc.mem_read(uc.reg_read(UC_ARM_REG_R0), 8))
                draws.append((SCROLLERS[addr], '', rect, None))
            elif addr == CLEAR_FLAG:
                draws.append(('clear-flag', hex(uc.reg_read(UC_ARM_REG_R0)), None, None))
            elif addr not in STUBS:
                return
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        uc.hook_add(UC_HOOK_CODE, hook)
        uc.emu_start(FN | 1, RET, count=20000)
        return draws
    return run


SHORT = {'artist': 'Christophe', 'album': 'Les Paradis Perdus', 'genre': 'Chanson'}
LONG = {'artist': 'A Very Long Artist Name Indeed', 'album': 'An Album Title That Will Not Fit Anywhere At All',
        'genre': 'Pop'}
ARTIST_BOX, ALBUM_BOX = (65, 42, 255, 53), (20, 57, 300, 68)


def check(patched):
    """The layoutpatch.py info row: artist and album centred on their own lines, no genre; long
    text goes to the scrollers with the same boxes; the album scroller's flag (0xAF) is cleared."""
    p = runner(patched)
    for tags, char_w, scroll in ((SHORT, 5, False), (LONG, 8, True)):
        d = p(tags, char_w)
        static = [x for x in d if x[0] == 'static']
        assert static == [('static', tags['artist'], ARTIST_BOX, 2), ('static', tags['album'], ALBUM_BOX, 2)], d
        scrollers = [(x[0], x[2]) for x in d if x[0].endswith('scroller')]
        want = [('artist-scroller', ARTIST_BOX), ('genre-scroller', ALBUM_BOX)] if scroll else []
        assert scrollers == want, d
        assert ('clear-flag', '0xaf', None, None) in d, d
    return 'info row: centred artist/album, no genre, long text scrolls in the same boxes, 0xAF cleared'


def main(stock, patched):
    s, p = runner(stock), runner(patched)
    for tags in ({'artist': 'Christophe', 'album': 'Les Paradis Perdus', 'genre': 'Chanson'},
                 {'artist': 'A Very Long Artist Name Indeed', 'album': 'An Album Title That Will Not Fit Anywhere At All',
                  'genre': 'Pop'}):
        print(tags)
        for label, r in (('stock', s), ('patched', p)):
            print(f'  {label}:')
            for d in r(tags):
                print('    ', d)


if __name__ == '__main__':
    main(*sys.argv[1:3])
