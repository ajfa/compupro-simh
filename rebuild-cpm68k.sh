#!/bin/sh
# Rebuild the floppy images from the CompuPro software archive.
#
#   ./rebuild-disks.sh /path/to/unzipped/COMPUPRO
#
# The argument is the directory holding the CPM68K folder of the archive.
set -e
cd "$(dirname "$0")"

A="${1:?usage: rebuild-disks.sh <path to the unzipped COMPUPRO archive>}"
[ -d "$A/CPM68K/D1" ] || { echo "no CPM68K/D1 under $A" >&2; exit 1; }

python3 tools/mkdisk.py -l cpm68k -b "$A/CPM68K/D1/CPMLDR.SYS" \
    -o disks/cpm68k-a.imd -c 'CompuPro CP/M-68K 2.1H system' \
    "$A/CPM68K/D1/CPM.SYS" "$A/CPM68K/D1/PIP.68K" "$A/CPM68K/D1/STAT.68K" \
    "$A/CPM68K/D1/ED.68K" "$A/CPM68K/D1/COPY.68K" "$A/CPM68K/D1/FORMAT.68K" \
    "$A/CPM68K/D1/INIT.68K" "$A/CPM68K/D1/MFORM.68K" \
    "$A/CPM68K/D1/PUTBOOT.68K" "$A/CPM68K/D1/DISK2.68K" \
    "$A/CPM68K/D1/DISK3.68K"

python3 tools/mkdisk.py -l cpm68k -b "$A/CPM68K/D1/CPMLDR.SYS" \
    -o disks/cpm68k-b.imd -c 'CompuPro CP/M-68K 2.1H tools' \
    "$A"/CPM68K/D2/*.68K "$A"/CPM68K/D2/*.S "$A"/CPM68K/D2/*.H \
    "$A"/CPM68K/D2/*.SUB "$A"/CPM68K/D2/*.C "$A/CPM68K/D1/CLIB" \
    "$A/CPM68K/D2/AS68INIT" "$A/CPM68K/D2/AS68SYMB.DAT" \
    "$A/CPM68K/D2/S.O" "$A/CPM68K/D1/CPM.SYS"

python3 tools/mkdisk.py -l cpm68k -b "$A/CPM68K/D1/CPMLDR.SYS" \
    -o disks/cpm68k-c.imd -c 'CompuPro CP/M-68K 2.1H libraries' \
    "$A"/CPM68K/D3/*.REL "$A/CPM68K/D1/CLIB" "$A/CPM68K/D1/CPMLIB" \
    "$A/CPM68K/D1/LDRLIB" "$A/CPM68K/D1/COMPUPRO.A"

echo "rebuilt: disks/cpm68k-a.imd disks/cpm68k-b.imd disks/cpm68k-c.imd"
