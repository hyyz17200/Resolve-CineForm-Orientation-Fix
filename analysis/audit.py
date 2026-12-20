"""Read-only validation against two privately held Windows images."""
import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import struct

import capstone
import numpy as np
import pefile

ORIGINAL = "ac49954ae756b9c9e53f66fb207c477df16850deaf260365ae0f9c5a21ff459a"
CANDIDATE = '23515eff8f38101ac0373424bd3bcdadbba87c781333d921208b64ab84484658'
SIZE = 615467448
START, END = 0x6b3b223, 0x6b3b2a9
BYR2, BYR4, V210 = 0x42595232, 0x42595234, 0x76323130
CS = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

# Compare the decoded instruction text locally without publishing disassembly.
HANDOFF = ([
    0xf40ed5, 0xf40edc, 0xf41655, 0xf41671, 0x6b86f46, 0x6b86f50, 0x6b86f57,
    0x6b87aee, 0x6afc2d9, 0x6b3b0ed, 0x6b3b229, 0x6b3b22e, 0x6b3b230, 0x6b3b235,
    0x6b3b244, 0x6b3b247, 0x6b3b24e, 0x6b3b251, 0x58206a2, 0x58206a8, 0x58206ad,
    0x581c497, 0x581c49a, 0x581ca52, 0x581ca58, 0x6b3b295, 0x6b3b2a2, 0xf41a83,
    0xf41e0e, 0xf41e15, 0xf41e1c, 0x616747c, 0x61677a6, 0x6167889, 0x616788f,
    0x6167892, 0x6167894, 0x644d484, 0x644d4a6,
], "3faa39d0e572d4403d5c500453b6a59a7c5ff76937cb63588988e205c458eda5")

DOWNSTREAM = ([
    0x6b3b270, 0x6b3b29c, 0xf425e5, 0xf42618, 0xf4261e, 0xf42624, 0x61368b8,
    0x61368be, 0x61368c1, 0x61368c7, 0x61677ad, 0x612d2d1, 0x612b040, 0x612b06f,
    0x612b07b, 0x616786d, 0x644d1e1, 0x644d1ea, 0x644d1f2, 0x644d244, 0x644d24e,
    0x581be83, 0x644d29b, 0x644d44b, 0x644d462, 0x644d472, 0x644f9a1, 0x644fc36,
    0x644fcc1, 0x6450005, 0x6450079, 0x61a0099, 0x61a012e, 0x6275abc, 0x6275af6,
    0x6275b09, 0x6275c48, 0x58237aa, 0x581f917, 0x651b3ac, 0x651b3c6, 0x619c0af,
    0x651b3d8, 0x62768e7, 0x651b3e0, 0x651b3e7, 0x651ac31, 0x651ac63, 0x64c8529,
    0x64c847d, 0x64c8492, 0x651ae3b, 0x651ae45, 0x651ae65, 0x651ae68, 0x651b13c,
    0x65176dd, 0x6517707, 0x6519ff1, 0x6519ff6, 0x6517efe, 0x652198a, 0x6521aba,
    0x6521ac1, 0x6521912, 0x651c3e5, 0x65200b8, 0x65200c8, 0x65200cf, 0x65202dc,
    0x65202f2, 0x651c7c9, 0x651c7d0, 0x651c835, 0x651c84a,
], "353084ee9371dfbd975ee96833863d2f725a94c4700aa2d0673d6ebf2ed4f75e")

