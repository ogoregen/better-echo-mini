"""FiiO Snowsky Echo Mini firmware image (RKnano HIFIEC40.IMG, V4.0.0).

Everything is rewritten in place: image pixels, image table entries (shrunk, never grown), font
glyphs and code. File size and header stay as stock; save() recomputes the Rockchip CRC.
"""
import struct
from pathlib import Path

import numpy as np
from PIL import Image

CODE_BASE = 0x3050000


class Firmware:
    def __init__(self, path):
        self.data = d = bytearray(Path(path).read_bytes())
        if d[0x1F8:0x200] != b'RKnanoFW':
            raise ValueError(f'{path}: not an RKnano firmware image')
        res_off, res_size = struct.unpack_from('<II', d, 0x14C)
        res = d.find(b'ROCK26IMAGERES', res_off, res_off + res_size)
        count = struct.unpack_from('<I', d, res + 16)[0]
        self.pixels = res_off                       # image offsets are relative to this
        self.table = res + 32                       # 16-byte entries: w, h, x, y, length, offset
        self.images = [dict(zip(('w', 'h', 'x', 'y', 'length', 'offset'),
                                struct.unpack_from('<4H2I', d, self.table + 16 * i))) for i in range(count)]
        assert struct.unpack_from('<I', d, 0x200)[0] == CODE_BASE

    def image(self, i):
        e = self.images[i]
        px = np.frombuffer(self.data, '>u2', e['w'] * e['h'], self.pixels + e['offset']).reshape(e['h'], e['w'])
        rgb = np.empty((e['h'], e['w'], 3), np.uint8)
        rgb[..., 0] = ((px >> 11) & 0x1F) * 255 // 31
        rgb[..., 1] = ((px >> 5) & 0x3F) * 255 // 63
        rgb[..., 2] = (px & 0x1F) * 255 // 31
        return Image.fromarray(rgb, 'RGB')

    def put(self, i, img):
        e = self.images[i]
        assert img.size == (e['w'], e['h']), f"image {i}: need {e['w']}x{e['h']}, got {img.size}"
        a = np.asarray(img.convert('RGB')).astype(np.uint16)
        px = ((a[..., 0] >> 3) << 11) | ((a[..., 1] >> 2) << 5) | (a[..., 2] >> 3)
        o = self.pixels + e['offset']
        self.data[o:o + px.size * 2] = px.astype('>u2').tobytes()

    def retarget(self, i, w, h):
        """Shrink image i to w x h: same pixel offset, smaller recorded size."""
        e = self.images[i]
        assert w * h * 2 <= e['length'], (i, w, h)
        struct.pack_into('<4HI', self.data, self.table + 16 * i, w, h, 0, 0, w * h * 2)
        e.update(w=w, h=h, x=0, y=0, length=w * h * 2)

    def overlay(self, n):
        """-> (exec address, code bytes) of code overlay n."""
        load, exe, size = struct.unpack_from('<3I', self.data, 0x208 + 32 * n)
        o = load - CODE_BASE + 0x200
        return exe, bytes(self.data[o:o + size])

    def code_offset(self, n, addr):
        load, exe = struct.unpack_from('<2I', self.data, 0x208 + 32 * n)
        return load - CODE_BASE + 0x200 + addr - exe

    def edit(self, n, addr, old, new):
        """Replace stock bytes `old` at exec address `addr` of overlay n."""
        o = self.code_offset(n, addr)
        assert len(old) == len(new), hex(addr)
        assert self.data[o:o + len(old)] == old, f'overlay {n} {addr:#x}: not the stock V4.0.0 bytes'
        self.data[o:o + len(new)] = new

    def save(self, path):
        d = self.data
        copy = struct.unpack_from('<I', d, 0x1F4)[0]
        assert d[copy:copy + 0x200] == d[:0x200], 'header copy'
        struct.pack_into('<I', d, len(d) - 4, rkcrc32(d[:-4]))
        Path(path).write_bytes(d)


def _crc_table():
    t = []
    for i in range(256):
        c = i << 24
        for _ in range(8):
            c = ((c << 1) ^ 0x04C10DB7) if c & 0x80000000 else (c << 1)
        t.append(c & 0xFFFFFFFF)
    return t


CRC_TABLE = _crc_table()


def rkcrc32(data):
    """Rockchip CRC32: poly 0x04C10DB7, init 0, MSB first, no reflection."""
    t, crc = CRC_TABLE, 0
    for b in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ t[(crc >> 24) ^ b]
    return crc
