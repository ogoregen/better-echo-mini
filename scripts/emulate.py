"""Run the patched firmware code in Unicorn and check what it draws.

Only the overlay under test is loaded. Every jump out of it is a call into firmware code that is
not loaded: it returns at once, with r0 set by a handler where the test needs a value.
"""
import struct

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc, UcError
from unicorn import arm_const as A

import config as C
import layout as L
import reels as R

DRAW, DRAW_KEYED = R.DRAW, 0x30654B0          # draw_image(id, x, y); black-is-transparent blit
TEXT = 0x3063BC0                              # draw_text(box, ?, string, alignment)
FONT = 0x30646EC                              # select font (1: 12 px, else 16 px) -> the previous one
WIDTH = 0x306384E                             # text width
COLOUR = 0x301C6C8                            # current text colour
TAGS = 0x304A970                              # tag strings: title +0x60, artist +0x15e, album +0x25c, genre +0x35a
PROGRESS = 0x301E6FC + 8
RET = 0x30EFFF0                               # return address handed to the code under test
REG = {'r5': A.UC_ARM_REG_R5, 'r7': A.UC_ARM_REG_R7, 'r8': A.UC_ARM_REG_R8, 'fp': A.UC_ARM_REG_R11}


def args(uc, n=3):
    return tuple(uc.reg_read(r) for r in (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3)[:n])


def wstr(uc, p, n=80):
    s = []
    for k in range(n):
        v = struct.unpack('<H', uc.mem_read(p + 2 * k, 2))[0]
        if not v:
            break
        s.append(chr(v) if v >= 0x20 else '.')
    return ''.join(s)


def box(uc, p):
    return struct.unpack('<4h', uc.mem_read(p, 8))


def run(fw, start, stop=(), *, overlay=27, regs=None, mem=None, calls=None, default=None, count=100000):
    """Run from `start` until PC reaches RET or an address in `stop`. calls: {address: handler(uc)
    -> r0 or None}; any other call returns r0 = `default` (None: r0 unchanged). -> the Uc."""
    ex, code = fw.overlay(overlay)
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(0, 0x100000)                   # null-ish pointers read zeros
    uc.mem_map(0x3000000, 0x100000)
    uc.mem_write(ex, code)
    for a, b in (mem or {}).items():
        uc.mem_write(a, b)
    uc.reg_write(A.UC_ARM_REG_SP, 0x30E0000)
    uc.reg_write(A.UC_ARM_REG_LR, RET | 1)
    for r, v in (regs or {}).items():
        uc.reg_write(r, v)
    stops = {RET, *([stop] if isinstance(stop, int) else stop)}
    calls = calls or {}

    def hook(uc, addr, size, _):
        if addr in stops:
            uc.emu_stop()
        elif not ex <= addr < ex + len(code):
            r0 = calls[addr](uc) if addr in calls else default
            if r0 is not None:
                uc.reg_write(A.UC_ARM_REG_R0, r0)
            uc.reg_write(A.UC_ARM_REG_PC, uc.reg_read(A.UC_ARM_REG_LR))
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(start | 1, RET, count=count)
    return uc


def pc(uc):
    return uc.reg_read(A.UC_ARM_REG_PC)


def stack(uc, n):
    """The first n stack arguments of the call being intercepted."""
    return struct.unpack(f'<{n}I', uc.mem_read(uc.reg_read(A.UC_ARM_REG_SP), 4 * n))


def recorder(log, *addrs, tag=None):
    """Handlers that append each call's (tag or address, r0, r1, r2) to log."""
    return {a: (lambda uc, a=a: log.append((tag or a,) + args(uc))) for a in addrs}


# ---------- reels.py ----------

