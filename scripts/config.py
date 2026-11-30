"""Build settings shared by build.sh, pack.py and verify.py."""

# Image entries allowed to shrink in place (theme.py writes smaller images there).
#   Midnight Black: 514-525 hub tiles; the 50 tape positions (reelpatch.tape_slots, Cherry Blossom);
#   415-416 / 512-513 / 562 progress bar; 504-511 / 574-578 EQ badge and filter label;
#   395-396 play icon; 536-539 SD and headphones; 405-407 A-B; 453 title wipe patch.
#   Other themes: their EQ badge, filter label and SD icon.
RETARGET = ('514-525,827-844,993-1005,694-701,704-704,768-768,774-774,848-848,900-900,903-903,954-955,973-973,977-977,982-982,415-416,504-511,574-578,395-396,536-539,512-513,562-562,405-407,'
            '453-453,191-198,261-265,223-224,817-824,887-891,849-850,1443-1450,1513-1517,1475-1476,'
            '1130-1137,1200-1204,1162-1163')

# Images the firmware redraws a fixed band of rows from (core 0x3064ff6 reads h - row rows with no
# lower bound into a 1 KB stack buffer): shrinking them below that band smashes the stack.
# Theme-0 ids; every theme has them at its offset. Value = minimum height (None: never shrink).
PARTIAL_DRAW = {213: 52, 122: None, 79: None}     # volume bg rows 42-51; list bg; player bg
THEME_OFFSETS = (0, 313, 626, 939, 1252)


def retarget_ids():
    ids = set()
    for span in RETARGET.split(','):
        lo, hi = map(int, span.split('-'))
        ids |= set(range(lo, hi + 1))
    return ids


def check_retarget(index, length, w, h):
    assert w * h * 2 <= length, f'image {index}: {w}x{h} needs more bytes than its slot'
    for off in THEME_OFFSETS:
        base = index - off
        if base in PARTIAL_DRAW:
            need = PARTIAL_DRAW[base]
            assert need is not None and h >= need, \
                f'image {index} (theme id {base}) is partially redrawn by fixed rows: may not shrink to {w}x{h}'
