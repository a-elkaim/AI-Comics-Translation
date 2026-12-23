"""Copy source pages into Translation/work/src/. Usage: extract.py <page id> ...   |   extract.py --missing
--missing takes every page of Hybrid/pages_not_replaced.csv whose reason starts with "No version"."""
import csv, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

want = sys.argv[1:] or sys.exit(__doc__)
if want == ['--missing']:
    with open(ROOT / 'Hybrid/pages_not_replaced.csv', encoding='utf-8-sig') as f:
        want = [r['id'] for r in csv.DictReader(f) if r['reason'].startswith('No version')]
P = source_pages()
bad = [w for w in want if w not in P]
if bad:
    sys.exit(f'Unknown page ids: {bad}. An id is b<book from 1>_<page number on 4 digits>, such as b1_0042')
SRC.mkdir(parents=True, exist_ok=True)
for b in sorted({P[w][0] for w in want}):
    path = archive('source', data()['left']['books'][b])
    with tempfile.TemporaryDirectory() as t:
        if zipfile.is_zipfile(path):
            z = zipfile.ZipFile(path); names = {os.path.basename(n): n for n in z.namelist()}; get = lambda n: z.read(names[n])
        else:
            z = None; files = unpack(path, Path(t)); get = lambda n: files[n].read_bytes()
        for w in want:
            if P[w][0] == b:
                (SRC / (w + Path(P[w][1]).suffix.lower())).write_bytes(get(P[w][1]))
        if z: z.close()
print(len(want), 'pages in', SRC.relative_to(ROOT))