def reel(stock, built):
    """Reel tick: themes 0/2/3/4 draw what stock draws; Midnight Black draws hub tile
    201 + counter % 12 at both hubs and nothing else; the counter steps as stock."""
    state = 0x301E6FC

    def tick(fw, theme, counter, p):
        draws = []
        uc = run(fw, R.HUB_A, R.HUB_CONT, count=500, calls=recorder(draws, DRAW, tag='img'),
                 regs={A.UC_ARM_REG_R5: state, A.UC_ARM_REG_R10: R.SETTINGS},
                 mem={state + 8: struct.pack('<I', p), state + 0x10: struct.pack('<I', counter),
                      R.SETTINGS + 0x34F: bytes([theme])})
        assert pc(uc) == R.HUB_CONT, hex(pc(uc))
        return draws, struct.unpack('<I', uc.mem_read(state + 0x10, 4))[0]
    n = 0
    for theme in range(5):
        for counter in [*range(60), 0x7FFFFFFE, 0xFFFFFFFE]:
            for p in (0, 1, 16, 17, 32, 33, 72, 145, 146, 270, 272, 288, 289, 290, 300, 0xFFFF):
                (sd, sc), (bd, bc) = tick(stock, theme, counter, p), tick(built, theme, counter, p)
                assert bc == sc == (counter + 1) & 0xFFFFFFFF, (theme, counter, bc, sc)
                want = sd if theme != 1 else [('img', 201 + bc % 12, x, C.HUB_TILE_Y) for x in C.HUB_TILE_X]
                assert bd == want, (theme, counter, p, bd, want)
                n += 1
    return f'reel tick: {n} cases, other themes as stock, Midnight Black hub tiles only'


def tape(built):
    """Progress routine hook: Midnight Black draws tape position min(49, p * 177 >> 10) and skips
    the bar; other themes are back at the stock `bhi` with the flags of `cmp.w r0, #0x122`."""
    n = 0
    for theme in range(5):
        for p in [*range(300), 0x122, 0x123, 0xFFFF, 0x7FFFFFFF, 0xFFFFFFFF]:
            draws = []
            uc = run(built, R.TAPE_HOOK, (R.TAPE_RESUME, R.TAPE_DONE), count=200, calls=recorder(draws, DRAW, tag='img'),
                     regs={A.UC_ARM_REG_R0: p}, mem={R.SETTINGS + 0x34F: bytes([theme])})
            if theme == 1:
                s = min(C.TAPE_STATES - 1, (p * R.TAPE_MUL & 0xFFFFFFFF) >> 10)
                want = [('img', C.TAPE_SLOTS[s] - C.MIDNIGHT, C.TAPE_X, C.TAPE_Y)]
                assert pc(uc) == R.TAPE_DONE and draws == want, (p, hex(pc(uc)), draws)
            else:
                r = (p - 0x122) & 0xFFFFFFFF
                nzcv = (r >> 31) << 3 | (r == 0) << 2 | (p >= 0x122) << 1 | (((p ^ 0x122) & (p ^ r)) >> 31) & 1
                assert pc(uc) == R.TAPE_RESUME and not draws, (theme, p, hex(pc(uc)), draws)
                assert uc.reg_read(A.UC_ARM_REG_CPSR) >> 28 == nzcv, (theme, p)
            n += 1
    return f'tape: {n} cases, Midnight Black draws the progress position, other themes resume stock'


def volume(built):
    """Volume screen, all three copies: reel frame 214 + level % 5 at y 79, then in Midnight
    Black the tape for state min(30, level * 131 >> 9); stock code continues after."""
    state, n = 0x30E8000, 0
    for ovl, (start, end, base, level_off, magic, _) in R.VOLUME_COPIES.items():
        for theme in range(5):
            for level in range(121):
                draws = []
                uc = run(built, start, end, overlay=ovl, count=200, calls=recorder(draws, DRAW, tag='img'),
                         regs={REG[base]: state, REG[magic]: 0xCCCCCCCD},
                         mem={state + level_off: bytes([level]), state + 0x34F: bytes([theme])})
                assert pc(uc) == end, (ovl, hex(pc(uc)))
                want = [('img', 214 + level % 5, 0, C.PLAYER_STRIP_Y)]
                if theme == 1:
                    want.append(('img', C.VOLUME_TAPE[min(30, level * 131 >> 9)] - C.MIDNIGHT, C.TAPE_X, C.TAPE_Y))
                assert draws == want, (ovl, theme, level, draws, want)
                n += 1
    return f'volume: {n} cases, reel frame by level, tape by level in Midnight Black'


