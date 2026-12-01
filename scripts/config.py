"""Which image slots hold what, and the screen positions the code draws them at.

Image ids are absolute. A theme's ids are the theme-0 id plus its offset; Midnight Black (the
theme the art replaces, settings byte 0x34f == 1) is +313.
"""
THEME_OFFSETS = (0, 313, 626, 939, 1252)
MIDNIGHT = 313
MIDNIGHT_BLOCK = range(380, 693)

# player cassette (reels.py draws these, theme.py renders them)
PLAYER_STRIP_Y = 79                     # reel strip y (stock 55)
HUB_SLOTS = range(514, 526)             # 12 hub tiles, 5 deg apart
HUB_TILE, HUB_TILE_X, HUB_TILE_Y = 56, (26, 238), 81
TAPE_X, TAPE_Y, TAPE_W, TAPE_H = 107, 79, 106, 60

# The tape window has 50 positions, one image each, in Cherry Blossom's slots (that theme is
# given up). The volume screen's code (three overlays) can only add an offset to the level, so
# 31 of them sit in two contiguous runs at evenly spread positions; 19 other slots fill the gaps.
VOLUME_TAPE = list(range(827, 845)) + list(range(993, 1006))
EXTRA_TAPE = list(range(694, 702)) + [704, 768, 774, 848, 900, 903, 954, 955, 973, 977, 982]
TAPE_STATES = len(VOLUME_TAPE) + len(EXTRA_TAPE)


def _tape_slots():
    n, v = TAPE_STATES, len(VOLUME_TAPE)
    slots = [None] * n
    for k in range(v):
        slots[round(k * (n - 1) / (v - 1))] = VOLUME_TAPE[k]
    extra = iter(EXTRA_TAPE)
    return [s if s is not None else next(extra) for s in slots]


TAPE_SLOTS = _tape_slots()              # slot of each position, in order

# Midnight Black images shrunk to 1x1 so their draws show nothing: progress bar columns, knob,
# erase patch and marker; EQ badge and filter label; play/pause; SD card; headphones and eraser
HIDDEN = [415, 416, 512, 513, 562, *range(504, 512), *range(574, 579), 395, 396, *range(536, 540)]
AB_ICONS = [405, 406, 407]              # A-B badges, 36 -> 16 px wide
LIST_TEXT_PATCH = 453                   # theme-0 id 140: every list's row text box and scroll wipe
# every other theme: EQ badge, filter label and SD icon (theme-0 ids), 1x1 in its bar colour
OTHER_HIDDEN = [*range(191, 199), *range(261, 266), 223, 224]

DIALOG_KEYED = (387, 388, 391, 455)     # dialogs whose stock art uses the 0xF800 transparency key

RETARGET = set(HUB_SLOTS) | set(TAPE_SLOTS) | set(HIDDEN) | set(AB_ICONS) | {
    i + off for off in (0, 626, 939, 1252) for i in OTHER_HIDDEN}

# Images the core redraws a fixed band of rows from (0x3064ff6 reads h - row rows, no lower
# bound, into a 1 KB stack buffer): shrinking them below that band smashes the stack.
# Theme-0 id: minimum height (None: may not shrink). Volume bg rows 42-51; list bg; player bg
# (rows 0-19 and the title's 22-37); list text patch (rows 5-20 wipe a row's scrolling text, and
# its width is the row's text box).
PARTIAL_DRAW = {213: 52, 122: None, 79: None, 140: None}


def check_retarget(i, length, w, h):
    assert i in RETARGET, f'image {i}: may not change size'
    assert w * h * 2 <= length, f'image {i}: {w}x{h} needs more bytes than its slot'
    for off in THEME_OFFSETS:
        need = PARTIAL_DRAW.get(i - off, 0)
        assert need is not None and h >= need, f'image {i}: partly redrawn by fixed rows, may not shrink to {w}x{h}'
