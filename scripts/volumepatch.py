"""Volume screen: the tape in the cassette window follows the volume level (V4.0.0 only).

Stock draws a 60-tick level bar, then reel frame 214 + level % 5 (mirrored when the volume
buttons are swapped). Each of the three copies of that code (overlays 9, 27, 32) is rewritten
to draw, for theme-independent ids:
  the reel frame 214 + level % 5 at (0, 79), always turning the way the tape moves, then
  in Midnight Black only (theme byte [settings + 0x34f] == 1; other themes would index past
  their images), tape-window image for state min(30, level * 131 >> 9) at (107, 79), i.e. the
  player's 31 tape images (reelpatch.py's two slot ranges): level 0 = all tape on the left reel,
  120 = all on the right.
The level bar is gone. The number is drawn afterwards by the unchanged code (layoutpatch.py
moves it above the cassette).

volumepatch.py IN.IMG OUT.IMG
"""
import struct
import sys
from pathlib import Path

from keystone import KS_ARCH_ARM, KS_MODE_THUMB, Ks

sys.path.insert(0, str(Path(__file__).parent))
from emfw import rkcrc32  # noqa: E402

DRAW = 0x306545A
# overlay: (region start, region end = where the stock code continues, state base register,
#           level offset, divide-by-5 magic register, stock bytes of the region)
COPIES = {
    27: (0x307EB04, 0x307EB6A, 'r5', 0x12, 'fp',
         'a87c0024b4eb500f38bf40f2151815d295f85a03002804f0010027d0002807eb840107bf2a22db202d22dc20'
         'e6f793fc601cc4b2a87cb4eb500fe9d395f85a030028a87cabfb00214fea9101c1f1000101eb8101084412d0'
         'c0f1da0080b238220021e6f778fc'),
    9: (0x307EB42, 0x307EBAA, 'fp', 0x12, 'r8',
        '9bf812000024b4eb500f17d29bf85a03002804f001002bd000280aeb840001b207bf2a22db202d22dc20e6f7'
        '75fc601c84b29bf81200b4eb500fe7d39bf85a0300289bf81200a8fb00214fea9101c1f1000101eb81010844'
        '18d0c0f1da0080b238220021e6f758fc'),
    32: (0x307F2AA, 0x307F316, 'fp', 0x1E, 'r7',
         '9bf81e00b4eb500f38bf40f2151917d29bf85a03002804f0010077d0002808eb840001b207bf2a22db202d22'
         'dc20e6f7bff8601c84b29bf81e00b4eb500fe7d39bf85a0300289bf81e00a7fb00214fea9101c1f1000101eb'
         '8101084462d0c0f1da0080b238220021e6f7a2f8'),
}
STRIP_Y, TAPE_X, TAPE_Y, TAPE_BASE, TAPE_LAST = 79, 107, 79, 514, 30
TAPE_SPLIT, TAPE2_BASE = 18, 662      # as reelpatch.py: states 18-30 in slots 993-1005


def source(base, level, magic):
    return f'''
    ldrb.w r0, [{base}, #{level}]
    umull r2, r1, {magic}, r0
    lsr.w r1, r1, #2
    rsb.w r1, r1, #0
    add.w r1, r1, r1, lsl #2
    add   r0, r1                    @ level % 5
    adds  r0, #0xd6                 @ reel frame 214 + n
    movs  r2, #{STRIP_Y}
    movs  r1, #0
    bl    {DRAW}
    ldrb.w r0, [{base}, #0x34f]     @ theme: only Midnight Black has the tape images
    cmp   r0, #1
    bne   done
    ldrb.w r0, [{base}, #{level}]
    movs  r1, #131
    muls  r0, r1, r0
    lsrs  r0, r0, #9                @ level * 31 / 125: 31 states over 0-120
    cmp   r0, #{TAPE_LAST}
    it    hi
    movhi r0, #{TAPE_LAST}
    cmp   r0, #{TAPE_SPLIT}
    it    hs
    addhs r0, #{TAPE2_BASE - TAPE_BASE}
    addw  r0, r0, #{TAPE_BASE}
    movs  r1, #{TAPE_X}
    movs  r2, #{TAPE_Y}
    bl    {DRAW}
done:
'''


def patch(data):
    out = bytearray(data)
    base = struct.unpack_from('<I', data, 0x200)[0]
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    regions = []
    for ovl, (start, end, reg, level, magic, stock) in COPIES.items():
        cload, cexec = struct.unpack_from('<2I', data, 0x208 + ovl * 32)
        o = cload - base + 0x200 + (start - cexec)
        stock = bytes.fromhex(stock)
        assert len(stock) == end - start and bytes(out[o:o + len(stock)]) == stock, f'overlay {ovl}: not stock'
        code = bytes(ks.asm(source(reg, level, magic), start)[0])
        assert len(code) <= end - start, (ovl, len(code))
        code += b'\x00\xbf' * ((end - start - len(code)) // 2)       # nop up to the stock continuation
        out[o:o + len(code)] = code
        regions.append((o, o + len(code)))
    struct.pack_into('<I', out, len(out) - 4, rkcrc32(bytes(out[:-4])))
    return bytes(out), regions


if __name__ == '__main__':
    src, dst = sys.argv[1:3]
    data = Path(src).read_bytes()
    out, regions = patch(data)
    diff = [i for i in range(len(data) - 4) if data[i] != out[i]]
    assert all(any(a <= i < b for a, b in regions) for i in diff), 'bytes changed outside the regions'
    Path(dst).write_bytes(out)
    print(f'volume tape: {len(diff)} code bytes in {len(regions)} overlays, CRC updated -> {dst}')