# ---------- layout.py ----------

def modes(stock, built):
    """Play-mode switch: the same icons in the same order as stock, all at x 267 (loop icons
    y 2, order/shuffle/A-B y 3)."""
    state = 0x30E8000

    def icons(fw, mode, extra):
        draws = []
        run(fw, 0x307ECF4, 0x307ED44, count=200, regs={A.UC_ARM_REG_R5: state},
            calls={**recorder(draws, DRAW, tag='opaque'), **recorder(draws, DRAW_KEYED, tag='keyed')},
            mem={state + 0x6D: bytes([mode]), state + 0x6F: bytes([extra])})
        return draws
    for mode in range(9):
        for extra in range(5):
            a, b = icons(stock, mode, extra), icons(built, mode, extra)
            assert [d[:2] for d in a] == [d[:2] for d in b], (mode, extra, a, b)
            assert all(d[2:] == (267, 2 if d[1] in (0x54, 0x55, 0x56) else 3) for d in b), (mode, extra, b)
    return 'play modes: 45 cases, stock icons in stock order, at x 267'


def format_line(stock, built):
    """Format line, every codec: "CODEC rate bits" (no '|', no bitrate), white, centred in the
    status-bar box; the same quality badge as stock, at (223, 4)."""
    def line(fw, codec, bitrate, rate, bits):
        out = {'img': []}

        def text(uc):
            out['text'] = (wstr(uc, args(uc)[2], 40), box(uc, args(uc)[0]),
                           struct.unpack('<H', uc.mem_read(COLOUR, 2))[0], args(uc, 4)[3])
        run(fw, 0x307C674, count=4000, regs={A.UC_ARM_REG_R0: bitrate, A.UC_ARM_REG_R1: rate, A.UC_ARM_REG_R2: bits},
            mem={0x304AF1C: struct.pack('<I', codec)}, calls={DRAW: lambda uc: out['img'].append(args(uc)), TEXT: text})
        return out
    cases = [(c, 957000, 44100, 16) for c in range(8)] + [(c, 5644800, 2822400, 1) for c in (8, 9)]
    cases += [(0, 320000, 44100, 16), (3, 4608000, 192000, 24), (3, 96000, 48000, 16)]
    for case in cases:
        a, b = line(stock, *case), line(built, *case)
        text, rect, colour, align = b['text']
        assert '|' not in text and 'kbps' not in text and text.split()[2].endswith('bit'), (case, text)
        assert rect == (100, 4, 220, 19) and colour == 0xFFFF and align == 2, (case, b['text'])
        assert [d[0] for d in a['img']] == [d[0] for d in b['img']], (case, a['img'], b['img'])
        assert all(d[1:] == (223, 4) for d in b['img']), (case, b['img'])
    return f'format line: {len(cases)} codecs, clean text, white, centred; stock badges at (223, 4)'


def info_row(built):
    """Artist and album centred on their own lines, no genre; long text goes to the scrollers in
    the same boxes; the album scroller's flag (0xAF) is cleared."""
    scrollers = {0x30644CE: 'artist-scroller', 0x306454C: 'album-scroller', 0x30645E4: 'genre-scroller'}
    artist_box, album_box = (65, 42, 255, 53), (20, 57, 300, 68)
    for tags, char_w, scroll in (({'artist': 'Christophe', 'album': 'Les Paradis Perdus', 'genre': 'Chanson'}, 5, False),
                                 ({'artist': 'A Very Long Artist Name Indeed', 'genre': 'Pop',
                                   'album': 'An Album Title That Will Not Fit Anywhere At All'}, 8, True)):
        d = []
        calls = {WIDTH: lambda uc: len(wstr(uc, args(uc)[0])) * char_w,
                 TEXT: lambda uc: d.append(('static', wstr(uc, args(uc)[2]), box(uc, args(uc)[0]), args(uc, 4)[3])),
                 0x306901E: lambda uc: d.append(('clear-flag', args(uc)[0]))}
        calls.update({a: (lambda uc, k=k: d.append((k, box(uc, args(uc)[0])))) for a, k in scrollers.items()})
        mem = {TAGS + off: (tags[k] + '\0').encode('utf-16-le') for k, off in (('artist', 0x15E), ('album', 0x25C), ('genre', 0x35A))}
        run(built, 0x307CB30, count=20000, mem=mem, calls=calls)
        assert [x for x in d if x[0] == 'static'] == [('static', tags['artist'], artist_box, 2),
                                                      ('static', tags['album'], album_box, 2)], d
        want = [('artist-scroller', artist_box), ('genre-scroller', album_box)] if scroll else []
        assert [x for x in d if x[0].endswith('scroller')] == want, d
        assert ('clear-flag', 0xAF) in d, d
    return 'info row: centred artist and album, no genre, long text scrolls in the same boxes, 0xAF cleared'


