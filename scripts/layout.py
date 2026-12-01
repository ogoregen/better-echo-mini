"""Layout edits: where the firmware draws text, icons and strips (V4.0.0 only).

Every edit replaces stock bytes at an exec address and is refused if they are not stock.

Player (overlay 27), laid out like a cassette on the player's body:
  title   box x 8-311, y 22-37 (was 30-290, y 33-48), wiped by redrawing the background's rows
  artist  box x 65-255, y 42-53 (the most a `movs` immediate allows on the right)
  album   box x 20-300, y 57-68, drawn by the genre block pointed at the album text; the album
          block only moves the row registers down 15 px and jumps there. Genre is not shown.
  times   y 158, below the invisible progress bar's band (y 152-156); elapsed time x 20 -> 8
  status  format line "FLAC 44kHz 16bit" (spaces, lowercase k, no bitrate), white, centred in
          x 100-220, y 4-19; then quality badge 223, heart 248, play mode 267, battery 288;
          track count from x 59
The progress bar's code still runs (it computes the progress value the tape uses), so its
columns are centred and Midnight Black's track fill becomes black; its images are 1x1.

Album-art layout (ALBUM), volume screen (VOLUME), USB screens (USB), main menu label (MENU),
clock setting (CLOCK) and the core background fill (CORE) are described where they are defined.
"""
from reels import asm

