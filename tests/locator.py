"""Offline Windows tests. The address oracle is used only to score results and build fixtures."""
import hashlib
import sys
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / 'analysis/locate.py'


def scan(path, code=0):
    with path.open('rb') as f:
        before = hashlib.file_digest(f, 'sha256').hexdigest()
    result = subprocess.run([sys.executable, BIN, path], capture_output=True, text=True, timeout=120)
    assert result.returncode == code, result.stderr
    with path.open('rb') as f:
        assert before == hashlib.file_digest(f, 'sha256').hexdigest()
    if not code:
        assert before in result.stdout
        print(result.stdout.splitlines()[0])
        return result.stdout


def fixture(path, sites, executable=True):
    # A minimal non-runnable PE container. Cross a one-MiB scan boundary.
    data = bytearray(0x102000)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 60, 128)
    struct.pack_into('<4sHH', data, 128, b'PE\0\0', 0x8664, 1)
    struct.pack_into('<H', data, 148, 240)
    struct.pack_into('<H', data, 152, 0x20b)
    size = len(data)-512
    struct.pack_into('<IIII', data, 400, size, 0x3000, size, 512)
    struct.pack_into('<I', data, 428, 0x60000020 if executable else 0x40000040)
    for pos, block in sites:
        data[pos:pos+len(block)] = block
    path.write_bytes(data)


def test(out, original, patched):
    for image, label in [(original, 'original-like merge'), (patched, 'R2-like angle preservation')]:
        text = scan(image)
        assert text.startswith('Unique '+label)
        assert 'file 0x6B3A836    RVA 0x6B3B236' in text
        assert 'file 0x6B3A847    RVA 0x6B3B247' in text
        assert 'target RVA 0x5820690' in text
    with original.open('rb') as f:
        f.seek(0x6b3a823)
        block = bytearray(f.read(137))
    pos = 512 + 2**20 - 33
    block[26] = 0x9f
    struct.pack_into('<i', block, 47, -512)
    path = out/'relocated.bin'
    fixture(path, [(pos,block)])
    text = scan(path)
    assert text.startswith('Unique original-like merge')
    for delta in (19,36):
        assert f'file 0x{pos+delta:X}    RVA 0x{pos+delta-512+0x3000:X}' in text
    fixture(path, [(pos,block),(1024,block)])
    assert scan(path).startswith('Ambiguous')
    fixture(path, [(pos,block)],False)
    scan(path,1)
    block[19] ^= 1
    fixture(path, [(pos,block)])
    assert scan(path).startswith('No recognized')
    block[19] ^= 1
    struct.pack_into('<i', block, 47, 0x70000000)
    fixture(path, [(pos,block)])
    assert scan(path).startswith('No recognized')
    path.write_bytes(b'MZ')
    scan(path,1)
    print('PASS: 8 read-only locator cases')


if __name__ == '__main__':
    if len(sys.argv) != 3 or not __debug__:
        sys.exit('Run without -O and supply paths to original and fixed files.')
    local = ROOT/'local'
    local.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=local) as folder:
        test(Path(folder), *map(Path, sys.argv[1:]))
