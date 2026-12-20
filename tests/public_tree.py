"""Check staged files by default, or every reachable Git tree with --history."""
import argparse
import posixpath
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Whole application identities, site fingerprints and static analysis checks only.
HASH_FILES = {'analysis/audit.py', 'analysis/locate.py', 'src/Orientation.cs', 'docs/maintenance.md'}
SENSITIVE = re.compile(
    r'(?i)(?:[a-z]:[\\/]|/(?:home|users)/|[\w.+-]+@[\w.-]+\.\w+|'
    r'-----BEGIN [A-Z ]*PRIVATE KEY|(?:github_pat_|gh[pousr]_)[a-z0-9_]{16,}|'
    r'AKIA[A-Z0-9]{16}|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}|'
    r'[a-z0-9+/]{100,}={0,2}|(?:\\x[0-9a-f]{2}){8,})')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def fail(message):
    raise SystemExit(message)


def check(tree):
    contents = {}
    for entry in git('ls-tree', '-rz', tree).split(b'\0'):
        if not entry:
            continue
        metadata, name = entry.decode('utf8').split('\t', 1)
        mode, kind, oid = metadata.split()
        if (mode not in ('100644', '100755') or kind != 'blob' or
                not re.fullmatch(r'[A-Za-z0-9_./-]+', name) or
                not re.fullmatch(r'(?:LICENSE|\.gitignore|\.gitattributes|.+\.(?:cs|cmd|py|md|csv|json|txt))', name)):
            fail(f'Unexpected entry {name}')
        if int(git('cat-file', '-s', oid)) > 512*1024:
            fail(f'Oversized file {name}')
        text = git('cat-file', 'blob', oid).decode('utf8')
        if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', text):
            fail(f'Non-text file {name}')
        for i, line in enumerate(text.splitlines(), 1):
            if SENSITIVE.search(line.replace('https://', '').replace('http://', '')):
                fail(f'Review possible sensitive data in {name} line {i}')
            if name not in HASH_FILES and re.search(r'(?i)[0-9a-f]{32,}', line):
                fail(f'Review digest or encoded data in {name} line {i}')
        contents[name] = text
    allowed = {line[2:] for line in contents['.gitignore'].splitlines()
               if line.startswith('!/') and not line.endswith('/')}
    if set(contents) != allowed:
        fail(f'Public path mismatch {sorted(set(contents) ^ allowed)}')
    for name, body in contents.items():
        if not name.endswith('.md'):
            continue
        for dest in re.findall(r'\]\(([^)]+)\)', body):
            if dest.startswith(('https://', '#')):
                continue
            path = posixpath.normpath(posixpath.join(posixpath.dirname(name), dest.split('#')[0]))
            if path not in contents and not any(p.startswith(path+'/') for p in contents):
                fail(f'Broken link {name} -> {dest}')
    print(f'PASS: {tree[:12]} / {len(contents)} reviewed paths, UTF-8, local link targets and pattern checks')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history', action='store_true')
    if parser.parse_args().history:
        commits = git('rev-list', '--all').decode().splitlines()
        if not commits:
            fail('No commits found')
        for commit in commits:
            check(commit)
    else:
        check(git('write-tree').decode().strip())