def paint(fw, func):
    """Run a whole overlay-27 paint routine with every redraw test answering yes; -> its draws."""
    fields = {0x60: 'TITLE On a Long Road Home', 0x15E: 'ARTIST Christophe',
              0x25C: 'ALBUM Les Paradis Perdus', 0x35A: 'GENRE Chanson'}
    out = []

    font = [None]                                 # 1: the 12 px font, 2: the 16 px one

    def text(uc):
        out.append(('text', box(uc, args(uc)[0]), args(uc, 4)[3] & 3,
                    struct.unpack('<H', uc.mem_read(COLOUR, 2))[0], wstr(uc, args(uc)[2], 60), font[0]))
        return 0

    def set_font(uc):
        old, font[0] = font[0], args(uc)[0]
        return old or 0
    calls = {DRAW: lambda uc: out.append(('img',) + args(uc)) or 0,
             DRAW_KEYED: lambda uc: out.append(('img',) + args(uc)) or 0,
             L.PARTIAL: lambda uc: out.append(('rows',) + args(uc, 4) + stack(uc, 1)) or 0, FONT: set_font,
             TEXT: text, 0x3068FF8: lambda uc: 1, 0x306903C: lambda uc: 1,      # redraw tests: yes
             WIDTH: lambda uc: 6 * len(wstr(uc, args(uc)[0], 60))}
    mem = {TAGS + off: (s + '\0').encode('utf-16-le') for off, s in fields.items()}
    mem[PROGRESS] = struct.pack('<I', 106)
    try:
        run(fw, func, count=400000, mem=mem, calls=calls, default=0)
    except UcError as e:
        raise AssertionError(f'paint {func:#x}: {e}')
    return out


