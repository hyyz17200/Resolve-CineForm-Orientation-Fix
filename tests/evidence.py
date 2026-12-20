"""Cross-check the sanitized measurements with Python's standard library."""
import csv
import json
from pathlib import Path

if not __debug__:
    raise SystemExit('Run without -O')
root = Path(__file__).resolve().parents[1] / 'evidence'
data = {p.name: json.loads(p.read_text(encoding='utf8')) for p in root.glob('*.json')}
with (root/'matrix.csv').open(encoding='utf8', newline='') as f:
    rows = list(csv.DictReader(f))
refs = [r['environment_or_log'] for r in rows if r['evidence_status'] == 'VERIFIED_RUNTIME_GEOMETRY']
assert len(refs) == 80 and len(rows) == 87
for ref in refs:
    name, pointer = ref.split('#/')
    obj = data[name]
    for key in pointer.split('/'):
        obj = obj[int(key)] if isinstance(obj, list) else obj[key]
    assert obj

p0, handoff, quarters, r3, r4, r6 = [data[k+'.json'] for k in ('p0','handoff','quarters','r3','r4','r6')]
assert sum(x['matched'] for x in handoff['exports'].values()) == 39
assert quarters['exports']['identical_90_270_pairs'] == 24
assert len(quarters['shared_all_four']) == 62
for angle, n, m in [(0,72,6), (180,72,6), (90,73,4), (270,78,5)]:
    traces = (handoff if angle in (0,180) else quarters)['traces']
    assert len(traces[f'full{angle}']['phases']['playing']['indices']) == n
    assert len(traces[f'job{angle}']['phases']['render']['indices']) == m
    frames = r3['renders'][str(angle)]['frames']
    assert len(frames) == 24 and all(x['cw'] == angle for x in frames.values())

assert len(p0) == len(r4['cases']) == 22
assert sum(len(c['viewer']) for c in r4['cases']) == 208
same = 0
for old, new in zip(p0, r4['cases'], strict=True):
    assert all(old[k] == new[k] for k in ('clip','source','inspector','expected_cw'))
    assert len(new['render']) == 3
    for x, y in zip(old['render'], new['render'], strict=True):
        assert (x['pixel_id'] == y['id']) == y['matches_p0']
        same += y['matches_p0']
    assert all(x['cw'] == new['expected_cw'] for x in [*new['viewer'].values(), *new['render']])
assert same == 57
assert [x['id'] for x in r4['rollback']['render']] == [x['pixel_id'] for x in p0[0]['render']]
long_run = r4['sustained']['frames']
assert len(long_run) == len({x['id'] for x in long_run}) == 786
assert all(x['cw'] == 90 and x['min_edge_peak'] > 0 for x in long_run)
for i, frame in r3['renders']['90']['frames'].items():
    assert frame['id'] == long_run[int(i)]['id']
assert len(r6['cases']) == 4 and sum(len(x['viewer']) for x in r6['cases']) == 64
for old, new in zip(r4['cases'][:4], r6['cases'], strict=True):
    assert all(x['cw'] == old['source'] for x in new['viewer'].values())
    assert [x['id'] for x in old['render']] == [x['id'] for x in new['render']]
for name in ('main90','second90'):
    frames = r6[name]['frames']
    assert len(frames) == 60 and all(x['cw'] == 90 and x['edge_peak'] > 0 for x in frames)
print('PASS: 80 measured rows, paired traces, four angles, controls, rollback, TIFF and H.264')