FIXED = ([
    0xf425e5, 0xf42618, 0xf4261e, 0xf42624, 0x61368b8, 0x61368be, 0x61368c1,
    0x61368c7, 0x61677ad, 0x612d2d1, 0x612b040, 0x612b06f, 0x612b07b, 0x616786d,
    0x644d1e1, 0x644d1ea, 0x644d1f2, 0x644d244, 0x644d24e, 0x581be83, 0x644d29b,
    0x644d44b, 0x644d462, 0x644d472, 0x644f9a1, 0x644fc36, 0x644fcc1, 0x6450005,
    0x6450079, 0x61a0099, 0x61a012e, 0x6275abc, 0x6275af6, 0x6275b09, 0x6275c48,
    0x58237aa, 0x581f917, 0x651b3ac, 0x651b3c6, 0x619c0af, 0x651b3d8, 0x62768e7,
    0x651b3e0, 0x651b3e7, 0x651ac31, 0x651ac63, 0x64c8529, 0x64c847d, 0x64c8492,
    0x651ae3b, 0x651ae45, 0x651ae65, 0x651ae68, 0x651b13c, 0x65176dd, 0x6517707,
    0x6519ff1, 0x6519ff6, 0x6517efe, 0x652198a, 0x6521aba, 0x6521ac1, 0x6521912,
    0x651c3e5, 0x65200b8, 0x65200c8, 0x65200cf, 0x65202dc, 0x65202f2, 0x651c7c9,
    0x651c7d0, 0x651c835, 0x651c84a, 0x6b3b235, 0x6b3b247, 0x6b3b258, 0x6b3b25d,
    0x6b3b260, 0x6b3b262, 0x6b3b265, 0x6b3b267, 0x6b3b271, 0x6b3b273, 0x6b3b284,
    0x6b3b28b, 0x6b3b295, 0x6b3b297, 0x6b3b29e, 0x6b3b2a2,
], "22e2244e5e56f49bda3f0eef191552cb0d560beaaf82e2790c0adbfdfcee7537")

# Selected blocks only. The two calls below return the settings pointer.
BLOCKS = [(0x644d2f1, 0x644d329), (0x644d484, 0x644d509),
          (0x651adab, 0x651ade7), (0x6519e17, 0x6519e46), (0x651c7d5, 0x651c7eb)]



def require(condition, message):
    if not condition:
        raise ValueError(message)


def landmarks(pe, group):
    locations, expected = group
    rows = []
    for rva in locations:
        ins = next(CS.disasm(pe.get_data(rva, 15), rva))
        rows.append(f'{ins.mnemonic} {ins.op_str}')
    require(hashlib.sha256('\n'.join(rows).encode()).hexdigest() == expected, 'landmarks')
    return len(rows)


def verify(pe):
    base = pe.OPTIONAL_HEADER.ImageBase

    def pointer(rva):
        return struct.unpack('<Q', pe.get_data(rva, 8))[0] - base

    for table, name, methods in [
        (0x8b10370, 'ImageUnpacker', {0x40: 0x651b370, 0x48: 0x651ac20, 0x120: 0x6516c00}),
        (0x8b10868, 'PerspectiveXformer', {0x40: 0x6521960, 0x48: 0x65217f0, 0x120: 0x651c2e0}),
    ]:
        locator = pointer(table-8)
        sig, _, _, t, _, self_rva = struct.unpack('<6I', pe.get_data(locator, 24))
        require(sig == 1 and self_rva == locator, name)
        require(pe.get_data(t+16, 100).split(b'\0')[0] == f'.?AV{name}@ReactorGPU@@'.encode(), name)
        for offset, target in methods.items():
            require(pointer(table+offset) == target, (name, hex(offset)))
    ins = next(CS.disasm(pe.get_data(0x65200d4, 15), 0x65200d4))
    rva = ins.address + ins.size + int(ins.op_str.split('rip + ')[1][:-1], 16)
    width = pe.get_data(rva, 128).split(b'\0')[0]
    require(hashlib.sha256(width).hexdigest() ==
            "acb583a736dce0d6a21116ed44b7aa1246313bc9ed5077b820a1f98c23ba7b01", 'width')


def evaluate(code, start, stop, state):
    # Keys name operands within one isolated block. Pointers are fixed abstract
    # bases, never addresses. EAX/AL and ECX/CL aliases are only read as bytes
    # after a Boolean load or SETcc. No full-width read follows a byte write.
    def value(token):
        if token in ('cl', 'al'):
            return state[{'cl': 'ecx', 'al': 'eax'}[token]] & 255
        if token in state:
            return state[token]
        return int(token, 0)

    pc, equal, negative = start, None, None
    while pc != stop:
        size, op, args = code[pc]
        pc += size
        dst, *source = args.split(', ')
        if op in ('jmp', 'je', 'jne'):
            require(op == 'jmp' or equal is not None, pc)
            if op == 'jmp' or (op == 'je') == equal:
                target = value(dst)
                require(pc <= target <= stop, pc)
                pc = target
        elif op == 'call':
            require(value(dst) == 0x6126530, pc)
            equal = negative = None
        elif op in ('mov', 'movzx'):
            if args != 'rcx, rsi':  # sets up the settings accessor
                state[dst] = value(source[0])
        elif op == 'cmp':
            equal = value(dst) == value(source[0])
        elif op == 'neg':
            state[dst] = -value(dst)
            negative = state[dst] < 0
            equal = state[dst] == 0
        elif op == 'cmovs':
            require(negative is not None, pc)
            if negative:
                state[dst] = value(source[0])
        elif op in ('sete', 'setne'):
            require(equal is not None, pc)
            state['eax' if dst == 'al' else dst] = int(equal == (op == 'sete'))
        else:
            raise ValueError((hex(pc-size), op, args))
    return state


