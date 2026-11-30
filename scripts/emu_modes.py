"""Run the player's play-mode icon switch (overlay 27, 0x307ecf4-0x307ed44) in Unicorn.

emu_modes.py STOCK.IMG PATCHED.IMG
For every mode byte [+0x6d] (0-8) and overlay byte [+0x6f] (0-4), the patched build must draw
the same images in the same order, at x 267 (loop y 2, order/shuffle/A-B y 3).
"""
import sys
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R5, UC_ARM_REG_SP

sys.path.insert(0, str(Path(__file__).parent))
from fwcode import Code  # noqa: E402

START, END = 0x307ECF4, 0x307ED44
DRAWS = {0x306545A: 'opaque', 0x30654B0: 'keyed'}
STUBS = {0x3068FDC}
STATE = 0x30E8000


def runner(img):
    ex, buf = Code(img).code(27)

    def run(mode, extra):
        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        uc.mem_map(0x3000000, 0x100000)
        uc.mem_write(ex, buf)
        uc.mem_write(STATE + 0x6D, bytes([mode]))
        uc.mem_write(STATE + 0x6F, bytes([extra]))
        uc.reg_write(UC_ARM_REG_R5, STATE)
        uc.reg_write(UC_ARM_REG_SP, 0x30E0000)
        calls = []

        def hook(uc, addr, size, _):
            if addr in DRAWS:
                calls.append((DRAWS[addr],) + tuple(uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)))
            elif addr not in STUBS:
                return
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        uc.hook_add(UC_HOOK_CODE, hook)
        uc.emu_start(START | 1, END, count=200)
        return calls
    return run


def main(stock, patched):
    s, p = runner(stock), runner(patched)
    n = 0
    for mode in range(9):
        for extra in range(5):
            a, b = s(mode, extra), p(mode, extra)
            assert [c[:2] for c in a] == [c[:2] for c in b], (mode, extra, a, b)
            for c in b:
                assert c[2] == 267 and c[3] == (2 if c[1] in (0x54, 0x55, 0x56) else 3), (mode, extra, b)
            n += 1
            if extra in (0, 2):
                print(f'mode {mode} overlay {extra}: stock {a}  patched {b}')
    print(f'{n} cases: same images in the same order, all at x 267')


if __name__ == '__main__':
    main(*sys.argv[1:3])
