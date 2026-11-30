"""Run the stock and patched reel-frame code from overlay 27 in Unicorn and compare.

emu_reel.py STOCK.IMG PATCHED.IMG
"""
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                               UC_ARM_REG_R5, UC_ARM_REG_R10, UC_ARM_REG_SP)

sys.path.insert(0, str(Path(__file__).parent))
from fwcode import Code  # noqa: E402
import reelpatch as R  # noqa: E402

STATE, SETTINGS = 0x301E6FC, 0x301C0D0


def runner(img):
    c = Code(img)
    ex, buf = c.code(R.OVERLAY)

    def run(theme, counter, progress):
        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        uc.mem_map(0x3000000, 0x100000)
        uc.mem_write(ex, buf)
        uc.mem_write(STATE + 8, struct.pack('<I', progress))
        uc.mem_write(STATE + 0x10, struct.pack('<I', counter))
        uc.mem_write(SETTINGS + 0x34F, bytes([theme]))
        uc.reg_write(UC_ARM_REG_R5, STATE)
        uc.reg_write(UC_ARM_REG_R10, SETTINGS)
        uc.reg_write(UC_ARM_REG_SP, 0x30F0000)
        draws = []

        def hook(uc, addr, size, _):
            if addr == R.DRAW:
                draws.append((uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2)))
                uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
            elif addr == R.CONT:
                uc.emu_stop()
        uc.hook_add(UC_HOOK_CODE, hook)
        uc.emu_start(R.A_ADDR | 1, 0x307F000, count=500)
        assert uc.reg_read(UC_ARM_REG_PC) == R.CONT, hex(uc.reg_read(UC_ARM_REG_PC))
        newc = struct.unpack('<I', uc.mem_read(STATE + 0x10, 4))[0]
        return draws, newc
    return run


def main(stock_img, patched_img):
    stock, patched = runner(stock_img), runner(patched_img)
    checked = 0
    for theme in range(5):
        for counter in list(range(0, 60)) + [0x7FFFFFFE, 0xFFFFFFFE]:
            for p in (0, 1, 16, 17, 32, 33, 72, 145, 146, 270, 272, 288, 289, 290, 300, 0xFFFF):
                sd, sc = stock(theme, counter, p)
                pd, pc = patched(theme, counter, p)
                assert pc == sc == (counter + 1) & 0xFFFFFFFF, (theme, counter, pc, sc)
                if theme != 1:
                    assert pd == sd, (theme, counter, p, pd, sd)
                else:                                   # hub tile at both hubs, no strip, no tape
                    n1 = (counter + 1) & 0xFFFFFFFF
                    tile = 201 + n1 % 12
                    want = [(tile, x, R.HUB_TILE_Y) for x in R.HUB_TILE_X]
                    assert pd == want, (counter, p, pd, want)
                checked += 1
    print(f'{checked} cases: themes 0/2/3/4 identical to stock, theme 1 draws the hub tile at both hubs, counter unchanged')


if __name__ == '__main__':
    main(*sys.argv[1:3])
