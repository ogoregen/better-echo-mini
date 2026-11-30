"""Run the tape hook in the progress routine (overlay 27, layoutpatch.py TAPE) in Unicorn.

emu_tape.py PATCHED.IMG
Theme 1: draws tape position min(49, p * 177 >> 10) (its slot from reelpatch.tape_slots) at
(107, 79) and continues past the bar.
Other themes: back at the stock `bhi` with the flags of the displaced `cmp.w r0, #0x122`.
"""
import sys
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn import arm_const as A

sys.path.insert(0, str(Path(__file__).parent))
from fwcode import Code  # noqa: E402
import layoutpatch as L  # noqa: E402
import reelpatch as R  # noqa: E402

SETTINGS = 0x301C0D0


def run(img, theme, p):
    ex, buf = Code(img).code(27)
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(0x3000000, 0x100000)
    uc.mem_write(ex, buf)
    uc.mem_write(SETTINGS + 0x34F, bytes([theme]))
    uc.reg_write(A.UC_ARM_REG_SP, 0x30E0000)
    uc.reg_write(A.UC_ARM_REG_R0, p)
    draws = []

    def hook(uc, addr, size, _):
        if addr == R.DRAW:
            draws.append(tuple(uc.reg_read(r) for r in (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2)))
            uc.reg_write(A.UC_ARM_REG_PC, uc.reg_read(A.UC_ARM_REG_LR))
        elif addr in (L.TAPE_RESUME, L.TAPE_DONE):
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(L.TAPE_HOOK | 1, 0x307F000, count=200)
    return uc.reg_read(A.UC_ARM_REG_PC), uc.reg_read(A.UC_ARM_REG_CPSR) >> 28, draws


def main(img):
    n = 0
    for theme in range(5):
        for p in list(range(0, 300)) + [0x122, 0x123, 0xFFFF, 0x7FFFFFFF, 0xFFFFFFFF]:
            pc, nzcv, draws = run(img, theme, p)
            if theme == 1:
                s = min(R.TAPE_STATES - 1, (p * R.TAPE_MUL & 0xFFFFFFFF) >> 10)
                tid = R.tape_slots()[s] - 313
                assert pc == L.TAPE_DONE and draws == [(tid, R.TAPE_X, R.TAPE_Y)], (p, hex(pc), draws)
            else:
                r = (p - 0x122) & 0xFFFFFFFF                # cmp r0, #0x122
                want = ((r >> 31) << 3) | ((r == 0) << 2) | ((p >= 0x122) << 1) | \
                       ((((p ^ 0x122) & (p ^ r)) >> 31) & 1)
                assert pc == L.TAPE_RESUME and not draws and nzcv == want, (theme, p, hex(pc), nzcv, want)
            n += 1
    print(f'{n} cases: theme 1 draws the progress tape and skips the bar; other themes resume stock with its flags')


if __name__ == '__main__':
    main(sys.argv[1])