BYTES = {                       # overlay 27 exec address: (stock bytes, new bytes)
    # title line (both title blocks)
    0x307E776: ('2122', '1622'),                # y0 33 -> 22
    0x307E784: ('3020', '2520'),                # y1 48 -> 37
    0x307E89C: ('2122', '1622'),
    0x307E896: ('3020', '2520'),
    # title: x 30-290 -> 8-311 (both title blocks; TITLE below replaces their wipe)
    0x307E774: ('1e21', '0821'),
    0x307E778: ('4ff49170', '40f23710'),
    0x307E88C: ('4ff49170', '40f23710'),
    0x307E894: ('1e21', '0821'),
    # artist line
    0x307CB7C: ('8427', '2a27'),                # row y0 132 -> 42
    0x307CB8E: ('4ff08f08', '4ff03508'),        # row y1 143 -> 53
    0x307CB82: ('3220', '4120'),                # artist x0 50 -> 65
    0x307CB88: ('7620', 'ff20'),                # artist x1 118 -> 255
    0x307CC00: ('0023', '0223'),                # artist centred
    # album block: move the row down 15 px, then go to the genre block
    0x307CC0A: ('00217c4a08464318401c80b222f8', '0f3708f10f08af20ecf704fa53e0'),
    #   adds r7,#15; add.w r8,#15; clear flag 0xAF (the album scroller, which only this block
    #   maintained: a stale flag would tick a ghost line); b genre block
    # genre block draws the album text on its own line
    0x307CCE0: ('b3f85a33', 'b3f85c32'),        # source: genre (+0x35a) -> album (+0x25c)
    0x307CCF4: ('db20', '1420'),                # x0 219 -> 20
    0x307CCFA: ('40f21f10', '40f22c10'),        # x1 287 -> 300
    0x307CD6A: ('0023', '0223'),                # centred
    # elapsed time: x 20 -> 8, matching the total time's 8 px right margin (play icon is gone)
    0x307CE78: ('1426', '0826'),
    # progress bar centred: columns x 20-309 -> 15-304, track rect shifted the same (both paths)
    0x307DB80: ('00f59b72', '00f23112'),        # track x1 +310 -> +305
    0x307DB86: ('1330', '0e30'),                # track x0 +19 -> +14
    0x307DBB6: ('0cf1140c', '0cf10f0c'),        # played columns +20 -> +15
    0x307DC62: ('0cf1140c', '0cf10f0c'),        # remaining columns
    0x307DC90: ('1330', '0e30'),
    0x307E5CC: ('0cf59b72', '0cf23112'),
    0x307E5D2: ('0cf11300', '0cf10e00'),
    0x307E602: ('0cf1140c', '0cf10f0c'),
    0x307E64E: ('0cf1140c', '0cf10f0c'),
    0x307E67C: ('1330', '0e30'),
    # progress bar track (theme 1)
    0x307D092: ('41f2a200', '40f20000'),        # movw r0, #0x10a2 -> #0
    # track count x 66 -> 59: an "xx/xx" count then ends 24 px before the centred format text,
    # mirroring the gap between that text and the loop icon
    0x307C618: ('4227', '3b27'),
    # format line text
    0x307C71E: ('7c24', '2024'),                # '|' after codec -> ' '
    0x307C8D6: ('7c27', '2027'),                # '|' after rate and bits -> ' '
    0x307C8BA: ('4b24', '6b24'),                # 'K' -> 'k'
    0x307C736: ('4ff05a0a', '4ff07a0a'),        # 'Z' -> 'z' (kHz, MHz)
    # bitrate: the string ends after "bit" instead. The first 12 bytes of the bitrate code become
    #   subs r3,#1; movs r7,#0; strh.w r7,[r5,r3,lsl #1]; mov r4,r3; b 0x307ca76 (badge choice)
    0x307C9AE: ('4ff47a77b0fbf7f4b0f57a7f', '013b002725f813701c465de0'),
    # format line box and colour
    0x307CAE2: ('1e20', '6420'),                # x0 30 -> 100
    0x307CAE8: ('7620', '0420'),                # y0 118 -> 4
    0x307CAEE: ('4ff49170', '4ff0dc00'),        # x1 290 -> 220 (box centred on the screen)
    0x307CAF6: ('8520', '1320'),                # y1 133 -> 19
    0x307CB12: ('44f2de41', '4ff6ff71'),        # colour 0x44de (cyan) -> 0xffff (white)
    # right side of the status bar: quality badge 223, heart 248, play mode 267, battery 288
    # (6 px between inks; song things next to the format text, player things at the edge)
    0x307C972: ('4ff07602', '4ff00402'),        # badge (four branches) -> (223, 4)
    0x307C980: ('4ff0fc01', '4ff0df01'),
    0x307CA9A: ('7622', '0422'), 0x307CA9C: ('fc21', 'df21'),
    0x307CAAA: ('7622', '0422'), 0x307CAAC: ('fc21', 'df21'),
    0x307CAB8: ('7622', '0422'), 0x307CABA: ('fc21', 'df21'),
    0x307ECC6: ('7622', '0422'), 0x307ECC8: ('40f21511', '40f2f801'),   # heart -> (248, 4)
    0x307ECE8: ('7622', '0422'), 0x307ECEA: ('40f21511', '40f2f801'),
    # play-mode icons -> x 267, past a `movs` immediate, so the switch is repacked: its tbb table
    # points at shorter cases sharing one `movw r1,#267` before the existing draw call, and the
    # shuffle/A-B overlay borrows the freed bytes. Order/shuffle/A-B also move y 4 -> 3, so
    # their opaque boxes cover the 13 px loop icon under them.
    0x307ED00: ('0e0a12040e0a120495f86f0004225a30da210ae00222da21542006e00222da21562002e00222da215520e6f7c1fb4420eaf754f995f86f0020b15a300422da21',
                '0b090d040b090d0495f86f0003225a3009e0542002e0562000e05520022202e05a3003220ae040f20b11e6f7c1fb4420eaf754f995f86f0020b1f1e740f20b11'),
}


