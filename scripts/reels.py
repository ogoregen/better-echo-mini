"""Cassette animation code (V4.0.0 only): the turning hubs, the tape that follows the song, and
the tape that shows the volume. Midnight Black only; other themes keep stock behaviour.

Hubs (overlay 27, reel tick): stock draws a 320x60 reel strip, frame counter % 12, every tick.
Midnight Black draws only what turns: hub tile counter % 12 (56x56) at both hubs, 6,272 px per
tick against 19,200, at the stock rate. The strip's y moves 55 -> 79 for this theme.

Tape (overlay 27, progress routine: once a second and on every full repaint, paused or not):
a hook at its `cmp.w r0, #0x122` (r0 = progress 0..289) jumps to a cave in the album block's
dead remainder. Midnight Black draws tape position min(49, p * 177 >> 10) from a 50-entry id
table and skips the (invisible) progress bar; other themes re-run the cmp and carry on.

Volume (overlays 9, 27, 32): the level bar block is rewritten to draw reel frame 214 + level % 5
at y 79 (always turning the way the tape moves), then in Midnight Black the tape for state
min(30, level * 131 >> 9) through config.VOLUME_TAPE's two runs.
"""
from keystone import KS_ARCH_ARM, KS_MODE_THUMB, Ks

import config as C

DRAW = 0x306545A                        # draw_image(id, x, y)
SETTINGS = 0x301C0D0                    # theme byte at +0x34f
_ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)