def replay(pe):
    code = {}
    for start, stop in BLOCKS:
        pc = start
        for addr, size, op, args in CS.disasm_lite(pe.get_data(start, stop-start), start):
            require(pc == addr, addr)
            code[addr] = size, op, args
            pc += size
        require(pc == stop, pc)

    def block(i, state):
        return evaluate(code, *BLOCKS[i], state)

    keys = [f'dword ptr [r8 + r9 + {offset}]' for offset in ('8', '0xc', '0x10', '0x14')]
    rows = []
    cases = 0
    for angle in (0, 90, 180, -90, 270, -1):
        quarter = angle in (90, -90)
        flag = block(3, {'dword ptr [r8 + 0x474]': angle, 'dword ptr [r8 + 0x478]': 0,
                         'dword ptr [r8 + 0x47c]': 0})['byte ptr [rsp + 0x23]']
        other = block(4, {'dword ptr [rax + 0x474]': angle})['dil']
        require(flag == other == quarter, angle)
        for override in (0, 1):
            width, height = (3200, 1800) if override else (3840, 2160)
            dims = block(0, {'dword ptr [r8]': 3840, 'dword ptr [rdx]': 2160,
                             'byte ptr [rbx + 0x44a]': override, 'dword ptr [rbx + 0x44c]': 3200,
                             'dword ptr [rbx + 0x450]': 1800, 'dword ptr [rbx + 0x474]': angle})
            pair = [dims['dword ptr [r8]'], dims['dword ptr [rdx]']]
            require(pair == ([height, width] if quarter else [width, height]), angle)
            # Inject two different pre-swap pairs to detect accidental cross-pair copies.
            buf = block(2, {**dict(zip(keys, [width, height, 640, 360])), 'dword ptr [rbx + 0xd04]': angle})
            require([buf[k] for k in keys] == pair + ([360, 640] if quarter else [640, 360]), angle)
            for a, b, c, d in product((0, 1), repeat=4):
                s = block(1, {'dword ptr [rbx + 0x474]': angle, 'byte ptr [rbx + 0x470]': a,
                              'byte ptr [rbx + 0x471]': b, 'byte ptr [rax + 0x1628]': c,
                              'byte ptr [rax + 0x1629]': d})
                flags = [s['byte ptr [rdi + 0xc4]'], s['byte ptr [rdi + 0xc5]']]
                require(flags == [b ^ d ^ (angle in (-90, 180)), a ^ c ^ (angle in (90, 180))], angle)
                cases += 1
                if not any((a, b, c, d, override)):
                    rows.append(dict(signed_input=angle, metrics=pair, c4_c5=flags, quarter_turn=flag))
    return cases, rows


def identity(path, expected):
    require(path.stat().st_size == SIZE and digest(path) == expected, f'identity mismatch: {path.name}')
    with pefile.PE(str(path), fast_load=True) as pe:
        pe.parse_data_directories(directories=[2])
        version = pe.VS_FIXEDFILEINFO[0]
        require((version.FileVersionMS, version.FileVersionLS) == (0x150002, 0x10007), 'version')
        require(pe.FILE_HEADER.Machine == 0x8664 and pe.OPTIONAL_HEADER.ImageBase == 0x140000000, 'PE')
        for rva, offset in [(0x6b3b236, 0x6b3a836), (0x6b3b247, 0x6b3a847)]:
            require(pe.get_offset_from_rva(rva) == offset, 'layout')


