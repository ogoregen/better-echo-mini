"""Run the player's format-line routine (overlay 27, 0x307c674) in Unicorn, stock vs patched.

emu_format.py STOCK.IMG PATCHED.IMG
Prints the string handed to the text drawer (codes < 0x20 shown as '·'), its box and colour,
and every image drawn (the quality badge).
"""
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                               UC_ARM_REG_R3, UC_ARM_REG_SP)

sys.path.insert(0, str(Path(__file__).parent))
from fwcode import Code  # noqa: E402

FN, CODEC, COLOUR = 0x307C674, 0x304AF1C, 0x301C6C8
DRAW_IMG, DRAW_TEXT = 0x306545A, 0x3063BC0
STUBS = {0x30646EC}
RET = 0x30EFFF0


def runner(img):
    c = Code(img)
    ex, buf = c.code(27)

    def run(codec, bitrate, rate, bits):
        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        uc.mem_map(0x3000000, 0x100000)
        uc.mem_write(ex, buf)
        uc.mem_write(CODEC, struct.pack('<I', codec))
        uc.reg_write(UC_ARM_REG_SP, 0x30E0000)
        uc.reg_write(UC_ARM_REG_LR, RET | 1)
        uc.reg_write(UC_ARM_REG_R0, bitrate)
        uc.reg_write(UC_ARM_REG_R1, rate)
        uc.reg_write(UC_ARM_REG_R2, bits)
        out = {'images': [], 'text': None}

        def hook(uc, addr, size, _):
            if addr == DRAW_IMG:
                out['images'].append(tuple(uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)))
            elif addr == DRAW_TEXT:
                rect = struct.unpack('<4h', uc.mem_read(uc.reg_read(UC_ARM_REG_R0), 8))
                p = uc.reg_read(UC_ARM_REG_R2)
                chars = []
                for k in range(40):
                    v = struct.unpack('<H', uc.mem_read(p + 2 * k, 2))[0]
                    if v == 0:
                        break
                    chars.append(chr(v) if v >= 0x20 else '·')
                colour = struct.unpack('<H', uc.mem_read(COLOUR, 2))[0]
                out['text'] = (''.join(chars), rect, hex(colour), 'centred' if uc.reg_read(UC_ARM_REG_R3) == 2 else f'mode {uc.reg_read(UC_ARM_REG_R3)}')
            elif addr == RET:
                uc.emu_stop()
                return
            else:
                return
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        uc.hook_add(UC_HOOK_CODE, hook)

        def stub(uc, addr, size, _):
            if addr in STUBS:
                uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        uc.hook_add(UC_HOOK_CODE, stub)
        uc.emu_start(FN | 1, RET, count=4000)
        return out
    return run


BADGES = {'lossy': 320}


def check(stock, patched):
    """Every codec: clean "CODEC rate bits" text (no '|', no bitrate), white, centred in the
    status-bar box; the same badge as stock at (223, 4)."""
    s, p = runner(stock), runner(patched)
    cases = [(c, 957000, 44100, 16) for c in range(0, 8)] + [(c, 5644800, 2822400, 1) for c in (8, 9)]
    cases += [(0, 320000, 44100, 16), (3, 4608000, 192000, 24), (3, 96000, 48000, 16)]
    for case in cases:
        a, b = s(*case), p(*case)
        text, box, colour, align = b['text']
        assert '|' not in text and 'kbps' not in text and text.split()[2].endswith('bit'), (case, text)
        assert box == (100, 4, 220, 19) and colour == '0xffff' and align == 'centred', (case, b['text'])
        assert [i[0] for i in a['images']] == [i[0] for i in b['images']], (case, a['images'], b['images'])
        assert all(i[1:] == (223, 4) for i in b['images']), (case, b['images'])
    return f'format line: {len(cases)} codec cases clean, centred, white; badges as stock at (223, 4)'


def main(stock, patched):
    s, p = runner(stock), runner(patched)
    cases = [(c, 957000, 44100, 16) for c in range(0, 8)] + [(c, 5644800, 2822400, 1) for c in (8, 9)]
    cases += [(0, 320000, 44100, 16), (3, 4608000, 192000, 24), (3, 96000, 48000, 16)]
    for case in cases:
        a, b = s(*case), p(*case)
        print(f'codec {case[0]} rate {case[2]} bits {case[3]} kbps {case[1] // 1000}')
        print(f'   stock  : {a["text"]}  badge {a["images"]}')
        print(f'   patched: {b["text"]}  badge {b["images"]}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
