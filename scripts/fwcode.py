"""Read-only helpers for the Echo Mini code part: overlay table and disassembly."""
import struct
import sys
from pathlib import Path

import capstone

BASE = 0x03050000


class Code:
    def __init__(self, img_path):
        self.d = Path(img_path).read_bytes()
        base, n = struct.unpack_from('<II', self.d, 0x200)
        assert base == BASE, hex(base)
        self.ovl = []
        for i in range(n):
            e = struct.unpack_from('<8I', self.d, 0x208 + i * 32)
            self.ovl.append(dict(zip(('cload', 'cexec', 'clen', 'dload', 'dexec', 'dlen', 'bexec', 'blen'), e)))
        self.md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB | capstone.CS_MODE_MCLASS)
        self.md.detail = False

    def off(self, load):
        return load - BASE + 0x200

    def code(self, i):
        o = self.ovl[i]
        return o['cexec'], self.d[self.off(o['cload']):self.off(o['cload']) + o['clen']]

    def disasm(self, i, start=None, count=None):
        ex, buf = self.code(i)
        a = start or ex
        out = []
        while a < ex + len(buf):
            got = False
            for ins in self.md.disasm(buf[a - ex:], a):
                out.append(ins); got = True
                a = ins.address + ins.size
                if count and len(out) >= count:
                    return out
            if not got or a < ex + len(buf):
                a += 2              # skip undecodable halfword (data in code)
        return out


if __name__ == '__main__':
    c = Code(sys.argv[1])
    for i, o in enumerate(c.ovl):
        print(i, {k: hex(v) for k, v in o.items()})
