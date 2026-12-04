"""Check the Mach-O files of an app bundle: architecture, code signature, minimum macOS.
Usage: machocheck.py <OnTheSpot.app> <arm64|x86_64>"""
import struct, sys
from pathlib import Path
CPU = {0x01000007: "x86_64", 0x0100000C: "arm64"}
def slices(data):
    magic = data[:4]
    if magic in (b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca"):
        n = struct.unpack(">I", data[4:8])[0]
        for i in range(n):
            cpu, _, off, size, _ = struct.unpack(">iiIII", data[8 + i * 20: 28 + i * 20])
            yield CPU.get(cpu & 0xFFFFFFFF, hex(cpu)), data[off: off + size]
    elif magic == b"\xcf\xfa\xed\xfe":
        cpu = struct.unpack("<I", data[4:8])[0]
        yield CPU.get(cpu, hex(cpu)), data
def info(macho):
    ncmds = struct.unpack("<I", macho[16:20])[0]; off = 32; signed = False; minos = None
    for _ in range(ncmds):
        cmd, size = struct.unpack("<II", macho[off: off + 8])
        if cmd == 0x1D: signed = True
        elif cmd == 0x32: minos = struct.unpack("<I", macho[off + 12: off + 16])[0]
        elif cmd == 0x24: minos = struct.unpack("<I", macho[off + 8: off + 12])[0]
        off += size
    return signed, (None if minos is None else (minos >> 16, (minos >> 8) & 0xFF))
app, want = Path(sys.argv[1]), sys.argv[2]
total = wrong = unsigned = 0; newest = {}
for p in app.rglob("*"):
    if not p.is_file() or p.is_symlink(): continue
    head = p.open("rb").read(4)
    if head not in (b"\xca\xfe\xba\xbe", b"\xcf\xfa\xed\xfe"): continue
    data = p.read_bytes(); archs = dict(slices(data))
    if not archs: continue
    total += 1
    if want not in archs: wrong += 1; print("missing", want, p); continue
    signed, minos = info(archs[want])
    if not signed: unsigned += 1; print("unsigned", p)
    if minos: newest[str(p.relative_to(app))] = minos
top = sorted(newest.items(), key=lambda kv: kv[1], reverse=True)[:3]
print(f"{total} Mach-O files, {wrong} without {want}, {unsigned} unsigned; highest min. macOS: {top}")
