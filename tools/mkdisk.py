#!/usr/bin/env python3
"""Build 8" CompuPro floppies in ImageDisk (.IMD) format.

Two layouts, both 77 cylinders and both using the CompuPro density 3 format
(MFM, 8 sectors of 1024 bytes) for the data area:

  cpm68k  cylinder 0 is FM 26x128 on BOTH heads, which is what the CP/M-68K
          FORMAT program writes ("clr.b density  * force zero density for
          track 0" is done before formatting each side of cylinder 0)
  cpm86   only cylinder 0 head 0 is FM 26x128, the rest is MFM, which is what
          the CP/M-86 / CP/M 8-16 / Concurrent DOS 8-16 masters look like

CP/M sees one logical track per (cylinder, head) pair, head = track & 1 and
cylinder = track >> 1.  Both families use the same disk parameter block for
the data area: 2048 byte blocks, 600 blocks, 256 directory entries, 4
reserved tracks, and the same sector skew (XLT3 in the CP/M-68K BIOS,
XLT8D3 in the CP/M-86 one).
"""

import argparse
import os
import struct

CYLS, HEADS = 77, 2
SD_SPT, SD_SIZE = 26, 128
DD_SPT, DD_SIZE = 8, 1024
IMD_FM, IMD_MFM = 0, 3
SIZE_CODE = {128: 0, 256: 1, 512: 2, 1024: 3}

# CBIOS skew for the 1024 byte format, as 1-based 128 byte slots
XLT3 = [
     1,  2,  3,  4,  5,  6,  7,  8, 25, 26, 27, 28, 29, 30, 31, 32,
    49, 50, 51, 52, 53, 54, 55, 56,  9, 10, 11, 12, 13, 14, 15, 16,
    33, 34, 35, 36, 37, 38, 39, 40, 57, 58, 59, 60, 61, 62, 63, 64,
    17, 18, 19, 20, 21, 22, 23, 24, 41, 42, 43, 44, 45, 46, 47, 48,
]

SPT = 64                # logical 128 byte sectors per track
BLS = 2048
RECS_PER_BLOCK = BLS // 128
DIR_BLOCKS = 4          # AL0 = f0
DSM = 599
DRM = 255
OFF = 4                 # first track of the file system
PTRS_PER_ENTRY = 8      # DSM > 255, so 16 bit block pointers
RECS_PER_EXTENT = PTRS_PER_ENTRY * RECS_PER_BLOCK


class Disk:
    def __init__(self, layout):
        self.layout = layout
        self.tracks = {}
        for c in range(CYLS):
            for h in range(HEADS):
                spt, size = self.geometry(c, h)
                self.tracks[(c, h)] = bytearray(b'\xe5' * (spt * size))

    def geometry(self, cyl, head):
        if cyl == 0 and (head == 0 or self.layout == 'cpm68k'):
            return SD_SPT, SD_SIZE
        return DD_SPT, DD_SIZE

    def track_image(self, logical_track):
        return self.tracks[(logical_track >> 1, logical_track & 1)]

    def put_record(self, logical_track, slot, data):
        buf = self.track_image(logical_track)
        off = (slot - 1) * 128
        if off + 128 > len(buf):
            raise SystemExit('record %d past end of logical track %d'
                             % (slot, logical_track))
        buf[off:off + 128] = data.ljust(128, b'\x00')

    def write_imd(self, path, comment):
        out = bytearray(comment.encode('ascii') + b'\x1a')
        for c in range(CYLS):
            for h in range(HEADS):
                spt, size = self.geometry(c, h)
                mode = IMD_FM if size == SD_SIZE else IMD_MFM
                out += bytes([mode, c, h, spt, SIZE_CODE[size]])
                out += bytes(range(1, spt + 1))
                buf = self.tracks[(c, h)]
                for s in range(spt):
                    out += b'\x01' + bytes(buf[s * size:(s + 1) * size])
        open(path, 'wb').write(bytes(out))
        return len(out)


def strip_cpm68k_header(image):
    """Drop the 28 byte CP/M-68K contiguous file header, as PUTBOOT does."""
    return image[28:] if image[:2] == b'\x60\x1a' else image


def write_boot_cpm68k(disk, loader):
    """PUTBOOT writes the loader to logical track 0 and then logical track 2,
    with no sector translation; it skips logical track 1 on a two sided disk."""
    records = [loader[i:i + 128] for i in range(0, len(loader), 128)]
    if len(records) > SD_SPT + SPT:
        raise SystemExit('loader too big for the system tracks')
    for i, rec in enumerate(records):
        if i < SD_SPT:
            disk.put_record(0, i + 1, rec)
        else:
            disk.put_record(2, i - SD_SPT + 1, rec)
    return len(records)