def layouts(built):
    """Album-art and player paint routines draw their text, and the cover, where layout.py puts them."""
    album = paint(built, 0x307D894)
    texts = {d[4].split()[0]: d for d in album if d[0] == 'text'}
    assert {'TITLE', 'ARTIST', 'ALBUM'} <= set(texts), f'album-art layout drew {sorted(texts)}'
    for name, rows in (('TITLE', (41, 56)), ('ARTIST', (84, 99)), ('ALBUM', (104, 119))):       # left-aligned, 16 px font
        d = texts[name]
        assert (d[1], d[2], d[5]) == ((148, rows[0], 305, rows[1]), 0, 2), d
    wipes = sorted(d[2:] for d in album if d[0] == 'img' and d[1] == 0x14B)
    assert wipes == [(148, 41), (148, 84), (148, 104)], f'album-art text wipes at {wipes}'
    # artist and album scroll ticks select the 16 px font (stock: the 12 px one)
    for flag in (1, 0):
        d = []
        calls = {0x306903C: lambda uc: flag, FONT: lambda uc: d.append(('font', args(uc)[0])) or 0,
                 0x3063DF6: lambda uc: d.append(('artist', args(uc, 2)[1])), 0x3063F3E: lambda uc: d.append(('album', args(uc, 2)[1]))}
        uc = run(built, 0x307E22E, 0x307E26E, count=200, calls=calls, default=0,
                 regs={A.UC_ARM_REG_R4: 0x30E8000, A.UC_ARM_REG_R8: 0x30E8000})
        want = [('font', 2), ('artist', 0), ('font', 2), ('album', 0)] if flag else []
        assert pc(uc) == 0x307E26E and d == want, (flag, d)
    # the cover: its loader sets the square the decoder fits it in; the placeholder is drawn twice
    uc = run(built, 0x307CECC, 0x307CF06, count=200)
    square = struct.unpack('<4i', uc.mem_read(0x30233D4, 16))                # h, w, x, y
    assert pc(uc) == 0x307CF06 and square == (126, 126, 8, 22), f'cover square {square}'
    for start, stop in ((0x307CFAC, 0x307CFB8), (0x307E1A2, 0x307E1AE)):
        d = []
        run(built, start, stop, count=20, calls=recorder(d, DRAW))
        assert d == [(DRAW, 0x15F, 8, 22)], f'album-art placeholder: {d}'
    assert 'GENRE' not in texts, 'genre drawn in the album-art layout'
    fmt = [d for d in album if d[0] == 'text' and d[1] == (100, 4, 220, 19)]
    assert fmt and '|' not in fmt[0][4] and fmt[0][3] == 0xFFFF, fmt
    player = paint(built, 0x307E2A8)
    title = [d for d in player if d[0] == 'text' and d[4].startswith('TITLE')]
    assert title and title[0][1] == (8, 22, 311, 37), f'player title: {title}'
    wipe = ('rows', 0x4F, 0, 0, L.TITLE_ROW, L.TITLE_ROWS)
    assert wipe in player and player.index(wipe) < player.index(title[0]), 'title rows not redrawn before the title'
    return 'paint routines: album-art and player layouts draw where intended'


def title(stock, built):
    """Player title, both blocks: the background's title rows are redrawn before the text and no
    patch image is drawn; a title wider than the box scrolls in it over the same rows, with
    stock's string and tick period."""
    area, rows = (8, 22, 311, 37), ('rows', 0x4F, 0, 0, L.TITLE_ROW, L.TITLE_ROWS)
    state, scratch = 0x301E6FC, 0x30E8000

    def block(fw, start, stop, source, string):
        out = []

        def scroll(uc):
            b, at, band, image = args(uc, 4)
            out.append(('scroll', box(uc, b), at, band, image & 0xFFFF, wstr(uc, stack(uc, 2)[0], 120), stack(uc, 2)[1]))
        calls = {DRAW: lambda uc: out.append(('img',) + args(uc)), L.SCROLL_SETUP: scroll,
                 L.PARTIAL: lambda uc: out.append(('rows',) + args(uc, 4) + stack(uc, 1)),
                 TEXT: lambda uc: out.append(('text', box(uc, args(uc)[0]), wstr(uc, args(uc)[2], 120))),
                 0x3068FF8: lambda uc: 1, WIDTH: lambda uc: 6 * len(wstr(uc, args(uc)[0], 120))}
        uc = run(fw, start, stop, count=20000, calls=calls, default=0, mem={source: (string + '\0').encode('utf-16-le')},
                 regs={A.UC_ARM_REG_R4: scratch, A.UC_ARM_REG_R5: state, A.UC_ARM_REG_R7: scratch, A.UC_ARM_REG_R8: 0})
        assert pc(uc) == stop, hex(pc(uc))
        return out
    # block start, the instruction after its text draw, where its title string comes from
    for start, stop, source in ((0x307E76E, 0x307E874, TAGS + 0x60), (0x307E882, 0x307E912, 0x3020380)):
        for string, scrolls in (('Short', False), ('long ' * 15, True)):
            s, b = (block(fw, start, stop, source, string) for fw in (stock, built))
            assert [d for d in s if d[0] != 'scroll'] == [('img', 0x50, 30, 33), ('text', (30, 33, 290, 48), string)], s
            assert [d for d in b if d[0] != 'scroll'] == [rows, ('text', area, string)], b
            was, now = ([d for d in x if d[0] == 'scroll'] for x in (s, b))
            assert len(was) == len(now) == scrolls, (string, was, now)
            if scrolls:
                assert was[0][1:5] == ((30, 33, 290, 48), 30 | 33 << 16, 16 << 16, 0x50), was
                assert now[0][1:5] == (area, 0, L.TITLE_ROW | L.TITLE_ROWS << 16, 0x4F), now
                assert now[0][5:] == was[0][5:] == (string, 30), (was, now)
                assert b.index(rows) < b.index(now[0]) < len(b) - 1, b
    return 'title: both blocks redraw background rows 22-37, long titles scroll over them, no patch image'


