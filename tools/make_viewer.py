"""Build Translation/viewer.html: one file to compare every translated page with the original. Usage: make_viewer.py [--height 2000]"""
import base64, csv, io, os, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from PIL import Image
H = int(sys.argv[2]) if len(sys.argv) > 2 else 2000; txt = {}; books = data()['left']['books']
if (TR / 'script.csv').exists():
    with open(TR / 'script.csv', encoding='utf-8-sig') as f:
        for i, a, b, note in list(csv.reader(f))[1:]: txt.setdefault(i, []).append([' - '.join(x for x in (a, note) if x), b])


def enc(im, q=80):
    o = io.BytesIO(); im.save(o, 'WEBP', quality=q, method=4); return 'data:image/webp;base64,' + base64.b64encode(o.getvalue()).decode()


def one(p):
    tr, so = Image.open(p).convert('RGB'), Image.open(need(SRC, p.stem, 'run extract.py for every translated page')).convert('RGB'); h = min(H, tr.height)
    s = lambda im: im.resize((round(im.width * h / im.height), h), Image.LANCZOS); a = s(tr); c = tr.copy(); c.thumbnail((300, 150)); b, n = p.stem[1:].split('_')
    return dict(id=p.stem, name=f"{books[int(b) - 1][:40]}, p.{n.lstrip('0') or 0}", short='p.' + (n.lstrip('0') or '0'), w=a.width, h=h, fr=enc(a), en=enc(s(so)), th=enc(c, 70), text=txt.get(p.stem, []))


with ThreadPoolExecutor(6) as x: D = list(x.map(one, sorted(q for q in PAGES.glob('b*_*') if q.suffix.lower() in IMG)))
if not D: sys.exit('Translation/pages/ is empty')
h = (Path(__file__).parent / 'viewer.html').read_text(encoding='utf-8').replace('__TARGET__', config()['target']['language']).replace('__SOURCE__', config()['source']['language'])
h = h.replace('/*DATA*/', json.dumps(D, ensure_ascii=False).replace('</', '<\\/')); (TR / 'viewer.html').write_text(h, encoding='utf-8')
print(len(D), 'pages,', round(len(h) / 1e6, 1), 'MB: Translation/viewer.html')
