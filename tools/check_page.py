"""Check that nothing changed outside the text areas. Usage: check_page.py [page id ...]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import cv2, numpy as np
rd = lambda p: cv2.imdecode(np.fromfile(str(p), np.uint8), 1).astype(int)
bad = 0
for w in ids(sys.argv[1:]):
    a, b, T = rd(need(SRC, w, 'run extract.py')), rd(need(OUT, w, 'run letter.py')), text_of(w)
    if a.shape != b.shape: sys.exit(f'{w}: the size changed')
    d = (np.abs(a - b).max(2) > 25).astype(np.uint8); H, W = d.shape; R = []
    if T.get('blocks') or T.get('clean'):
        B = json.loads((BLOCKS / f'{w}.json').read_text(encoding='utf-8')); R += [B[int(i)]['xyxy'] for i in [*T.get('blocks', {}), *T.get('clean', [])]]
    for e in T.get('boxes', []): R += [e['box']] + ([e['erase']] if isinstance(e.get('erase'), list) else [])
    for S in T.get('signs', []):
        for q in [*S.get('fill', []), *S.get('erase', []), *[x['corners'] for x in S['texts']]]:
            x, y = zip(*q); R.append([int(min(x)), int(min(y)), int(max(x)), int(max(y))])
    for x0, y0, x1, y1 in R: d[max(0, y0 - 30):y1 + 30, max(0, x0 - 45):x1 + 45] = 0
    n, _, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(d, np.ones((25, 25), np.uint8)))
    o = [tuple(int(v) for v in s[:4]) for s in st[1:]]; bad += len(o)
    print(w, f'CHANGED OUTSIDE THE TEXT (x, y, width, height): {o}' if o else 'only text areas changed')
sys.exit(1 if bad else 0)
