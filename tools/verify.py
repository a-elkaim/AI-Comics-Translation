"""Final check of the hybrid books against the originals. Usage: verify.py"""
import csv, hashlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
sha = lambda b: hashlib.sha256(b).digest(); L = data()['left']; tag, T = config()['source']['tag'], config()['target']['tag']; bad = []; n = {}
ref = {p.stem: sha(p.read_bytes()) for p in PAGES.glob('b*_*')} if PAGES.exists() else {}; seen = set()
for b, name in enumerate(L['books']):
    want = [p for p in L['pages'] if p[0] == b]; path = ROOT / 'Hybrid' / f'{name} (Hybrid {T}-{tag}).cbz'
    with zipfile.ZipFile(path) as z:
        got = [x for x in z.namelist() if x != 'ComicInfo.xml']
        if len(got) != len(want): bad.append(f'{name}: {len(got)} pages instead of {len(want)}')
        for x, p in zip(got, want):
            pid = page_id(b + 1, p[1]); kind = 'translated' if f'_{T}-translated.' in x else 'kept' if re.search(rf'_{re.escape(tag)}\.\w+$', x) else 'replaced'; n[kind] = n.get(kind, 0) + 1
            if f'_p{p[1].zfill(4)}_' not in x: bad.append(f'{x}: wrong place')
            if kind == 'translated':
                seen.add(pid)
                if sha(z.read(x)) != ref.get(pid): bad.append(f'{pid}: not the page of Translation/pages')
bad += [f'{p}: in Translation/pages but not used (a real page exists, or run make_hybrid.py again)' for p in sorted(set(ref) - seen)]
print(n); print('\n'.join(bad) if bad else 'Everything matches'); sys.exit(bool(bad))