def write_boot_cpm86(disk, ldr, ldrbios=0x1200):
    """Lay out an LDRxx.CMD the way the CompuPro SYSGEN does.

    Derived from the real 8/16 masters and from TMXFBOOT.A86: the ROM loads
    track 0 to memory at 100h and falls into it, so

      sectors  1-4  the boot sector itself, LDR bytes 0..511
      sectors  5-24 the loader BIOS, LDR bytes 640+128+ldrbios onwards, which
                    the boot reads straight to its load address
      sector   25   the 128 byte CMD group header of LOADER.CMD

    The remaining 128 bytes of the 640 byte boot module are padding and are
    not written to the disk.
    """
    for s in range(4):
        disk.put_record(0, s + 1, ldr[s * 128:(s + 1) * 128])
    base = 640 + 128 + ldrbios
    for s in range(20):
        disk.put_record(0, 5 + s, ldr[base + s * 128:base + (s + 1) * 128])
    disk.put_record(0, 25, ldr[640:768])
    # The loader BDOS, image offsets 0..ldrbios-1, continues on logical track
    # 2, which is where the loader BIOS reads it from once it is running.
    body = ldr[640 + 128:640 + 128 + ldrbios]
    for s in range(0, ldrbios // 128):
        disk.put_record(2, s + 1, body[s * 128:(s + 1) * 128])
    return 25 + ldrbios // 128


def write_boot_raw(disk, image, offset=0):
    """Write a linear image of the system tracks: logical track 0 first and
    then logical track 2, the order the CompuPro boot area is laid out in
    (logical track 1, the back of cylinder 0, is not part of it)."""
    image = image[offset:]
    records = [image[i:i + 128] for i in range(0, len(image), 128)]
    for i, rec in enumerate(records):
        if i < SD_SPT:
            disk.put_record(0, i + 1, rec)
        elif i - SD_SPT < SPT:
            disk.put_record(2, i - SD_SPT + 1, rec)
        else:
            break
    return min(len(records), SD_SPT + SPT)


class FileSystem:
    """CP/M 2.2 style file system writer for the data area."""

    def __init__(self, disk):
        self.disk = disk
        self.dir = bytearray(b'\xe5' * (DIR_BLOCKS * BLS))
        self.next_entry = 0
        self.next_block = DIR_BLOCKS

    def _put_record(self, index, data):
        track = OFF + index // SPT
        self.disk.put_record(track, XLT3[index % SPT], data)

    def _alloc_block(self):
        if self.next_block > DSM:
            raise SystemExit('disk full')
        self.next_block += 1
        return self.next_block - 1

    def add(self, name, data, user=0):
        base, _, ext = name.upper().partition('.')
        fn, ft = base[:8].ljust(8), ext[:3].ljust(3)
        records = [data[i:i + 128] for i in range(0, len(data), 128)] or [b'']
        placed, extent = 0, 0
        while placed < len(records):
            chunk = records[placed:placed + RECS_PER_EXTENT]
            blocks = []
            for j in range(0, len(chunk), RECS_PER_BLOCK):
                b = self._alloc_block()
                blocks.append(b)
                for k, rec in enumerate(chunk[j:j + RECS_PER_BLOCK]):
                    self._put_record(b * RECS_PER_BLOCK + k, rec)
            entry = bytearray(32)
            entry[0] = user
            entry[1:9] = fn.encode('ascii')
            entry[9:12] = ft.encode('ascii')
            entry[12] = extent & 0x1f
            entry[14] = (extent >> 5) & 0x3f
            entry[15] = min(len(chunk), 128)
            for j, b in enumerate(blocks):
                entry[16 + 2 * j:18 + 2 * j] = struct.pack('<H', b)
            if self.next_entry > DRM:
                raise SystemExit('directory full')
            self.dir[self.next_entry * 32:self.next_entry * 32 + 32] = entry
            self.next_entry += 1
            placed += len(chunk)
            extent += 1

    def flush(self):
        for i in range(DIR_BLOCKS * RECS_PER_BLOCK):
            self._put_record(i, bytes(self.dir[i * 128:(i + 1) * 128]))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-l', '--layout', choices=('cpm68k', 'cpm86'),
                    default='cpm86', help='cylinder 0 format')
    ap.add_argument('-b', '--boot', help='loader to write to the system tracks')
    ap.add_argument('--ldrbios', default='0x1200',
                    help='offset of the loader BIOS inside the LOADER image')
    ap.add_argument('--raw-boot', metavar='OFFSET',
                    help='write --boot as a linear system track image, '
                         'starting at this offset in the file')
    ap.add_argument('-c', '--comment', default='CompuPro 8 inch DSDD')
    ap.add_argument('-o', '--output', required=True)
    ap.add_argument('files', nargs='*')
    args = ap.parse_args()

    disk = Disk(args.layout)

    if args.boot:
        image = open(args.boot, 'rb').read()
        if args.raw_boot is not None:
            n = write_boot_raw(disk, image, int(args.raw_boot, 0))
        elif args.layout == 'cpm68k':
            image = strip_cpm68k_header(image)
            n = write_boot_cpm68k(disk, image)
        else:
            n = write_boot_cpm86(disk, image, int(args.ldrbios, 0))
        print('boot area: %s, %d bytes, %d records'
              % (os.path.basename(args.boot), len(image), n))

    fs = FileSystem(disk)
    for path in args.files:
        data = open(path, 'rb').read()
        fs.add(os.path.basename(path), data)
        print('  %-14s %7d bytes' % (os.path.basename(path), len(data)))
    fs.flush()
    print('directory: %d entries, %d/%d blocks used'
          % (fs.next_entry, fs.next_block, DSM + 1))

    size = disk.write_imd(args.output, 'IMD 1.18: %s\r\n' % args.comment)
    print('wrote %s, %d bytes' % (args.output, size))


if __name__ == '__main__':
    main()
