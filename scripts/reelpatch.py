"""Progress-driven reels for the Midnight Black theme (HIFIEC40.IMG, V4.0.0 only).

Stock overlay 27 picks the cassette reel frame as `counter % 12` (+201, themed by the image
lookup) and draws a 320x60 strip each tick. In theme 1 (Midnight Black) this block draws only
what turns: hub tile 201 + counter % 12 (56x56, slots 514-525) at (26, 81) and (238, 81),
6,272 px per tick against stock's 19,200. Themes 0, 2, 3 and 4 keep the stock frame logic.

The tape window is drawn by the progress routine instead (layoutpatch.py TAPE), once a second
and on every full repaint, paused or not. Its state = min(30, p * 107 >> 10) from the progress
value p (0..289); the 31 images sit in Cherry Blossom's slots 827-844 (states 0-17, passed as
514 + state) and 993-1005 (states 18-30, passed as 662 + state); theme 1 adds 313. The tape
constants below are shared with layoutpatch.py and volumepatch.py.

reelpatch.py IN.IMG OUT.IMG   (writes the patch and recomputes the CRC)
"""
import struct
import sys
from pathlib import Path

from keystone import KS_ARCH_ARM, KS_MODE_THUMB, Ks

sys.path.insert(0, str(Path(__file__).parent))
from emfw import rkcrc32  # noqa: E402

OVERLAY = 27
A_ADDR, A_LEN = 0x307E436, 52          # up to the shared continuation at 0x307e46a
B_ADDR, B_LEN = 0x307E47A, 64          # up to the literal pool at 0x307e4ba
CONT = 0x307E46A
DRAW = 0x306545A                       # draw_image(id, x, y)
MAGIC12 = 0x307E514                    # pool word 0xAAAAAAAB, used for /12

# Stock bytes of both pieces in V4.0.0; the patch refuses to touch anything else.
STOCK_A = bytes.fromhex(
    '2869364a411c29619af84f030428' '19d0' '0228' '25d0' '0328'
    'a2fb01204fead000a0eb800001eb800000f1c900' '26d0' '3722' '0021' 'e6f7f8ff')
STOCK_B = bytes.fromhex(
    'a2fb0120c008a0eb800001eb8000c0f1d40035220021e6f7e3ffe9e7'
    'a2fb0120c008a0eb800001eb8000c9303522' '0021e6f7d6ffdce7'
    '36220021e6f7d1ffd7e7')

HUB_TILE_X, HUB_TILE_Y = (26, 238), 81   # theme.py HUB_TILE_X; tile y = hub y 109 - 28
TAPE_X, TAPE_Y, TAPE_BASE, TAPE_LAST = 107, 79, 514, 30
TAPE_SPLIT, TAPE2_BASE = 18, 662   # states 18-30: 662 + s -> Cherry Blossom slots 993-1005 (+313)

# The player's tape has 50 positions (one 106x60 image each, all in Cherry Blossom's slots).
# The volume screen (volumepatch.py, overlays 9/27/32, which cannot reach overlay 27's table)
# uses 31 of them through the two contiguous ranges above; they sit at evenly spread positions
# of the 50, and the 19 other slots fill the gaps. Player code: layoutpatch.py TAPE (a table).
VOLUME_TAPE = list(range(827, 845)) + list(range(993, 1006))
EXTRA_TAPE = list(range(694, 702)) + [704, 768, 774, 848, 900, 903, 954, 955, 973, 977, 982]
TAPE_STATES = len(VOLUME_TAPE) + len(EXTRA_TAPE)            # 50
TAPE_MUL = 177                      # p * 177 >> 10: progress 0..289 -> 0..49


def tape_slots():
    """Slot of each of the TAPE_STATES positions, in order."""
    n, v = TAPE_STATES, len(VOLUME_TAPE)
    slots = [None] * n
    for k in range(v):
        slots[round(k * (n - 1) / (v - 1))] = VOLUME_TAPE[k]
    extra = iter(EXTRA_TAPE)
    return [s if s is not None else next(extra) for s in slots]
HUB_Y1 = 79                    # theme 1 reel strip y (device-scale layout; stock 55)