def asm(src, addr, size=None):
    """Assemble at `addr`; pad with nops to `size` bytes."""
    code = bytes(_ks.asm(src, addr)[0])
    if size is not None:
        assert len(code) <= size, f'{addr:#x}: {len(code)} > {size} bytes'
        code += b'\x00\xbf' * ((size - len(code)) // 2)
    return code


# ---------- hubs: overlay 27, reel tick ----------

HUB_A, HUB_A_LEN = 0x307E436, 52        # up to the shared continuation
HUB_B, HUB_B_LEN = 0x307E47A, 64        # up to the literal pool
HUB_CONT = 0x307E46A
MAGIC12 = 0x307E514                     # pool word 0xAAAAAAAB, for / 12
HUB_A_STOCK = bytes.fromhex(
    '2869364a411c29619af84f03042819d0022825d00328'
    'a2fb01204fead000a0eb800001eb800000f1c90026d037220021e6f7f8ff')
HUB_B_STOCK = bytes.fromhex(
    'a2fb0120c008a0eb800001eb8000c0f1d40035220021e6f7e3ffe9e7'
    'a2fb0120c008a0eb800001eb8000c93035220021e6f7d6ffdce7'
    '36220021e6f7d1ffd7e7')

# A: tick counter, frame n = counter % 12 and strip y, for every theme; theme 0 draws here
HUB_A_SRC = f'''
    ldr   r1, [r5, #0x10]
    adds  r1, #1
    str   r1, [r5, #0x10]           @ tick counter, as stock
    ldr   r2, [pc, #{MAGIC12 - ((HUB_A + 6 + 4) & ~3)}]
    umull r2, r3, r2, r1
    lsrs  r3, r3, #3                @ counter / 12
    ldrb.w r0, [sl, #0x34f]         @ theme
    movs  r2, #0x37                 @ y for theme 0
    cmp   r0, #1
    it    eq
    moveq r2, #{C.PLAYER_STRIP_Y}
    sub.w r3, r3, r3, lsl #2
    add.w r3, r1, r3, lsl #2        @ r3 = counter % 12
    movs  r1, #0                    @ x
    cbnz  r0, {HUB_B}
    add.w r3, r3, #0xc9             @ theme 0: frame 201 + n
draw:
    mov   r0, r3
    bl    {DRAW}
'''
# B: themes 1-4 (r0 = theme, r3 = n, r2 = y, r1 = 0); theme 1 draws hub tile 201 + n at both hubs
HUB_B_SRC = f'''
    cmp   r0, #1
    bne   others
    adds  r3, #0xc9
    push  {{r3, lr}}
    mov   r0, r3
    movs  r1, #{C.HUB_TILE_X[0]}
    movs  r2, #{C.HUB_TILE_Y}
    bl    {DRAW}
    pop   {{r0, r3}}                @ r0 = the tile id again
    movs  r1, #{C.HUB_TILE_X[1]}
    movs  r2, #{C.HUB_TILE_Y}
    bl    {DRAW}
    b     {HUB_CONT}
others:
    cmp   r0, #4
    ite   eq
    rsbeq.w r3, r3, #0xd4           @ theme 4: 212 - n
    addne r3, #0xc9                 @ themes 2/3: 201 + n
    movs  r2, #0x35                 @ y 53 for themes 2 and 4
    cmp   r0, #3
    it    eq
    moveq r2, #0x36                 @ y 54 for theme 3
    b     DRAW_SHARED
'''


def _hub_edits():
    a = asm(HUB_A_SRC, HUB_A, HUB_A_LEN)
    draw = HUB_A + a.find(bytes.fromhex('1846'))             # `mov r0, r3; bl draw`, shared
    b = asm(HUB_B_SRC.replace('DRAW_SHARED', hex(draw)), HUB_B, HUB_B_LEN)
    return [(27, HUB_A, HUB_A_STOCK, a), (27, HUB_B, HUB_B_STOCK, b)]


# ---------- tape: overlay 27, progress routine ----------

TAPE_HOOK, TAPE_CAVE, TAPE_RESUME, TAPE_DONE = 0x307E5BA, 0x307CC18, 0x307E5BE, 0x307E688
TAPE_MUL = 177                          # p * 177 >> 10: progress 0..289 -> 0..49
TAPE_CAVE_STOCK = bytes.fromhex(        # 0x307cc18-0x307ccbf, dead since layout.py's album edit
    '13504028f8d3002004eb400300eb010c401cb3f85c3280b222f81c305028f3d3084422f810508620'
    'adf80800ca20adf80c00adf80a70adf80e8032f8110020b9502269491820e7f700fd6748e6f7f3fd'
    'bdf90c10bdf908b0a1eb0b0188421ad3dff884914ff01e0c6bf30f01bdf80ab0cde9009c4ff08c0a'
    '65f30f0202a86bf31f4166f31f426af30f03e7f753fcaf20ecf798f902e0af20ecf7b5f902a90023514a0846e6f780ff')


def _tape_cave(table):
    last = C.TAPE_STATES - 1
    return f'''
    movw  r1, #{SETTINGS & 0xFFFF}
    movt  r1, #{SETTINGS >> 16}
    ldrb.w r1, [r1, #0x34f]         @ theme
    cmp   r1, #1
    beq   tape
    cmp.w r0, #0x122                @ the displaced instruction
    b.w   {TAPE_RESUME}             @ stock bhi follows
tape:
    movs  r1, #{TAPE_MUL}
    muls  r0, r1, r0
    lsrs  r0, r0, #10
    cmp   r0, #{last}
    it    hi
    movhi r0, #{last}
    movw  r1, #{table & 0xFFFF}
    movt  r1, #{table >> 16}
    ldrh.w r0, [r1, r0, lsl #1]     @ image id of that position
    movs  r1, #{C.TAPE_X}
    movs  r2, #{C.TAPE_Y}
    bl    {DRAW}
    b.w   {TAPE_DONE}               @ past the bar
'''


def _tape_edits():
    n = len(asm(_tape_cave(TAPE_CAVE), TAPE_CAVE))
    table = TAPE_CAVE + n + (n & 1)
    code = asm(_tape_cave(table), TAPE_CAVE).ljust(table - TAPE_CAVE, b'\0')
    code += b''.join((slot - C.MIDNIGHT).to_bytes(2, 'little') for slot in C.TAPE_SLOTS)   # theme-0 ids
    assert len(code) <= len(TAPE_CAVE_STOCK)
    return [(27, TAPE_HOOK, bytes.fromhex('b0f5917f'), asm(f'b.w {TAPE_CAVE}', TAPE_HOOK)),
            (27, TAPE_CAVE, TAPE_CAVE_STOCK[:len(code)], code)]


# ---------- volume: overlays 9, 27, 32 ----------

VOLUME_LAST = len(C.VOLUME_TAPE) - 1                                     # 31 states
VOLUME_SPLIT = next(k for k in range(1, VOLUME_LAST + 1) if C.VOLUME_TAPE[k] != C.VOLUME_TAPE[k - 1] + 1)
VOLUME_BASE = C.VOLUME_TAPE[0] - C.MIDNIGHT                              # states 0-17: base + s
VOLUME_BASE2 = C.VOLUME_TAPE[VOLUME_SPLIT] - C.MIDNIGHT - VOLUME_SPLIT   # states 18-30: base2 + s
assert C.VOLUME_TAPE == [C.MIDNIGHT + (VOLUME_BASE if s < VOLUME_SPLIT else VOLUME_BASE2) + s
                         for s in range(VOLUME_LAST + 1)]
# overlay: (region start, end = where stock continues, state register, level offset,
#           register holding the /5 magic, stock bytes of the region)
VOLUME_COPIES = {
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


def _volume_src(base, level, magic):
    return f'''
    ldrb.w r0, [{base}, #{level}]
    umull r2, r1, {magic}, r0
    lsr.w r1, r1, #2
    rsb.w r1, r1, #0
    add.w r1, r1, r1, lsl #2
    add   r0, r1                    @ level % 5
    adds  r0, #0xd6                 @ reel frame 214 + n
    movs  r2, #{C.PLAYER_STRIP_Y}
    movs  r1, #0
    bl    {DRAW}
    ldrb.w r0, [{base}, #0x34f]     @ theme: only Midnight Black has the tape images
    cmp   r0, #1
    bne   done
    ldrb.w r0, [{base}, #{level}]
    movs  r1, #131
    muls  r0, r1, r0
    lsrs  r0, r0, #9                @ level * 31 / 125
    cmp   r0, #{VOLUME_LAST}
    it    hi
    movhi r0, #{VOLUME_LAST}
    cmp   r0, #{VOLUME_SPLIT}
    it    hs
    addhs r0, #{VOLUME_BASE2 - VOLUME_BASE}
    addw  r0, r0, #{VOLUME_BASE}
    movs  r1, #{C.TAPE_X}
    movs  r2, #{C.TAPE_Y}
    bl    {DRAW}
done:
'''


def _volume_edits():
    return [(ovl, start, bytes.fromhex(stock), asm(_volume_src(base, level, magic), start, end - start))
            for ovl, (start, end, base, level, magic, stock) in VOLUME_COPIES.items()]


EDITS = _hub_edits() + _tape_edits() + _volume_edits()          # (overlay, address, stock, new)
