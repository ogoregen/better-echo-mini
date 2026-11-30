"""Run the rewritten volume-screen code (all three copies) in Unicorn for every level.

emu_volume.py PATCHED.IMG
Each copy must draw reel frame 214 + level % 5 at (0, 79), then (Midnight Black only) the tape
image for state s = min(30, level * 131 >> 9) at (107, 79): id 514 + s for s < 18, else 662 + s;
and continue where stock does.
"""
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn import arm_const as A

sys.path.insert(0, str(Path(__file__).parent))
from fwcode import Code  # noqa: E402
import volumepatch as V  # noqa: E402

REG = {'r5': A.UC_ARM_REG_R5, 'fp': A.UC_ARM_REG_R11, 'r8': A.UC_ARM_REG_R8, 'r7': A.UC_ARM_REG_R7}
STATE = 0x30E8000


def run(img, ovl, level, theme=1):
    start, end, base, off, magic, _ = V.COPIES[ovl]
    ex, buf = Code(img).code(ovl)
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(0x3000000, 0x100000)
    uc.mem_write(ex, buf)
    uc.mem_write(STATE + off, bytes([level]))
    uc.mem_write(STATE + 0x34F, bytes([theme]))
    uc.reg_write(REG[base], STATE)
    uc.reg_write(REG[magic], 0xCCCCCCCD)
    uc.reg_write(A.UC_ARM_REG_SP, 0x30E0000)
    draws = []

    def hook(uc, addr, size, _):
        if addr == V.DRAW:
            draws.append(tuple(uc.reg_read(r) for r in (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2)))
            uc.reg_write(A.UC_ARM_REG_PC, uc.reg_read(A.UC_ARM_REG_LR))
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(start | 1, end, count=200)
    assert uc.reg_read(A.UC_ARM_REG_PC) == end, hex(uc.reg_read(A.UC_ARM_REG_PC))
    return draws


def main(img):
    n = 0
    for ovl in V.COPIES:
        for theme in range(5):
            for level in range(0, 121):
                want = [(214 + level % 5, 0, 79)]
                if theme == 1:
                    s = min(30, level * 131 >> 9)
                    want.append(((514 if s < 18 else 662) + s, 107, 79))
                got = run(img, ovl, level, theme)
                assert got == want, (ovl, theme, level, got, want)
                n += 1
    print(f'{n} cases (3 overlays x 5 themes x levels 0-120): reel frame by level % 5; tape by level '
          'in Midnight Black only; stock continuation reached')
    print('tape state by level:', {lv: min(30, lv * 131 >> 9) for lv in (0, 4, 30, 60, 90, 116, 120)})


if __name__ == '__main__':
    main(sys.argv[1])
