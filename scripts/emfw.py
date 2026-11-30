"""Echo Mini (RKnano, HIFIECxx.IMG) image resources: list, dump, and in-place repaint.

Pixel bytes are rewritten in place. An entry may also be shrunk (`retarget`: width, height and
length; the offset stays), never grown. File size and header stay identical to stock, and the
Rockchip CRC is recomputed, so the result passes the same checks the official image does.
"""
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

META_SIZE = 108


class Firmware:
    def __init__(self, path):
        self.data = bytearray(Path(path).read_bytes())
        d = self.data
        if d[0x1F8:0x200] != b'RKnanoFW':
            raise ValueError('not an RKnano image')
        self.p5_off, self.p5_size = struct.unpack_from('<II', d, 0x14C)
        p5 = bytes(d[self.p5_off:self.p5_off + self.p5_size])
        r = p5.find(b'ROCK26IMAGERES')
        count = struct.unpack_from('<I', p5, r + 16)[0]
        start = r + 32
        self.table = self.p5_off + start          # absolute offset of the 16-byte entries
        self.r26 = []
        for i in range(count):
            w, h, x, y, length, off = struct.unpack_from('<HHHHII', p5, start + i * 16)
            self.r26.append(dict(index=i, w=w, h=h, x=x, y=y, length=length, offset=off))
        # BMP filenames live in a 108-byte metadata table; find it by the first image's offset.
        first = struct.pack('<I', self.r26[0]['offset'])
        pos = 0
        while True:
            pos = p5.find(first, pos)
            if pos < 0:
                raise ValueError('metadata table not found')
            m = pos - 20
            if m >= 0 and p5[m + 32:m + 96].split(b'\0')[0].endswith(b'.BMP'):
                break
            pos += 1
        names = {}
        while m + META_SIZE <= len(p5):
            nm = p5[m + 32:m + 96].split(b'\0')[0]
            if not nm.endswith(b'.BMP'):
                break
            off = struct.unpack_from('<I', p5, m + 20)[0]
            names.setdefault(off, []).append(nm.decode())
            m += META_SIZE
        for e in self.r26:
            e['names'] = names.get(e['offset'], [])
            e['name'] = e['names'][0] if e['names'] else f"UNNAMED_{e['index']}"

    def _abs(self, e):
        return self.p5_off + e['offset']

    def get(self, e):
        n = e['w'] * e['h']
        a = self._abs(e)
        px = np.frombuffer(bytes(self.data[a:a + n * 2]), dtype='>u2').reshape(e['h'], e['w'])
        rgb = np.empty((e['h'], e['w'], 3), np.uint8)
        rgb[..., 0] = ((px >> 11) & 0x1F) * 255 // 31
        rgb[..., 1] = ((px >> 5) & 0x3F) * 255 // 63
        rgb[..., 2] = (px & 0x1F) * 255 // 31
        return Image.fromarray(rgb, 'RGB')

    def put(self, e, img):
        img = img.convert('RGB')
        if img.size != (e['w'], e['h']):
            raise ValueError(f"{e['index']} {e['name']}: need {e['w']}x{e['h']}, got {img.size}")
        a = np.asarray(img).astype(np.uint16)
        px = ((a[..., 0] >> 3) << 11) | ((a[..., 1] >> 2) << 5) | (a[..., 2] >> 3)
        raw = px.astype('>u2').tobytes()
        o = self._abs(e)
        self.data[o:o + len(raw)] = raw

    def retarget(self, e, w, h):
        """Shrink an entry to w x h in place: same pixel offset, smaller recorded size."""
        assert w * h * 2 <= e['length'], (e['index'], w, h)
        struct.pack_into('<HHHHI', self.data, self.table + e['index'] * 16, w, h, 0, 0, w * h * 2)
        e.update(w=w, h=h, x=0, y=0, length=w * h * 2)

    def save(self, path):
        d = self.data
        fe = struct.unpack_from('<I', d, 0x1F4)[0]
        assert d[fe:fe + 0x200] == d[:0x200], 'header copy mismatch'
        struct.pack_into('<I', d, len(d) - 4, rkcrc32(bytes(d[:-4])))
        Path(path).write_bytes(bytes(d))


def dump(img_path, out_dir):
    fw = Firmware(img_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / 'index.tsv', 'w') as f:
        f.write('index\tname\tw\th\tx\ty\toffset\tshared_with\n')
        for e in fw.r26:
            shared = [o['index'] for o in fw.r26 if o['offset'] == e['offset'] and o is not e]
            f.write(f"{e['index']}\t{e['name']}\t{e['w']}\t{e['h']}\t{e['x']}\t{e['y']}\t{e['offset']:#x}\t{','.join(map(str, shared))}\n")
            fw.get(e).save(out / f"{e['index']:04d}_{e['name'].removesuffix('.BMP')}.png")
    print(len(fw.r26), 'images')



def _rkcrc_table():
    t = []
    for i in range(256):
        c = i << 24
        for _ in range(8):
            c = ((c << 1) ^ 0x04C10DB7) if c & 0x80000000 else (c << 1)
        t.append(c & 0xFFFFFFFF)
    return np.array(t, dtype=np.uint32)


def rkcrc32(data):
    """Rockchip CRC32 (poly 0x04C10DB7, init 0, MSB-first, no reflection)."""
    t = _rkcrc_table().tolist()
    crc = 0
    for b in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ t[((crc >> 24) ^ b) & 0xFF]
    return crc


if __name__ == '__main__':
    dump(sys.argv[1], sys.argv[2])