# title wipe (overlay 27, both title blocks). Stock clears the title with patch image 80 (260x17),
# drawn whole before the text and by rows under scrolling text. The wider box has no patch: no
# free slot holds 304x16. Both blocks redraw rows 22-37 of the player background (79) instead,
# the call stock uses for the status bar; the scroller gets the same image and rows.
PARTIAL, WIDTH, SCROLL_SETUP = 0x3064FF6, 0x306384E, 0x3064450
TITLE_ROW, TITLE_ROWS = 22, 16
TITLE_LEN = 78          # each block's bytes from the patch draw through the scroller setup call
TITLE_BLOCKS = {        # start: (title string's pool word, static-text path, stock bytes)
    0x307E7E0: (0x307E944, 0x307E85E,
                '5020e6f73afe5748e5f731f8bdf91410bdf910b0a1eb0b01814230d26bf30f01bdf812b0dff83c91'
                '4ff01e0c6bf31f41cde9009c4ff0500a68f30f024ff0100b04a86bf31f426af30f03e5f711fe'),
    0x307E8A6: (0x307E94C, 0x307E8FC,
                '5020e6f7d7fd2748e4f7ceffbdf91410bdf910b0a1eb0b0188421cd9dff888904ff01e0c6bf30f01'
                'bdf812b068f30f02cde9009c4ff0500a4ff0100804a86bf31f4168f31f426af30f03e5f7aefd'),
}


def _title_src(start, pool, static):
    lit = lambda at: pool - ((start + at + 4) & ~3)         # pc-relative offset of the pool word
    return f'''
    movs  r0, #{TITLE_ROWS}
    str   r0, [sp]
    movs  r0, #0x4f                 @ player background
    movs  r1, #0
    movs  r2, #0
    movs  r3, #{TITLE_ROW}
    bl    {PARTIAL}                 @ redraw the title's rows
    ldr   r0, [pc, #{lit(16)}]
    bl    {WIDTH}
    ldrsh.w r1, [sp, #0x14]
    ldrsh.w r2, [sp, #0x10]
    subs  r1, r1, r2                @ box width
    cmp   r1, r0
    bhs   {static}                  @ the title fits: no scroller
    ldr   r0, [pc, #{lit(36)}]
    movs  r1, #0x1e
    strd  r0, r1, [sp]              @ string, tick period (as stock)
    movs  r1, #0                    @ image at (0, 0)
    movw  r2, #{TITLE_ROW}
    movt  r2, #{TITLE_ROWS}         @ rows to redraw under the text
    movs  r3, #0x4f
    add   r0, sp, #0x10             @ the title box
    bl    {SCROLL_SETUP}
'''


TITLE = {a: (stock, asm(_title_src(a, pool, static), a, TITLE_LEN).hex())
         for a, (pool, static, stock) in TITLE_BLOCKS.items()}


# volume screen, in every overlay that draws it: (overlay, exec address): (stock, new)
VOLUME = {
    (9, 0x307EA94): ('8122', '9322'), (9, 0x307EBEA): ('8122', '9322'),      # "- VOL +" y 129 -> 147
    (27, 0x307EA88): ('8122', '9322'), (27, 0x307EB9E): ('8122', '9322'),
    (32, 0x307F276): ('8122', '9322'),
    # volume number (three digits): y 76 -> 40, centred between the status bar and the cassette
    # (the window shows the tape, which follows the level: reels.py)
    (9, 0x307EC48): ('4c22', '2822'), (9, 0x307EC70): ('4c22', '2822'), (9, 0x307EC92): ('4c22', '2822'),
    (27, 0x307EC1A): ('4c22', '2822'), (27, 0x307EC40): ('4c22', '2822'), (27, 0x307EC60): ('4c22', '2822'),
    (32, 0x307F356): ('4c22', '2822'), (32, 0x307F382): ('4c22', '2822'), (32, 0x307F3A4): ('4c22', '2822'),
    # ... and x 140/154/168 -> 127/141/155, so the number and the static "/120" after it (theme
    # background 526) are centred together on the screen
    (27, 0x307EC1C): ('8c21', '7f21'), (27, 0x307EC42): ('9a21', '8d21'), (27, 0x307EC62): ('a821', '9b21'),
    (9, 0x307EC4A): ('8c21', '7f21'), (9, 0x307EC72): ('9a21', '8d21'), (9, 0x307EC94): ('a821', '9b21'),
    (32, 0x307F358): ('8c21', '7f21'), (32, 0x307F384): ('9a21', '8d21'), (32, 0x307F3A6): ('a821', '9b21'),
}


