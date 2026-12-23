"""Save finished pages into Translation/pages/ and rebuild Translation/script.csv. Usage: export.py [page id ...]"""
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from PIL import Image
PAGES.mkdir(parents=True, exist_ok=True)
for w in ids(sys.argv[1:]):
    s = Image.open(need(SRC, w, 'run extract.py')); im = Image.open(need(OUT, w, 'run letter.py')).convert('RGB')
    if s.size != im.size: sys.exit(f'{w}: the size changed')
    im.save(PAGES / f'{w}.jpg', quality=96, subsampling=0, dpi=s.info.get('dpi', (72, 72))); print('saved', w)
rows = []
for p in sorted(TEXT.glob('b*_*.json')):
    T = json.loads(p.read_text(encoding='utf-8')); f = BLOCKS / p.name; B = json.loads(f.read_text(encoding='utf-8')) if f.exists() else []; one = lambda s: s.replace('\n', ' ').replace('*', '')
    for i, t in T.get('blocks', {}).items(): rows.append([p.stem, B[int(i)]['text'], one(t if isinstance(t, str) else t['text']), T.get('note', '')])
    for e in T.get('boxes', []): rows.append([p.stem, e.get('original', ''), one(e['text']), e.get('note', T.get('note', ''))])
    for S in T.get('signs', []): rows.append([p.stem, S.get('original', '(sign)'), ' '.join(one(x['text']) for x in S['texts']), S.get('note', '')])
with open(TR / 'script.csv', 'w', newline='', encoding='utf-8-sig') as o:
    csv.writer(o).writerows([['id', 'original', 'translation', 'note'], *rows])
print(len(rows), 'lines in Translation/script.csv')