def digest(path):
    with path.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def layout(pe):
    """Check direct branches, relocations and exception metadata."""
    entries = pe.OPTIONAL_HEADER.DATA_DIRECTORY
    exc = entries[3]
    covering = [(a, b, u) for a, b, u in struct.iter_unpack('<III', pe.get_data(exc.VirtualAddress, exc.Size))
                if a < END and b > START]
    require(covering == [(0x6b3aaf0, 0x6b3b2d3, 0x1aebbc20)], 'runtime function')
    # This image's compressed FH4 IP map. All encoded deltas here fit two bytes.
    require(pe.get_dword_at_rva(0x1aebbc20+32) == 0x1aebbc48 and
            pe.get_dword_at_rva(0x1aebbc48+5) == 0x1aebbc6e, 'exception metadata')
    ip_map = iter(pe.get_data(0x1aebbc6e, 64))

    def uint():
        v = next(ip_map)
        if not v & 1:
            return v >> 1
        require(v & 3 == 1, 'unsupported FH4 entry')
        return (v | (next(ip_map) << 8)) >> 2

    ip, states = covering[0][0], []
    for _ in range(uint()):
        ip += uint()
        states.append((ip, uint()-1))
    require(len(states) == 25 and states[-1] == (0x6b3b244, -1), 'changed EH range')
    rel = entries[5]
    pos = rel.VirtualAddress
    while pos < rel.VirtualAddress + rel.Size:
        page, length = struct.unpack('<II', pe.get_data(pos, 8))
        require(8 <= length <= rel.VirtualAddress+rel.Size-pos, 'relocation block')
        if page == START & ~4095:
            for (item,) in struct.iter_unpack('<H', pe.get_data(pos+8, length-8)):
                where = page+(item & 4095)
                require(not (item >> 12 and START-7 <= where < END), 'overlapping relocation')
        pos += length
    text = pe.sections[0]
    require(text.Name.rstrip(b'\0') == b'.text' and text.IMAGE_SCN_MEM_EXECUTE, 'section')
    a = text.get_data()
    v = np.frombuffer(a, dtype='u1')
    # Relative E8/E9 and 0F 8x branches, including unaligned hits. Short jumps
    # from outside this block are checked from the containing function's start.
    i = np.flatnonzero((v == 0xe8) | (v == 0xe9) | ((v >= 0x80) & (v <= 0x8f) & (np.roll(v, 1) == 15)))
    i = i[i < len(a)-4]
    targets = i+text.VirtualAddress+5+np.ndarray((len(a)-3,), dtype='<i4', buffer=a, strides=(1,))[i+1]
    require(not np.any((targets > START) & (targets < END)), 'rel32 into block')
    lo, hi, _ = covering[0]
    for addr, _, op, arg in CS.disasm_lite(pe.get_data(lo, hi-lo), lo):
        if not START <= addr < END and op.startswith('j') and arg.startswith('0x'):
            require(not START < int(arg, 16) < END, 'external branch into block')


def decode(block):
    code = {}
    pc = START
    for rva, size, op, args in CS.disasm_lite(block, START):
        require(rva == pc, 'disassembly gap')
        pc += size
        code[rva] = (pc, op, args)
    require(pc == END, 'tail alignment')
    for rva, (pc, op, args) in code.items():
        if op.startswith('j'):
            require(int(args, 16) in code and int(args, 16) >= pc, 'branch target')
    return code


