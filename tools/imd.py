#!/usr/bin/env python3
"""Read, inspect and rewrite ImageDisk (.IMD) files.

SIMH refuses to write to an image that contains compressed sectors, so the
"uncompress" action here is the equivalent of running IMDU /B on it.
"""

import sys

SIZES = {0: 128, 1: 256, 2: 512, 3: 1024, 4: 2048, 5: 4096, 6: 8192}
MODES = {0: 'FM 500k', 1: 'FM 300k', 2: 'FM 250k',
         3: 'MFM 500k', 4: 'MFM 300k', 5: 'MFM 250k'}


class Track:
    __slots__ = ('mode', 'cyl', 'head', 'smap', 'size', 'sectors', 'flags')

    def __init__(self, mode, cyl, head, smap, size, sectors, flags):
        self.mode, self.cyl, self.head = mode, cyl, head
        self.smap, self.size, self.sectors, self.flags = smap, size, sectors, flags

    def linear(self):
        """The track as the controller returns it: sectors in numeric order."""
        out = bytearray()
        for n in sorted(self.smap):
            out += self.sectors[self.smap.index(n)]
        return bytes(out)


class Image:
    def __init__(self, path=None):
        self.comment = b''
        self.tracks = []
        if path:
            self.read(path)

    def read(self, path):
        data = open(path, 'rb').read()
        end = data.index(0x1A)
        self.comment = data[:end]
        p = end + 1
        while p < len(data):
            mode, cyl, head, nsec, szcode = data[p:p + 5]
            p += 5
            hflags = head & 0xC0
            head &= 0x3F
            smap = list(data[p:p + nsec])
            p += nsec
            if hflags & 0x80:               # cylinder map
                p += nsec
            if hflags & 0x40:               # head map
                p += nsec
            size = SIZES[szcode]
            sectors, flags = [], []
            for _ in range(nsec):
                t = data[p]
                p += 1
                flags.append(t)
                if t == 0:
                    sectors.append(b'\x00' * size)
                elif t in (1, 3, 5, 7):
                    sectors.append(data[p:p + size])
                    p += size
                else:                        # 2,4,6,8 = compressed
                    sectors.append(bytes([data[p]]) * size)
                    p += 1
            self.tracks.append(Track(mode, cyl, head, smap, size, sectors, flags))

    def write(self, path, compress=False):
        out = bytearray(self.comment + b'\x1a')
        for t in self.tracks:
            out += bytes([t.mode, t.cyl, t.head, len(t.smap),
                          {v: k for k, v in SIZES.items()}[t.size]])
            out += bytes(t.smap)
            for s in t.sectors:
                if compress and s.count(s[0:1]) == len(s):
                    out += bytes([2, s[0]])
                else:
                    out += bytes([1]) + s
        open(path, 'wb').write(bytes(out))
        return len(out)

    def track(self, cyl, head):
        for t in self.tracks:
            if t.cyl == cyl and t.head == head:
                return t
        return None

    def info(self):
        print(self.comment.decode('latin-1').strip())
        seen = {}
        for t in self.tracks:
            key = (t.mode, len(t.smap), t.size, tuple(t.smap))
            seen.setdefault(key, []).append((t.cyl, t.head))
        for key, where in seen.items():
            mode, nsec, size, smap = key
            print('  %-10s %2d sectors x %4d bytes, ids %s'
                  % (MODES.get(mode, mode), nsec, size,
                     ','.join(str(s) for s in smap[:8])
                     + ('...' if nsec > 8 else '')))
            print('             on %d tracks, from (c%d,h%d) to (c%d,h%d)'
                  % (len(where), where[0][0], where[0][1],
                     where[-1][0], where[-1][1]))
        comp = sum(1 for t in self.tracks for f in t.flags if f in (2, 4, 6, 8))
        print('  %d tracks, %d compressed sectors' % (len(self.tracks), comp))


def main():
    if len(sys.argv) < 3:
        raise SystemExit('usage: imd.py info|uncompress|track <file> [args]')
    action, path = sys.argv[1], sys.argv[2]
    img = Image(path)
    if action == 'info':
        img.info()
    elif action == 'uncompress':
        out = sys.argv[3]
        n = img.write(out)
        print('wrote %s, %d bytes' % (out, n))
    elif action == 'track':
        cyl, head = int(sys.argv[3]), int(sys.argv[4])
        t = img.track(cyl, head)
        if t is None:
            raise SystemExit('no such track')
        data = t.linear()
        if len(sys.argv) > 5:
            open(sys.argv[5], 'wb').write(data)
            print('wrote %d bytes' % len(data))
        else:
            for o in range(0, min(len(data), 512), 16):
                print('  %04X  %s  %s' % (o, data[o:o + 16].hex(' '),
                      ''.join(chr(c) if 32 <= c < 127 else '.'
                              for c in data[o:o + 16])))
    else:
        raise SystemExit('unknown action ' + action)


if __name__ == '__main__':
    main()