# USB select and USB DAC screens (overlay 9): the reel strip moves y 53 -> 79, the player's
# reel position (all six draws; the strips are 62 px tall)
USB = {(9, a): ('3522', '4f22') for a in (0x307E2CC, 0x307E3B0, 0x307E3F2, 0x307E42C, 0x307ED28, 0x307ED72)}


# album-art layout (overlay 27, paint routine 0x307d894 and its own copies of the info and
# format routines). The cover (the decoder fits it in a 126 px square, y 22-147) and its
# placeholder move x 17 -> 8, the player's left margin. Title, artist and album are left-aligned
# in x 148-305, the width of the 158 px title patch (644), which wipes all three since the
# lines' own patches are narrower. All three use the larger font: the title at y 41-56, then
# artist and album as a pair at y 84-99 and 104-119. Genre skipped.
# Artist and album in the larger font: the info routine selects it, their scroll wipe takes 16
# rows of the patch, and their scroll ticks select it too (stock passes the flag test's 1, the
# small font, straight on; `cbz` makes room for a `movs`).
# Lyrics replace artist and album, in the larger font too. The stock block (a clearing patch,
# then the previous, current and next line) is laid out for 12 px rows, so with 16 px rows:
#   patch      (148, 57), 159x100: starts under the title, covers both lines, ends above the times
#   previous   one row at y 66, never wrapped (a long one is cut at the box)
#   current    from y 84, up to four rows as stock; a line needing two keeps stock's narrower,
#              balanced box
#   next       one row, 2 px under the current line's last row (y 86 + 16 per row), never wrapped
# The lowest row ends at y 149. Lines are left-aligned from x 148.
# Format line, quality badge (and its erase patch) and heart go to the player's status-bar spots.
ALBUM = {
    0x307CEFC: ('1120', '0820'),                # cover x
    0x307CFAE: ('1121', '0821'),                # placeholder x (both draws)
    0x307E1A4: ('1121', '0821'),
    0x307D128: ('c627', '9427'),                # artist and album x0 198 -> 148
    0x307D138: ('4ff49f70', '40f23110'),        # artist x1 318 -> 305
    0x307D0F2: ('0120', '0220'),                # artist and album: the larger font
    0x307D174: ('0c24', '1024'),                # ... and 16 rows of scroll wipe
    0x307D132: ('3b20', '5420'),                # artist y 59-70 -> 84-99
    0x307D140: ('4620', '6320'),
    0x307D15E: ('4ff4a670', '40f24b10'),
    0x307D186: ('4ff4a67a', '40f24b1a'),
    0x307D1F6: ('40f22518', '40f23118'),        # album x1 293 -> 305
    0x307D202: ('5120', '6820'),                # album y 81-92 -> 104-119
    0x307D20C: ('5c20', '7720'),
    0x307D22A: ('40f24d10', '40f24b10'),
    0x307D25C: ('40f24d1b', '40f24b1b'),
    0x307D290: ('0021', '98e0'),
    0x307D47A: ('7c24', '2024'),
    0x307D492: ('4ff05a0a', '4ff07a0a'),
    0x307D616: ('4b24', '6b24'),
    0x307D632: ('7c27', '2027'),
    0x307D6CE: ('4ff06702', '4ff00402'),
    0x307D6DC: ('40f22711', '40f2df01'),
    0x307D6EA: ('4ff47a77b0fbf7f4b0f57a7f', '013b002725f813701c466ee0'),
    0x307D7F8: ('6722', '0422'),
    0x307D7FA: ('40f22711', '40f2df01'),
    0x307D80A: ('6722', '0422'),
    0x307D80C: ('40f22711', '40f2df01'),
    0x307D81A: ('6722', '0422'),
    0x307D81C: ('40f22711', '40f2df01'),
    0x307D846: ('a320', '6420'),
    0x307D84C: ('7d20', '0420'),
    0x307D852: ('4ff4a070', '4ff0dc00'),
    0x307D85A: ('8c20', '1320'),
    0x307D876: ('44f2de41', '4ff6ff71'),
    0x307DDC4: ('4ff4a070', '40f23110'),        # title x1 320 -> 305
    0x307DDCC: ('a221', '9421'),                # title x0 162 -> 148
    0x307DDCE: ('2b20', '3820'),                # title y 28-43 -> 41-56
    0x307DDD4: ('1c22', '2922'),
    0x307DE70: ('0223', '0023'),                # title left-aligned (artist and album are, as stock)
    # artist and album scroll ticks in the larger font
    0x307E234: ('01280ad1', asm('cbz r0, 0x307e24e; movs r0, #2', 0x307E234).hex()),
    0x307E254: ('01280ad1', asm('cbz r0, 0x307e26e; movs r0, #2', 0x307E254).hex()),
    # lyric block
    0x307DE9A: ('3222', '3922'), 0x307DE9C: ('a121', '9421'),   # patch (161, 50) -> (148, 57)
    0x307DEA6: ('0120', '0220'),                # the larger font
    0x307DEB4: ('4ff0a50b', '4ff0940b'),        # left edge x 165 -> 148
    0x307DF06: ('40f23f10', '40f22e10'), 0x307DF4A: ('4ff4a07a', '40f22f1a'),   # right edges 319/320 -> 302/303
    0x307DF2A: ('0223', '0023'), 0x307DF96: ('0223', '0023'), 0x307E0DC: ('0223', '0023'),     # left-aligned
    0x307DEBA: ('1fd9', '1fe0'),                # previous line: always the one-row box (bls -> b)
    0x307DF00: ('4020', '4220'), 0x307DF0E: ('5620', '5120'),   # ... at y 64-86 -> 66-81
    0x307DF3A: ('5021', '5421'),                # current line: y 80 -> 84
    0x307E0BC: ('0beb6101', '594600bf'),        # ... its balanced two-row box starts at the left edge: mov r1, fp
    # next line: y 82 + 12 per row of the current line -> 86 + 16 per row, one row tall, full width
    0x307E008: ('9dbf09eb4900522101eb80007620',
                asm('ittte ls; addls.w r0, sb, sb; movls r1, #86; addls.w r0, r1, r0, lsl #3; movhi r0, #125', 0x307E008).hex()),
    0x307E01C: ('1630', '0f30'),
    0x307E02E: ('4dd2', '4de0'),                # bhs -> b: never the narrower box
    0x307ECB6: ('5122', '0422'),
    0x307ECB8: ('40f22911', '40f2f801'),
    0x307ECDC: ('5122', '0422'),
    0x307ECDE: ('40f22911', '40f2f801'),
}


# core (overlay 0): the "fill with theme background" routine 0x3063d72, used to wipe scrolling
# text, fills Midnight Black with stock's dark teal 0x10C3; every background here is black
CORE = {(0, 0x3063DAC): ('41f2c300', '40f20000')}


# main menu (overlay 21): theme.py draws the page name into the menu images in Ark 16, so the
# firmware's own label is drawn black: the text colour load before it becomes 0. Glyphs draw
# without a background, and the routine restores the colour at its end.
MENU = {(21, 0x307BFC4): ('0088', '0020')}


# clock setting (overlay 32): the field being edited used the small status-bar digits (604)
# while the others use the large clock digits (592); both use the large ones now
CLOCK = {(32, 0x307F0B6): ('40f22314', '40f21714')}


EDITS = ([(27, a, bytes.fromhex(old), bytes.fromhex(new)) for t in (BYTES, ALBUM, TITLE) for a, (old, new) in t.items()]
         + [(ovl, a, bytes.fromhex(old), bytes.fromhex(new))
            for t in (VOLUME, USB, MENU, CLOCK, CORE) for (ovl, a), (old, new) in t.items()])