def model(code, fmt, output, status, angle, template, width, height):
    """Interpret scalar dataflow only. v48 and assignment are opaque common calls."""
    pc, equal = START, None
    descriptor = bytearray([0xa5])*0x4f0
    struct.pack_into('<i', descriptor, 0x474, angle)
    calls = []
    read = {'dword ptr [rsi + 0xc0]': fmt, 'dword ptr [rsi + 0x554]': output,
            'dword ptr [rsi + 0x6c]': 0x11112222, 'dword ptr [rsi + 0x54c]': width,
            'dword ptr [rsi + 0x550]': height, 'qword ptr [rsi + 0x54c]': width | height << 32,
            'dword ptr [rbp - 0x71]': 2049, 'dword ptr [rbp - 0x6d]': 1027,
            'qword ptr [rbp - 0x71]': 2049 | 1027 << 32, 'r15d': status, 'r13': 'local',
            'rsi': 'codec', 'rdi': 'packet', 'qword ptr [rbp - 0x51]': 'size',
            'qword ptr [rsi]': 'vtable', '[rsi + 0x5e0]': 'template'}

    def value(arg):
        if arg == 'dword ptr [r13 + 0x474]':
            return struct.unpack_from('<i', descriptor, 0x474)[0]
        return read[arg] if arg in read else int(arg, 0)

    while pc != END:
        pc, op, args = code[pc]
        dst, *src = args.split(', ')
        if op in ('mov', 'lea'):
            val = value(src[0])
            if 'ptr [r13 + ' in dst:
                offset = int(dst.split(' + ')[1][:-1], 16)
                size = 4 if dst.startswith('dword') else 8
                descriptor[offset:offset+size] = (val % (1 << (size*8))).to_bytes(size, 'little')
            else:
                require(dst in ('eax', 'ebx', 'rax', 'rcx', 'rdx', 'r8'), dst)
                read[dst] = val
        elif op == 'call':
            calls.append(dst)
            if dst == 'qword ptr [rax + 0x48]':
                require([read[k] for k in ('rax', 'rcx', 'rdx', 'r8')] ==
                        ['vtable', 'codec', 'packet', 'size'], 'v48 arguments')
            else:
                require(dst == '0x5820690' and (read['rcx'], read['rdx']) == ('local', 'template'),
                        'merge arguments')
                # Synthetic copy changes the angle and adjacent fields.
                struct.pack_into('<BB2xiII', descriptor, 0x470, 1, 0, template, 77, 88)
            for k in ('rax', 'eax', 'rcx', 'rdx', 'r8'):
                read.pop(k, None)
            equal = None
        elif op in ('cmp', 'test'):
            x, y = value(dst), value(src[0])
            equal = (x == y) if op == 'cmp' else (x & y) == 0
        elif op in ('jmp', 'je', 'jne'):
            require(op == 'jmp' or equal is not None, 'missing condition')
            if op == 'jmp' or (op == 'je') == equal:
                pc = int(dst, 16)
        else:
            raise ValueError((op, args))
    require(calls == (['qword ptr [rax + 0x48]', '0x5820690'] if fmt in (BYR2, BYR4) else []),
            'call order')
    return descriptor


def compare(original, candidate):
    old, new = decode(original), decode(candidate)
    count = changed = 0
    for fmt, out, status, angle, template, dims in product(
            [BYR2, BYR4, V210, 0x52473438, 0x62363461], [BYR2, BYR4, V210, 0], [0, 10, 21],
            [-1, 0, 90, 180, -90], [0, 180, -90], [(3840, 2160), (4033, 3025)]):
        args = fmt, out, status, angle, template, *dims
        expected = model(old, *args)
        actual = model(new, *args)
        if fmt == BYR2 and status == 0 and angle != -1:
            changed += expected != actual
            struct.pack_into('<i', expected, 0x474, angle)
        require(actual == expected, args)
        count += 1
    return dict(combinations=count, differing_only_in_angle=changed, identical=count-changed)


def audit(original, patched):
    identity(original, ORIGINAL)
    identity(patched, CANDIDATE)
    report = dict(size=SIZE)
    with pefile.PE(str(original), fast_load=True) as pe:
        layout(pe)
        verify(pe)
        report['original_sites'] = landmarks(pe, HANDOFF)
        report['original_downstream_sites'] = landmarks(pe, DOWNSTREAM)
        old = pe.get_data(START, END-START)
        baseline = replay(pe)
    with pefile.PE(str(patched), fast_load=True) as pe:
        verify(pe)
        report['candidate_sites'] = landmarks(pe, FIXED)
        report['tail'] = compare(old, pe.get_data(START, END-START))
        current = replay(pe)
        require(current == baseline, 'downstream changes')
        report['downstream_cases'], report['signed_inputs'] = current

    diff = []
    with original.open('rb') as a, patched.open('rb') as b:
        for pos in range(0, SIZE, 4 << 20):
            x, y = a.read(4 << 20), b.read(4 << 20)
            if x != y:
                diff.extend(pos + int(i) for i in np.flatnonzero(
                    np.frombuffer(x, 'u1') != np.frombuffer(y, 'u1')))
    report['changed_bytes'] = len(diff)
    report['edits'] = [
        dict(rva=hex(off+0xa00), file_offset=hex(off),
             changed_indices=[i-off for i in diff if off <= i < off+n])
        for off, n in [(0x6b3a836, 1), (0x6b3a847, 98)]
    ]
    reference = Path(__file__).resolve().parents[1] / 'evidence/r2.json'
    require(report == json.loads(reference.read_text()), 'R2 evidence mismatch')
    print('PASS: 88 changed bytes, 1800 merge cases, 192 downstream cases')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('patched', type=Path)
    args = parser.parse_args()
    audit(args.original, args.patched)
