#!/bin/sh
# Rebuild the floppy images from the CompuPro software archive.
#
#   ./rebuild-disks.sh /path/to/unzipped/COMPUPRO
#
# The argument is the directory holding the CPM816, MPM-816 and CDOS-816
# folders of the archive.
set -e
cd "$(dirname "$0")"

A="${1:?usage: rebuild-disks.sh <path to the unzipped COMPUPRO archive>}"
[ -d "$A/CPM816/V1-1R/D1" ] || { echo "no CPM816/V1-1R/D1 under $A" >&2; exit 1; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# ---- CP/M 8-16 1.1R, boots on the CPU 85/88 -------------------------------
python3 tools/mkdisk.py -l cpm86 -b "$A/CPM816/V1-1R/D1/LDR88.CMD" \
    -o disks/cpm816-a.imd -c 'CompuPro CP/M 8-16 1.1R' \
    "$A/CPM816/V1-1R/D1/CPM.SYS" "$A/CPM816/V1-1R/D1/PIP.CMD" \
    "$A/CPM816/V1-1R/D1/STAT.CMD" "$A/CPM816/V1-1R/D1/ED.CMD" \
    "$A/CPM816/V1-1R/D1/DDT86.CMD" "$A/CPM816/V1-1R/D1/ASM86.CMD" \
    "$A/CPM816/V1-1R/D1/SYSGEN.CMD" "$A/CPM816/V1-1R/D1/FORMAT.CMD" \
    "$A/CPM816/V1-1R/D1/MFORM.CMD" "$A/CPM816/V1-1R/D1/GENCMD.CMD" \
    "$A/CPM816/V1-1R/D1/SUBMIT.CMD" "$A/CPM816/V1-1R/D1/COPY.CMD" \
    "$A/CPM816/V1-1R/D1/TOD.CMD" "$A/CPM816/V1-1R/D1/CLOCK.CMD"

# ---- Concurrent DOS 8-16 3.1D, boots on the CPU 85/88 ---------------------
# The loader looks for CCPM.SYS, so the floppy only system file is renamed.
cp "$A/CDOS-816/V3-1D/D1/CCPMFLPY.SYS" "$work/CCPM.SYS"
cp "$A/CDOS-816/V3-1D/D1/TTYS" "$A/CDOS-816/V3-1D/D1/LPRS" "$work/"
chmod u+w "$work"/*
python3 tools/mkdisk.py -l cpm86 -b "$A/CDOS-816/V3-1D/D4/LDRCCPM8.88" \
    -o disks/cdos816-a.imd -c 'CompuPro Concurrent DOS 8-16 3.1D' \
    "$work/CCPM.SYS" "$work/TTYS" "$work/LPRS" \
    "$A/CDOS-816/V3-1D/D2/DIR.CMD" "$A/CDOS-816/V3-1D/D2/PIP.CMD" \
    "$A/CDOS-816/V3-1D/D2/SHOW.CMD" "$A/CDOS-816/V3-1D/D2/SYSTAT.CMD" \
    "$A/CDOS-816/V3-1D/D2/ERA.CMD" "$A/CDOS-816/V3-1D/D2/TYPE.CMD" \
    "$A/CDOS-816/V3-1D/D2/SDIR.CMD" "$A/CDOS-816/V3-1D/D2/SET.CMD" \
    "$A/CDOS-816/V3-1D/D2/DATE.CMD" "$A/CDOS-816/V3-1D/D2/ED.CMD" \
    "$A/CDOS-816/V3-1D/D1/MFORM.CMD" "$A/CDOS-816/V3-1D/D1/COPY.CMD" \
    "$A/CDOS-816/V3-1D/D2/SUBMIT.CMD"

# ---- MP/M 8-16 2.1E, boots on the CPU 86/87 -------------------------------
# The loader looks for MPM.SYS; MPMFLPY.SYS is the floppy only build.
cp "$A/MPM-816/V2-1E/D1/MPMFLPY.SYS" "$work/MPM.SYS"
chmod u+w "$work/MPM.SYS"
python3 tools/mkdisk.py -l cpm86 -b "$A/MPM-816/V2-1E/D2/MPMLDRFY.86" \
    --raw-boot 0x800 -o disks/mpm816-a.imd \
    -c 'CompuPro MP/M 8-16 2.1E for the CPU 86/87' \
    "$work/MPM.SYS" "$A/MPM-816/V2-1E/D1/TTYS" "$A/MPM-816/V2-1E/D1/LPRS" \
    "$A/MPM-816/V2-1E/D1/DIR.CMD" "$A/MPM-816/V2-1E/D1/PIP.CMD" \
    "$A/MPM-816/V2-1E/D1/STAT.CMD" "$A/MPM-816/V2-1E/D1/MPMSTAT.CMD" \
    "$A/MPM-816/V2-1E/D1/CONSOLE.CMD" "$A/MPM-816/V2-1E/D1/ATTACH.CMD" \
    "$A/MPM-816/V2-1E/D1/SHOW.CMD" "$A/MPM-816/V2-1E/D1/SET.CMD" \
    "$A/MPM-816/V2-1E/D1/ED.CMD" "$A/MPM-816/V2-1E/D1/ERA.CMD" \
    "$A/MPM-816/V2-1E/D1/TYPE.CMD" "$A/MPM-816/V2-1E/D1/SUBMIT.CMD" \
    "$A/MPM-816/V2-1E/D1/TOD.CMD" "$A/MPM-816/V2-1E/D1/SPOOL.CMD" \
    "$A/MPM-816/V2-1E/D1/GENSYS.CMD" "$A/MPM-816/V2-1E/D1/MFORM.CMD" \
    "$A/MPM-816/V2-1E/D1/DDT86.CMD" "$A/MPM-816/V2-1E/D1/ASM86.CMD"

echo "rebuilt: disks/cpm816-a.imd disks/cdos816-a.imd disks/mpm816-a.imd"
