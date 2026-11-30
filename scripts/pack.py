"""Write theme PNGs into a stock image and verify the result.

pack.py STOCK.IMG PNG_DIR OUT.IMG [--retarget FIRST-LAST[,FIRST-LAST...]]
Each PNG_DIR/NNNN.png replaces image NNNN in place (same size required). Entries in the
--retarget range may instead be shrunk to the PNG's size (pixel offset unchanged).
"""
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from config import check_retarget  # noqa: E402
from emfw import Firmware, rkcrc32  # noqa: E402

stock_path, png_dir, out_path = sys.argv[1:4]
retarget = set()
if '--retarget' in sys.argv:
    for span in sys.argv[sys.argv.index('--retarget') + 1].split(','):
        lo, hi = map(int, span.split('-'))
        retarget |= set(range(lo, hi + 1))
fw = Firmware(stock_path)
stock = bytes(fw.data)
allowed = np.zeros(len(stock), bool)
pngs = sorted(Path(png_dir).glob('[0-9][0-9][0-9][0-9].png'))
for p in pngs:
    e = fw.r26[int(p.stem)]
    im = Image.open(p)
    if im.size != (e['w'], e['h']) and e['index'] in retarget:
        check_retarget(e['index'], e['length'], *im.size)
        t = fw.table + e['index'] * 16
        allowed[t:t + 12] = True
        fw.retarget(e, *im.size)
    fw.put(e, im)
    a = fw.p5_off + e['offset']
    allowed[a:a + e['w'] * e['h'] * 2] = True
allowed[-4:] = True
fw.save(out_path)

# verify
out = Path(out_path).read_bytes()
assert len(out) == len(stock), 'size changed'
diff = np.frombuffer(out, np.uint8) != np.frombuffer(stock, np.uint8)
assert not (diff & ~allowed).any(), 'bytes changed outside image pixels'
assert out[:0x200] == stock[:0x200] and out[0x1F8:0x200] == b'RKnanoFW'
fe = struct.unpack_from('<I', out, 0x1F4)[0]
assert out[fe:fe + 0x200] == out[:0x200], 'header copy'
assert struct.unpack('<I', out[-4:])[0] == rkcrc32(out[:-4]), 'crc'
fw2 = Firmware(out_path)
for p in pngs:
    e = fw2.r26[int(p.stem)]
    want = np.asarray(Image.open(p).convert('RGB')).astype(int)
    got = np.asarray(fw2.get(e)).astype(int)
    assert np.abs(want - got).max() <= 8, f'readback {p.stem}'   # RGB565 rounding
print(f'{len(pngs)} images packed, {int(diff.sum())} bytes changed, all checks passed -> {out_path}')