# A: counter, frame number (counter % 12) and y for every theme
A_SRC = f'''
    ldr   r1, [r5, #0x10]
    adds  r1, #1
    str   r1, [r5, #0x10]           @ tick counter, as stock
    ldr   r2, [pc, #{MAGIC12 - ((A_ADDR + 6 + 4) & ~3)}]   @ 0xAAAAAAAB
    umull r2, r3, r2, r1
    lsrs  r3, r3, #3                @ counter / 12
    ldrb.w r0, [sl, #0x34f]         @ theme
    movs  r2, #0x37                 @ y for theme 0
    cmp   r0, #1
    it    eq
    moveq r2, #{HUB_Y1}             @ theme 1: strip lower (device-scale layout)
    sub.w r3, r3, r3, lsl #2
    add.w r3, r1, r3, lsl #2        @ r3 = counter % 12
    movs  r1, #0                    @ x
    cbnz  r0, {B_ADDR}
    add.w r3, r3, #0xc9             @ theme 0: frame 201 + n
draw:
    mov   r0, r3
    bl    {DRAW}
'''
# B: themes 1-4.  r0 = theme, r3 = counter % 12, r2 = y, r1 = 0.
# Theme 1 draws only what turns: hub tile 201 + n at both hubs (56x56, slots 514-525). The tape
# window is drawn once a second by the progress routine instead (layoutpatch.py TAPE).
B_SRC = f'''
    cmp   r0, #1
    bne   others
    adds  r3, #0xc9                 @ hub tile 201 + n
    push  {{r3, lr}}
    mov   r0, r3
    movs  r1, #{HUB_TILE_X[0]}
    movs  r2, #{HUB_TILE_Y}
    bl    {DRAW}                    @ left hub
    pop   {{r0, r3}}                @ r0 = the tile id again
    movs  r1, #{HUB_TILE_X[1]}
    movs  r2, #{HUB_TILE_Y}
    bl    {DRAW}                    @ right hub
    b     {CONT}
others:
    cmp   r0, #4
    ite   eq
    rsbeq.w r3, r3, #0xd4           @ theme 4: 212 - n
    addne r3, #0xc9                 @ themes 2/3: 201 + n
    movs  r2, #0x35                 @ y 53 for themes 2 and 4
    cmp   r0, #3
    it    eq
    moveq r2, #0x36                 @ y 54 for theme 3
    b     DRAW_LABEL
'''


def draw_offset(a):
    """Offset of `mov r0, r3; bl draw` in piece A (the shared draw call)."""
    o = a.find(bytes.fromhex('1846'))
    assert o > 0 and a[o + 2:o + 4] != b'', 'draw call not found'
    return o


def assemble(src, addr, maxlen):
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    enc, _ = ks.asm(src, addr)
    code = bytes(enc)
    assert len(code) <= maxlen, f'{hex(addr)}: {len(code)} > {maxlen} bytes'
    return code + b'\x00\xbf' * ((maxlen - len(code)) // 2)        # pad with nop


def patch(data):
    base, n = struct.unpack_from('<II', data, 0x200)
    e = struct.unpack_from('<8I', data, 0x208 + OVERLAY * 32)
    cload, cexec = e[0], e[1]
    off = lambda a: cload - base + 0x200 + (a - cexec)
    a = assemble(A_SRC, A_ADDR, A_LEN)
    b = assemble(B_SRC.replace('DRAW_LABEL', hex(A_ADDR + draw_offset(a))), B_ADDR, B_LEN)
    out = bytearray(data)
    for addr, stock, new in ((A_ADDR, STOCK_A, a), (B_ADDR, STOCK_B, b)):
        o = off(addr)
        assert bytes(out[o:o + len(stock)]) == stock, f'unexpected stock bytes at {hex(addr)} (not V4.0.0?)'
        out[o:o + len(new)] = new
    struct.pack_into('<I', out, len(out) - 4, rkcrc32(bytes(out[:-4])))
    return bytes(out), (off(A_ADDR), a), (off(B_ADDR), b)


if __name__ == '__main__':
    src, dst = sys.argv[1:3]
    data = Path(src).read_bytes()
    out, pa, pb = patch(data)
    diff = [i for i in range(len(data) - 4) if data[i] != out[i]]
    allowed = set(range(pa[0], pa[0] + len(pa[1]))) | set(range(pb[0], pb[0] + len(pb[1])))
    assert set(diff) <= allowed, 'bytes changed outside the two pieces'
    Path(dst).write_bytes(out)
    print(f'patched {len(diff)} code bytes, CRC updated -> {dst}')
