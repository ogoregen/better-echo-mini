"""Run a whole player paint routine (overlay 27) in Unicorn and list what it draws.

emu_paint.py IMG [FUNC]       FUNC: 0x307d894 album-art layout (default), 0x307e2a8 cassette
Calls outside overlay 27 are stubbed; redraw-flag tests answer "yes", so every element is
drawn once. Tag fields hold sample strings. Prints each image draw (id, x, y) and text draw
(box, alignment, colour, string).
"""
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc, UcError
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                               UC_ARM_REG_R3, UC_ARM_REG_SP)

sys.path.insert(0, str(Path(__file__).parent))
from fwcode import Code  # noqa: E402

TAGS = 0x304A970
FIELDS = {0x60: 'TITLE On a Long Road Home', 0x15E: 'ARTIST Christophe', 0x25C: 'ALBUM Les Paradis Perdus',
          0x35A: 'GENRE Chanson'}
IMG = {0x306545A: 'img', 0x30654B0: 'img-keyed'}
BG = 0x3064FBE
TEXT = 0x3063BC0
STR = 0x30647BC
YES = {0x3068FF8, 0x306903C}
WIDTH = 0x306384E
COLOUR = 0x301C6C8
RET = 0x30EFFF0


def run(img, func, fields=FIELDS):
    ex, buf = Code(img).code(27)
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(0x3000000, 0x100000)
    uc.mem_map(0, 0x100000)                 # null-ish pointers read zeros
    uc.mem_write(ex, buf)
    for off, s in fields.items():
        uc.mem_write(TAGS + off, (s + '\0').encode('utf-16-le'))
    uc.mem_write(0x301E6FC + 8, struct.pack('<I', 106))          # progress
    uc.reg_write(UC_ARM_REG_SP, 0x30E0000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    out = []

    def string(p):
        cs = []
        for k in range(60):
            v = struct.unpack('<H', uc.mem_read(p + 2 * k, 2))[0]
            if not v:
                break
            cs.append(chr(v) if v >= 0x20 else '.')
        return ''.join(cs)

    def hook(uc, addr, size, _):
        if addr == RET:
            uc.emu_stop()
            return
        if ex <= addr < ex + len(buf):
            return
        r = [uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        ret = 0
        if addr in IMG:
            out.append(('img', r[0], r[1], r[2]))
        elif addr == BG:
            out.append(('bg', r[0]))
        elif addr == TEXT:
            box = struct.unpack('<4h', uc.mem_read(r[0], 8))
            col = struct.unpack('<H', uc.mem_read(COLOUR, 2))[0]
            out.append(('text', box, r[3] & 3, hex(col), string(r[2])))
        elif addr == STR:
            sp = uc.reg_read(UC_ARM_REG_SP)
            mode, sid = struct.unpack('<2I', uc.mem_read(sp, 8))
            out.append(('string', (r[0], r[1], r[0] + r[2] - 1, r[1] + r[3] - 1), mode, hex(sid)))
        elif addr in YES:
            ret = 1
        elif addr == WIDTH:
            ret = 6 * len(string(r[0]))
        uc.reg_write(UC_ARM_REG_R0, ret)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    uc.hook_add(UC_HOOK_CODE, hook)
    try:
        uc.emu_start(func | 1, RET, count=400000)
    except UcError as e:
        out.append(('error', str(e), hex(uc.reg_read(UC_ARM_REG_PC))))
    return out


if __name__ == '__main__':
    func = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x307D894
    for d in run(sys.argv[1], func):
        print(d)