def lyrics(stock, built):
    """Album-art lyric block, every line-length case, against stock: the clearing patch at
    (148, 57); all three lines in the 16 px font, left-aligned from x 148; the previous line one
    row at y 66; the current line from y 84 in a box of stock's size (so it wraps as stock does);
    the next line one row, 2 px under the current line's rows, whenever stock draws one. All of
    it stays inside the patch, above the times."""
    state, colour = 0x301E6FC, 0x30E8000
    prev, now, nxt = 0x3021382, 0x3020380, 0x3022382             # previous, current, next line

    def block(fw, widths):
        out, font = [], [None]
        strings = dict(zip((prev, now, nxt), widths))

        def text(uc):
            out.append(('text', box(uc, args(uc)[0]), args(uc, 4)[3] & 3, struct.unpack('<H', uc.mem_read(COLOUR, 2))[0], font[0]))

        def set_font(uc):
            font[0] = args(uc)[0]
        calls = {DRAW: lambda uc: out.append(('img',) + args(uc)), TEXT: text, FONT: set_font,
                 0x3068FF8: lambda uc: 1, WIDTH: lambda uc: strings[args(uc)[0]]}
        uc = run(fw, 0x307DE7C, 0x307E0E6, count=4000, calls=calls, default=0,
                 regs={A.UC_ARM_REG_R4: COLOUR, A.UC_ARM_REG_R8: colour, A.UC_ARM_REG_R9: state},
                 mem={state: b'\1', 0x307B6CC: b'\x70\x47', colour: b'\xff\xff', R.SETTINGS + 0x34F: b'\1',
                      prev: b'x\0', now: b'x\0', nxt: b'x\0'})        # the .lrc parser is stubbed
        assert pc(uc) == 0x307E0E6, hex(pc(uc))
        return out
    sizes = (0, 60, 154, 155, 200, 308, 309, 400, 461, 462, 600)
    for a in sizes:
        for b in sizes:
            rows = 4 if b >= 462 else 3 if b >= 308 else 2 if b > 154 else 1        # stock's row classes
            for c in sizes:
                s, d = block(stock, (a, b, c)), block(built, (a, b, c))
                assert s[0] == ('img', 0x149, 161, 50) and all(t[2:] == (2, t[3], 1) for t in s[1:]), s
                (x0, y0, x1, y1), dim = s[2][1], s[1][3]
                want = [('img', 0x149, 148, 57), ('text', (148, 66, 302, 81), 0, dim, 2),
                        ('text', (148, 84, 148 + x1 - x0, 84 + y1 - y0), 0, 0xFFFF, 2)]
                if len(s) == 4:                     # stock draws no next line under a four-row current line
                    want.append(('text', (148, 86 + 16 * rows, 303, 101 + 16 * rows), 0, dim, 2))
                assert (len(s) == 4) == (rows < 4) and d == want, ((a, b, c), s, d)
                assert max(y + 15 for y in (84 + 16 * (rows - 1), d[-1][1][1])) <= 156, d      # patch bottom
    return f'lyrics: {len(sizes) ** 3} cases, 16 px rows inside the patch, current line wrapped as stock'


def check(stock, built):
    for c in (lambda: format_line(stock, built), lambda: info_row(built), lambda: layouts(built),
              lambda: title(stock, built), lambda: lyrics(stock, built),
              lambda: modes(stock, built), lambda: reel(stock, built), lambda: tape(built),
              lambda: volume(built)):
        print('ok  ', c())
