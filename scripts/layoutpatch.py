"""Player layout edits, mostly in overlay 27 (V4.0.0 only). Every edit checks the stock bytes first.

Device-scale player layout (the cassette sits where it would on the player's body):
  title   box x 8-311, y 22-37 (was 30-290, y 33-48), wiped by a 304x16 patch (image 453)
  artist  box x 65-255, y 42-53 (the most a `movs` immediate allows on the right)
  album   box x 20-300, y 57-68, drawn by the genre block pointed at the album text
  times   stay at y 158, below the (now invisible) progress bar's band at y 152-156; the
          cassette's reel strip is at y 79 (reelpatch.py)
The album block itself now only moves the row registers down 15 px and jumps to the genre
block. Genre is no longer shown anywhere.

Bottom row: the play/pause icon is gone (images 395/396 are 1x1), and the elapsed time moves
from x 20 to x 8 to mirror the total time's right margin.

Volume screen (overlays 9, 27 and 32, all callers): the swapped "- VOL +" label moves from
y 129 to y 147, under the reels (the theme's background label moves with it); the volume number
moves from y 76 to y 40, above the cassette. The reel frames (at the player's y 79) and the tape
that follows the level are drawn by volumepatch.py, which replaces the level bar.

Progress bar: hidden. Its images (415/416 columns, 512/513 knob, 562 marker) are 1x1 black in
the theme; its code still runs (it computes the progress value reelpatch.py reads), so its
column offsets are centred (x 15-304) and Midnight Black's track fill 0x10a2 becomes black.

Status bar: the format line reads "FLAC 44kHz 16bit". Separators become spaces, KHZ becomes
kHz, and the string now ends after the bit depth (the bitrate code is skipped). It is drawn in
white, centred in box x 100-220, y 4-19, i.e. on the screen's centre. The right side reads
quality badge 223, heart 248, play mode 267, battery 288 (6 px between inks). The track count
starts at x 59, so an "xx/xx" count ends as far left of the format text as the badge starts
right of it. The EQ badge, filter label, SD-card and headphones icons are gone (1x1 images).

Album-art layout (ALBUM), main menu label (MENU), clock setting digits (CLOCK) and the core
background-fill colour (CORE) are described where they are defined below.

USB select / USB DAC (overlay 9): the reel strip moves from y 53 to y 79, like the volume screen.

layoutpatch.py IN.IMG OUT.IMG
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from emfw import rkcrc32  # noqa: E402

OVERLAY = 27
BYTES = {                       # exec address: (stock bytes, new bytes)
    # title line (both title blocks; the patch image is drawn at the same y)
    0x307E776: ('2122', '1622'),                # y0 33 -> 22
    0x307E784: ('3020', '2520'),                # y1 48 -> 37
    0x307E89C: ('2122', '1622'),
    0x307E896: ('3020', '2520'),
    # title: x 30-290 -> 8-311 (both title blocks). Its wipe patch moves from image 80 (393,
    # 260x17, too narrow) to 140: unused image 453, retargeted to a 304x16 black patch
    0x307E774: ('1e21', '0821'),
    0x307E778: ('4ff49170', '40f23710'),
    0x307E7E0: ('5020', '8c20'),
    0x307E814: ('4ff0500a', '4ff08c0a'),
    0x307E88C: ('4ff49170', '40f23710'),
    0x307E894: ('1e21', '0821'),
    0x307E8A6: ('5020', '8c20'),
    0x307E8DA: ('4ff0500a', '4ff08c0a'),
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


# volume screen, in every overlay that draws it: (overlay, exec address): (stock, new)
VOLUME = {
    (9, 0x307EA94): ('8122', '9322'), (9, 0x307EBEA): ('8122', '9322'),      # "- VOL +" y 129 -> 147
    (27, 0x307EA88): ('8122', '9322'), (27, 0x307EB9E): ('8122', '9322'),
    (32, 0x307F276): ('8122', '9322'),
    # volume number (three digits): y 76 -> 40, centred between the status bar and the cassette
    # (the window shows the tape, which follows the level: volumepatch.py)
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
# format routines): laid out like the player. Right panel: title y 22 (level with the cover),
# artist y 42 and album y 59, centred in x 162-318; genre skipped. Both lines wipe with the
# 158 px title patch (644): their own patches are too narrow for the wider boxes. Format line,
# quality badge (and its erase patch) and heart go to the player's status-bar spots.
ALBUM = {
    0x307D128: ('c627', 'a227'),
    0x307D132: ('3b20', '2a20'),
    0x307D140: ('4620', '3520'),
    0x307D15E: ('4ff4a670', '40f24b10'),
    0x307D186: ('4ff4a67a', '40f24b1a'),
    0x307D1BC: ('0023', '0223'),
    0x307D1F6: ('40f22518', '40f23e18'),
    0x307D202: ('5120', '3b20'),
    0x307D20C: ('5c20', '4620'),
    0x307D22A: ('40f24d10', '40f24b10'),
    0x307D25C: ('40f24d1b', '40f24b1b'),
    0x307D286: ('0023', '0223'),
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
    0x307DDCE: ('2b20', '2520'),
    0x307DDD4: ('1c22', '1622'),
    0x307ECB6: ('5122', '0422'),
    0x307ECB8: ('40f22911', '40f2f801'),
    0x307ECDC: ('5122', '0422'),
    0x307ECDE: ('40f22911', '40f2f801'),
}


# tape window (overlay 27), drawn by the progress routine (flag 0x4C: once a second, on track
# change and on full repaint, playing or paused) instead of on every reel tick (reelpatch.py).
# Hook: `cmp.w r0, #0x122` (r0 = progress p, just stored to [r5+8]) -> b.w to code placed in
# the album block's dead remainder (0x307CC18-0x307CCBF; dead because BYTES[0x307CC0A] branches
# past it). Other themes re-run the cmp and return to the stock bhi; theme 1 draws the tape and
# skips the (invisible) bar.
TAPE_HOOK, TAPE_CAVE, TAPE_RESUME, TAPE_DONE = 0x307E5BA, 0x307CC18, 0x307E5BE, 0x307E688
TAPE_CAVE_STOCK = ('13504028f8d3002004eb400300eb010c401cb3f85c3280b222f81c305028f3d3084422f810508620'
                   'adf80800ca20adf80c00adf80a70adf80e8032f8110020b9502269491820e7f700fd6748e6f7f3fd'
                   'bdf90c10bdf908b0a1eb0b0188421ad3dff884914ff01e0c6bf30f01bdf80ab0cde9009c4ff08c0a'
                   '65f30f0202a86bf31f4166f31f426af30f03e7f753fcaf20ecf798f902e0af20ecf7b5f902a90023514a0846e6f780ff')   # 0x307CC18-0x307CCBF, 168 bytes


def _tape_edits():
    import reelpatch as R
    from keystone import KS_ARCH_ARM, KS_MODE_THUMB, Ks
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)

    def cave(table):
        return f"""
        movw  r1, #0xc0d0
        movt  r1, #0x301
        ldrb.w r1, [r1, #0x34f]       @ theme
        cmp   r1, #1
        beq   tape
        cmp.w r0, #0x122              @ the displaced instruction
        b.w   {TAPE_RESUME}           @ stock bhi follows
    tape:
        movs  r1, #{R.TAPE_MUL}
        muls  r0, r1, r0
        lsrs  r0, r0, #10             @ progress -> position 0..{R.TAPE_STATES - 1}
        cmp   r0, #{R.TAPE_STATES - 1}
        it    hi
        movhi r0, #{R.TAPE_STATES - 1}
        movw  r1, #{table & 0xFFFF}
        movt  r1, #{table >> 16}
        ldrh.w r0, [r1, r0, lsl #1]   @ image id of that position
        movs  r1, #{R.TAPE_X}
        movs  r2, #{R.TAPE_Y}
        bl    {R.DRAW}
        b.w   {TAPE_DONE}             @ past the bar
        """
    n = len(bytes(ks.asm(cave(TAPE_CAVE), TAPE_CAVE)[0]))
    table = TAPE_CAVE + n + (n & 1)
    code = bytes(ks.asm(cave(table), TAPE_CAVE)[0])
    code += b'\x00' * (table - TAPE_CAVE - len(code))
    code += b''.join(struct.pack('<H', slot - 313) for slot in R.tape_slots())   # theme-0 ids
    hook = bytes(ks.asm(f'b.w {TAPE_CAVE}', TAPE_HOOK)[0])
    assert len(code) <= len(TAPE_CAVE_STOCK) // 2, len(code)
    return {TAPE_HOOK: ('b0f5917f', hook.hex()), TAPE_CAVE: (TAPE_CAVE_STOCK[:2 * len(code)], code.hex())}


TAPE = _tape_edits()


# core (overlay 0): the "fill with theme background" routine 0x3063d72, used to wipe scrolling
# text, fills Midnight Black with stock's dark teal 0x10C3; every background here is black
CORE = {(0, 0x3063DAC): ('41f2c300', '40f20000')}


# main menu (overlay 21): the page name is drawn into the theme's menu images at 2x (theme.py
# menu_page), so the firmware's own label (its larger font, at stock y 3) is drawn black: the
# text colour load before it becomes 0. Glyphs draw without a background, so nothing shows; the
# routine restores the colour at its end.
MENU = {(21, 0x307BFC4): ('0088', '0020')}


# clock setting (overlay 32): the field being edited used the small status-bar digits (604)
# while the others use the large clock digits (592); both use the large ones now
CLOCK = {(32, 0x307F0B6): ('40f22314', '40f21714')}


def main(src, dst):
    data = bytearray(Path(src).read_bytes())
    base = struct.unpack_from('<I', data, 0x200)[0]
    edits = [((OVERLAY, a), v) for a, v in BYTES.items()] + list(VOLUME.items()) + list(USB.items()) + list(MENU.items()) + list(CLOCK.items()) + list(CORE.items())
    edits += [((OVERLAY, a), v) for a, v in ALBUM.items()]
    edits += [((OVERLAY, a), v) for a, v in TAPE.items()]
    for (ovl, addr), (old, new) in edits:
        cload, cexec = struct.unpack_from('<2I', data, 0x208 + ovl * 32)
        o = cload - base + 0x200 + (addr - cexec)
        old, new = bytes.fromhex(old), bytes.fromhex(new)
        assert len(old) == len(new) and data[o:o + len(old)] == old, f'{hex(addr)}: not stock'
        data[o:o + len(new)] = new
    struct.pack_into('<I', data, len(data) - 4, rkcrc32(bytes(data[:-4])))
    Path(dst).write_bytes(bytes(data))
    print(f'layout patched ({len(edits)} code edits) -> {dst}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
