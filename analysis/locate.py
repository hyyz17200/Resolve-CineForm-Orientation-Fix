"""Compare a local Windows x64 PE with two known layouts. No write interface."""
import argparse
import hashlib
import struct
from pathlib import Path

import pefile

ANCHOR = '35932fa4a89c04c7649fa555fa50ef399871a3109d0b584f3ce38d660810f1b6'
ORIGINAL = 'b06fdae37ea9d000ef4733de8eb85bec20357b71d12f392e9c50ad48cb0ae165'
PRESERVED = '5b9d516551f62768579e65b2e8a9c2bd48271f177e87f8965a30729d27cb7f4e'


def inspect(block, rva, regions):
    branch = block[19]
    block[19] = block[26] = 0  # skip distance, metadata stack slot
    if hashlib.sha256(block[:36]).hexdigest() != ANCHOR:
        return False, None
    if branch == 31 and block[111] == block[101] + 4:
        call, fingerprint, label = 46, ORIGINAL, 'original-like merge'
        block[101] = block[111] = 0
    elif branch == 67:
        call, fingerprint, label = 53, PRESERVED, 'R2-like angle preservation'
        block[126] = 0
    else:
        return True, None
    target = rva + call + 5 + struct.unpack_from('<i', block, call+1)[0]
    block[call+1:call+5] = bytes(4)
    if hashlib.sha256(block).hexdigest() != fingerprint:
        return True, None
    if not any(base <= target < base+n for _, base, n in regions):
        return True, None
    return True, (label, target)


def scan(path):
    with path.open('rb') as f, pefile.PE(str(path), fast_load=True) as pe:
        if pe.FILE_HEADER.Machine != 0x8664 or pe.OPTIONAL_HEADER.Magic != 0x20b:
            raise ValueError('Expected a Windows AMD64 executable')
        regions = []
        for s in pe.sections:
            if not s.IMAGE_SCN_MEM_EXECUTE or not s.SizeOfRawData:
                continue
            size = s.SizeOfRawData
            if s.PointerToRawData + size > path.stat().st_size:
                raise ValueError('Truncated section')
            regions.append((s.PointerToRawData, s.VirtualAddress, min(s.Misc_VirtualSize or size, size)))
        if not regions:
            raise ValueError('Missing executable sections')
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
        anchors = hits = 0
        matches = []
        chunk = 1 << 20
        for offset, base, size in regions:
            for start in range(0, size, chunk):
                f.seek(offset+start)
                data = f.read(min(size-start, chunk+136))
                # Start seven bytes before the little-endian numeric BYR2 tag.
                pos = data.find(b'2RYB', 7)
                while pos >= 7 and pos-7+137 <= len(data):
                    i = pos-7
                    rva = base+start+i
                    anchor, result = inspect(bytearray(data[i:i+137]), rva, regions)
                    anchors += anchor
                    if result:
                        hits += 1
                        if hits <= 8:
                            label, target = result
                            matches.append((label, offset+start+i, rva, target))
                    pos = data.find(b'2RYB', pos+1)
        verdict = ('No recognized layout' if not hits else
                   'Ambiguous' if hits != 1 or anchors != 1 else 'Unique '+matches[0][0])
        print(verdict)
        print(f'SHA-256 {digest}\nDispatch anchors {anchors}, complete matches {hits}')
        for label, file, rva, target in matches:
            print(label)
            for what, delta in [('Branch operand', 19), ('Merge block', 36)]:
                print(f'{what}: file 0x{file+delta:X}    RVA 0x{rva+delta:X}')
            print(f'Assignment call target RVA 0x{target:X}')
        print('Read-only comparison. No conclusion about behavior or patch compatibility.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    try:
        scan(parser.parse_args().image)
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        parser.exit(1, f'Scan failed: {exc}\n')
