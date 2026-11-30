"""Build the themed firmware from FiiO's stock V4.0.0 image, then verify it.

build.py STOCK.IMG OUT.IMG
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


def main(stock, out):
    fw = Firmware(stock)
    images = theme.render(fw)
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
    print(f'{len(images)} images, both fonts, {len(reels.EDITS) + len(layout.EDITS)} code edits -> {out}')
    verify.main(stock, out)


if __name__ == '__main__':
    main(*sys.argv[1:3])
