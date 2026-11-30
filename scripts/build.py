"""Build the themed firmware from FiiO's stock V4.0.0 image, then verify it.

build.py STOCK.IMG OUT.IMG [ACCENT]
ACCENT: a body colour (black, gold, blue, pink) or a hex colour like 4cc3ea. Default: black.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import config  # noqa: E402
import fonts  # noqa: E402
import layout  # noqa: E402
import reels  # noqa: E402
import theme  # noqa: E402
import verify  # noqa: E402
from firmware import Firmware  # noqa: E402


def accent_rgb(s):
    if s in theme.ACCENTS:
        return theme.ACCENTS[s]
    try:
        r, g, b = bytes.fromhex(s.removeprefix('#'))
    except ValueError:
        sys.exit(f'accent {s!r}: use {", ".join(theme.ACCENTS)} or a hex colour like 4cc3ea')
    if (r >> 3, g >> 2, b >> 3) == (31, 0, 0):      # RGB565 0xF800: see-through in dialogs
        sys.exit(f'accent {s!r}: pure red is the firmware\'s transparency key, pick a shade off it')
    return r, g, b


def main(stock, out, accent='black'):
    rgb = accent_rgb(accent)
    fw = Firmware(stock)
    images = theme.render(fw, rgb)
    for i, img in images.items():
        e = fw.images[i]
        if img.size != (e['w'], e['h']):
            config.check_retarget(i, e['length'], *img.size)
            fw.retarget(i, *img.size)
        fw.put(i, img)
    fonts.apply(fw)
    for edit in reels.EDITS + layout.EDITS:
        fw.edit(*edit)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    fw.save(out)
    print(f'{len(images)} images, accent #{bytes(rgb).hex()}, both fonts, '
          f'{len(reels.EDITS) + len(layout.EDITS)} code edits -> {out}')
    verify.main(stock, out)


if __name__ == '__main__':
    main(*sys.argv[1:4])
