#!/usr/bin/env python
"""Compare two editions of a comic collection page by page, using the ARTWORK (not the text).

    python compare_comics.py                      # English/ vs French/ -> comparison_report/
    python compare_comics.py --left A --right B --out DIR [--no-cache]

Needs: pip install opencv-python numpy.  CBR files are opened with Windows' built-in tar.exe.
The comics are only ever read, never modified.

How it works
  1. Read each page, keep a thumbnail and up to 600 SIFT artwork features.
  2. Look up every French page's features in all English pages -> a few candidates each,
     plus candidates from a plain thumbnail comparison.
  3. Check each candidate geometrically (RANSAC) and compare the pictures once aligned.
     ALL valid matches are kept, because the English books can contain an issue twice.
  4. Pages with hardly any artwork (title cards, credits) are matched only when the
     neighbouring pages agree, since the same template is reused many times.
"""
import os
for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_v] = '1'          # we run many pages in parallel instead
import argparse, csv, hashlib, html, json, pickle, re, shutil, subprocess, tempfile, time, zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np

IMG = ('.jpg', '.jpeg', '.png', '.webp')
WORKERS = max(2, min(24, (os.cpu_count() or 4) - 4))   # leave some CPU for the user
H = 1000                                               # working page height in pixels
cv2.setNumThreads(1)                                   # we parallelise per page instead


def natural(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', s)]


# ---------------------------------------------------------------- 1. reading pages
def page_label(name):
    stem = Path(name).stem
    m = re.search(r'(\d+(?:-\d+)?)$', stem)
    if stem.lower().startswith('zzz') or not m:
        return stem
    return '-'.join(str(int(x)) for x in m.group(1).split('-'))


def analyse(data, name):
    im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_REDUCED_COLOR_2)
    if im is None:
        return dict(name=name, label=page_label(name), bad=True)
    h, w = im.shape[:2]
    im = cv2.resize(im, (max(1, round(w * H / h)), H), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    kp, des = cv2.SIFT_create(nfeatures=600).detectAndCompute(g, None)
    W = g.shape[1]
    c = g[int(H * .04):int(H * .96), int(W * .04):max(int(W * .96), int(W * .04) + 1)]
    v = cv2.GaussianBlur(cv2.resize(c, (24, 36), interpolation=cv2.INTER_AREA), (3, 3), 0).astype(np.float32).ravel()
    v -= v.mean()
    thumb = cv2.resize(im, (max(1, round(W * .3)), 300), interpolation=cv2.INTER_AREA)
    return dict(name=name, label=page_label(name), bad=False, wide=w > h, size=(w * 2, h * 2),
                pts=np.float32([k.pt for k in kp]).reshape(-1, 2),
                des=des.astype(np.uint8) if des is not None else np.zeros((0, 128), np.uint8),
                vec=v / (np.linalg.norm(v) + 1e-3), contrast=float(v.std()),
                gray=cv2.resize(g, (max(1, W // 4), H // 4), interpolation=cv2.INTER_AREA),
                thumb=cv2.imencode('.jpg', thumb, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes())


def work(job):
    """Worker process: analyse a slice of one book."""
    path, names = job
    if path:
        with zipfile.ZipFile(path) as z:
            return [analyse(z.read(n), os.path.basename(n)) for n in names]
    return [analyse(Path(n).read_bytes(), os.path.basename(n)) for n in names]


def read_book(path, pool, cache, use_cache):
    st = path.stat()
    key = hashlib.sha1(f'v2|{path.resolve()}|{st.st_size}|{st.st_mtime_ns}'.encode()).hexdigest()[:20]
    cf = cache / f'{key}.pkl'
    if use_cache and cf.exists():
        return pickle.loads(cf.read_bytes())
    tmp = None
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                names = sorted((n for n in z.namelist() if n.lower().endswith(IMG)), key=natural)
            src = str(path)
        else:
            tmp = tempfile.mkdtemp(prefix='comic_')
            tar = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'tar.exe'
            subprocess.run([str(tar) if tar.exists() else 'bsdtar', '-xf', str(path.resolve()), '-C', tmp], check=True)
            names = [str(p) for p in sorted((p for p in Path(tmp).rglob('*') if p.suffix.lower() in IMG),
                                            key=lambda p: natural(p.name))]
            src = None
        pages = [p for part in pool.map(work, [(src, names[k:k + 24]) for k in range(0, len(names), 24)]) for p in part]
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    cf.write_bytes(pickle.dumps(pages, protocol=4))
    return pages


def load_side(folder, pool, cache, use_cache):
    books = sorted((p for p in Path(folder).iterdir() if p.suffix.lower() in ('.cbz', '.cbr', '.zip', '.rar')),
                   key=lambda p: natural(p.name))
    if not books:
        raise SystemExit(f'No comics found in {folder}')
    pages = []
    with ThreadPoolExecutor(6) as bp:
        for bi, ps in enumerate(bp.map(lambda p: read_book(p, pool, cache, use_cache), books)):
            for i, p in enumerate(ps):
                if p['bad']:
                    raise SystemExit(f"Unreadable image: {books[bi].name} / {p['name']}")
                p.update(book=bi, pos=i, plain=is_plain(p))
                pages.append(p)
    return [b.stem for b in books], pages


# ---------------------------------------------------------------- 2. candidates
def thumb_scores(L, R):
    return np.array([p['vec'] for p in R]) @ np.array([p['vec'] for p in L]).T


def vote(job):
    """Worker process: nearest features of every right page inside one chunk of left pages."""
    tmp, n, nl = job
    cv2.setNumThreads(1)
    cv2.setRNGSeed(1)
    q, d = np.load(f'{tmp}/q.npz'), np.load(f'{tmp}/{n}.npz')
    Q, qr, des, own = q['Q'].astype(np.float32), q['qr'], d['des'].astype(np.float32), d['own']
    index = cv2.flann.Index(des, dict(algorithm=1, trees=4))
    ids, d2 = index.knnSearch(Q, 2, params=dict(checks=48))
    ok = d2 < 230 ** 2
    return np.repeat(qr, 2).reshape(-1, 2)[ok] * nl + own[ids[ok]]


def candidates(L, R, S, pool):
    """(left, right) index pairs worth checking. Each left BOOK gets its own shortlist,
    so a page printed in two books is found in both."""
    cand = set()
    lbook = np.array([p['book'] for p in L])
    Q = np.vstack([p['des'][::2] for p in R]).astype(np.uint8)
    qr = np.concatenate([np.full(len(p['des'][::2]), i) for i, p in enumerate(R)])
    chunks = []
    for b in np.unique(lbook):
        ids = np.where(lbook == b)[0]
        for r, row in enumerate(np.argsort(-S[:, ids], axis=1)[:, :4]):
            cand.update((int(ids[k]), r) for j, k in enumerate(row) if j == 0 or S[r, ids[k]] > .85)
        chunks += [ids[k:k + 150] for k in range(0, len(ids), 150)]
    tmp = tempfile.mkdtemp(prefix='comic_')
    try:
        np.savez(f'{tmp}/q.npz', Q=Q, qr=qr)
        jobs = []
        for n, ids in enumerate(chunks):
            np.savez(f'{tmp}/{n}.npz', des=np.vstack([L[i]['des'] for i in ids]),
                     own=np.concatenate([np.full(len(L[i]['des']), i) for i in ids]))
            jobs.append((tmp, n, len(L)))
        keys = np.concatenate(list(pool.map(vote, jobs)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    per = defaultdict(list)
    for k, n in zip(*np.unique(keys, return_counts=True)):
        if n >= 6:
            r, l = divmod(int(k), len(L))
            per[r, lbook[l]].append((int(n), l))
    for (r, _), v in per.items():
        cand.update((l, r) for n, l in sorted(v, reverse=True)[:6])
    return sorted(cand)


# ---------------------------------------------------------------- 3. verification
def verify(a, b):
    """Align page a onto page b. None when the artwork is not the same."""
    if len(a['des']) < 8 or len(b['des']) < 8:
        return None
    da, db = a['des'].astype(np.float32), b['des'].astype(np.float32)
    D = (db * db).sum(1)[:, None] + (da * da).sum(1)[None] - 2 * db @ da.T
    two = np.argpartition(D, 1, axis=1)[:, :2]
    rows = np.arange(len(D))
    d1, d2 = D[rows, two[:, 0]], D[rows, two[:, 1]]
    g = np.where(d1 < .78 ** 2 * d2)[0]
    if len(g) < 8:
        return None
    pa, pb = a['pts'][two[g, 0]], b['pts'][g]
    cv2.setRNGSeed(1)
    M, inl = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=6, maxIters=3000)
    if M is None:
        return None
    ok = inl.ravel() > 0
    n, scale = int(ok.sum()), float(np.hypot(M[0, 0], M[1, 0]))
    if n < 10 or not .15 < scale < 6 or abs(np.arctan2(M[1, 0], M[0, 0])) > .1:
        return None
    ga, gb = a['gray'], b['gray']
    M4 = M.copy(); M4[:, 2] /= 4
    hb, wb = gb.shape
    wa = cv2.warpAffine(ga, M4, (wb, hb), flags=cv2.INTER_AREA)
    mask = cv2.warpAffine(np.full_like(ga, 255), M4, (wb, hb), flags=cv2.INTER_NEAREST) > 0
    cov_b = float(mask.mean())                                               # share of b covered by a
    cov_a = min(1., float(mask.sum()) / (ga.size * scale * scale + 1e-6))    # share of a visible in b
    if mask.sum() < 400:
        return None
    x, y = (cv2.GaussianBlur(i, (0, 0), 2).astype(np.float32) for i in (wa, gb))

    def corr(m):
        u, v = x[m] - x[m].mean(), y[m] - y[m].mean()
        return float((u * v).sum() / (np.sqrt((u * u).sum() * (v * v).sum()) + 1e-3))
    lo, hi = np.percentile(pb[ok], [2, 98], axis=0) / 4
    box = np.zeros_like(mask)
    box[int(lo[1]):int(hi[1]) + 1, int(lo[0]):int(hi[0]) + 1] = True
    area = float(np.prod(hi - lo))
    box &= mask
    # Where do the two pictures really agree? Local correlation, or both flat with the same tone.
    f = lambda i: cv2.blur(i, (17, 17))
    mx, my = f(x), f(y)
    vx, vy = np.maximum(f(x * x) - mx * mx, 0), np.maximum(f(y * y) - my * my, 0)
    local = (f(x * y) - mx * my) / np.sqrt(vx * vy + 1e-3)
    flat = (vx < 9) & (vy < 9)
    agree = float((np.where(flat, np.abs(mx - my) < 12, local > .7) & mask).sum())
    return dict(n=n, frac=n / len(g), scale=scale, ncc=corr(mask), cov_a=cov_a, cov_b=cov_b,
                box_ncc=corr(box) if box.sum() > 50 else 0.,       # similarity inside the shared artwork only
                share_b=area / gb.size,
                agree_b=agree / gb.size, agree_a=min(1., agree / (ga.size * scale * scale)))   # share of each page


def is_plain(p):
    """Title cards, credits, blank pages: too little artwork to identify the page on its own."""
    g = p['gray']
    return len(p['des']) < 60 or float((np.abs(g.astype(int) - int(np.median(g))) > 24).mean()) < .16


def kind_of(v, a, b):
    """same = same page; reframed = same picture presented differently; related = artwork merely reused."""
    lo, hi = sorted((v['cov_a'], v['cov_b']))
    whole = lo >= .95 and v['ncc'] >= .85
    half_spread = a['wide'] != b['wide'] and .4 <= lo <= .6 and hi >= .95 and v['ncc'] >= .93
    if v['share_b'] > .12 and (whole or half_spread):
        return 'same'
    if (v['n'] >= 18 and v['frac'] >= .5 or v['n'] >= 40 and v['frac'] >= .35) and v['box_ncc'] >= .75 \
            and max(v['agree_a'], v['agree_b']) >= .45:
        return 'reframed'
    if v['n'] >= 25 and v['frac'] >= .5:
        return 'related'
    return None


def match(L, R, pool):
    """-> {(left, right): dict(kind=..., score=..., v=...)}"""
    S = thumb_scores(L, R)
    cand = candidates(L, R, S, pool)
    with ThreadPoolExecutor(WORKERS) as ex:
        ver = list(ex.map(lambda c: verify(L[c[0]], R[c[1]]), cand))
    links = {}
    for (l, r), v in zip(cand, ver):
        k = v and kind_of(v, L[l], R[r])
        # a page without real artwork proves nothing by itself: left to the neighbour check below
        # (unless the little artwork there is matches massively, as with a sparse cover)
        sparse = L[l]['plain'] or R[r]['plain']
        if k == 'same' and sparse and min(v['cov_a'], v['cov_b']) < .85:
            k = 'reframed'
        if k and (k == 'related' or not sparse or (k == 'reframed' and v['n'] >= 150 and v['frac'] >= .85)):
            links[l, r] = dict(kind=k, score=round(max(v['ncc'], v['box_ncc'] if k != 'same' else -1), 3), v=v)
    # A right page that has its true counterpart: its weaker links are only reused artwork.
    has = {(r, L[l]['book']) for (l, r), x in links.items() if x['kind'] == 'same'}
    hasany = {r for r, _ in has}
    hasl = {l for (l, r), x in links.items() if x['kind'] == 'same'}
    for (l, r), x in links.items():
        if x['kind'] == 'reframed' and (r in hasany or l in hasl) and x['v']['box_ncc'] < .93:
            x['kind'] = 'related'
    # Neighbour check: fill the holes between matched pages (title cards, credits, near-blank pages).
    start = {}
    for i, p in enumerate(R):
        start.setdefault(p['book'], i)
    lstart = {}
    for i, p in enumerate(L):
        lstart.setdefault(p['book'], i)
    best = best_per_book(L, R, links)
    for lb in lstart:
        used = {l for (l, r), x in links.items() if x['kind'] in ('same', 'reframed')}
        for r, p in enumerate(R):
            now = best.get((r, lb))
            opts = set()
            for step in (-1, 1):
                for d in range(1, 6):
                    q = r + step * d
                    if not 0 <= q < len(R) or R[q]['book'] != p['book']:
                        break
                    if (q, lb) in best:
                        l0 = best[q, lb]
                        opts.update(range(l0 - step, l0 - step * (d + 3), -step))
                        break
            opts = [l for l in opts if 0 <= l < len(L) and L[l]['book'] == lb and l not in used]
            opts = [l for l in opts if L[l]['wide'] == p['wide'] and (
                S[r, l] >= .80 or (L[l]['contrast'] < 3 and p['contrast'] < 3))]
            if now is not None:
                # Already matched: only move it if it sits far away and the page in place looks at least as close.
                near = [best[q, lb] - q for q in range(r - 5, r + 6) if q != r and (q, lb) in best and R[q]['book'] == p['book']]
                if not near or abs(now - r - np.median(near)) <= 8:
                    continue
                opts = [l for l in opts if S[r, l] >= max(.93, S[r, now])]
                if opts:
                    for l in [l for l, q in links if q == r and L[l]['book'] == lb]:
                        links[l, r]['kind'] = 'related'
            if opts:
                l = max(opts, key=lambda l: S[r, l])
                links[l, r] = dict(kind='position', score=round(float(S[r, l]), 3), v=None)
                used.add(l)
    # Template pages (rosters, chapter cards) look like each other: keep only the one in reading order.
    best = best_per_book(L, R, links)
    for (l, r), x in links.items():
        if x['kind'] == 'same' and best[r, L[l]['book']] != l:
            x['kind'] = 'related'
    return links, len(cand)


def best_per_book(L, R, links):
    """(right page, left book) -> its left page; repeated pages are resolved by reading order."""
    opts = defaultdict(list)
    for (l, r), x in links.items():
        if x['kind'] != 'related':
            opts[r, L[l]['book']].append((x['kind'] != 'reframed', x['score'], l))
    sure = {k: v[0][2] for k, v in opts.items() if len(v) == 1 and v[0][0]}
    out = {}
    for (r, b), v in opts.items():
        near = [sure[q, b] - q for q in range(r - 6, r + 7) if (q, b) in sure and R[q]['book'] == R[r]['book']]
        want = r + float(np.median(near)) if near else None
        out[r, b] = max(v, key=lambda t: (t[0], -min(abs(t[2] - want), 50) if want is not None else 0, t[1]))[2]
    return out


# ---------------------------------------------------------------- 5. report
def runs(seq, gap=1):
    """[(a, b)] -> consecutive stretches [(first, last, count)] with b advancing by at most `gap`."""
    out = []
    for a, b in seq:
        if out and 0 < b - out[-1][-1][1] <= gap:
            out[-1].append((a, b))
        else:
            out.append([(a, b)])
    return out


def rng(pages, i, j):
    return f"p.{pages[i]['label']}" if i == j else f"p.{pages[i]['label']}\u2013{pages[j]['label']}"


CSS = """:root{color-scheme:light dark}body{font:15px/1.5 system-ui,sans-serif;max-width:1240px;margin:2rem auto;padding:0 1rem}
h2{margin-top:2.5rem;border-bottom:1px solid #8886;padding-bottom:.3rem}table{border-collapse:collapse;width:100%}
td,th{padding:.4rem .6rem;border-bottom:1px solid #8884;text-align:left;vertical-align:top}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.g{display:flex;flex-wrap:wrap;gap:12px;margin:.6rem 0 1.4rem}figure{margin:0;font-size:12px}figure img{height:210px;display:block;background:#8883;border:1px solid #8886}
.pair{border:1px solid #8886;border-radius:6px;padding:6px}.pair>div{display:flex;gap:4px}.pair img{height:210px;border:0}
summary{cursor:pointer;padding:.3rem 0;font-weight:600}.m{opacity:.7}nav a{margin-right:1rem}"""


def correct(path, lb, rb, L, R, links):
    """Apply pairs checked by eye (corrections.json); each replaces the page's other links in that left book."""
    if not Path(path).exists():
        return
    for c in json.loads(Path(path).read_text(encoding='utf-8')):
        l = next(i for i, p in enumerate(L) if lb[p['book']].startswith(c['left_book']) and p['label'] == c['left_page'])
        r = next(i for i, p in enumerate(R) if rb[p['book']].startswith(c['right_book']) and p['label'] == c['right_page'])
        for k in [k for k in links if k[1] == r and L[k[0]]['book'] == L[l]['book']]:
            del links[k]
        links[l, r] = dict(kind='position', score=1.0, v=None)


def report(out, lname, rname, lb, rb, L, R, links):
    e = html.escape
    (out / 'thumbs').mkdir(parents=True, exist_ok=True)

    def src(side, i):
        return f'thumbs/{side}{i:05d}.jpg'
    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(lambda t: (out / src(*t[:2])).write_bytes(t[2]),
                    [('L', i, p['thumb']) for i, p in enumerate(L)] + [('R', i, p['thumb']) for i, p in enumerate(R)]))
    best = best_per_book(L, R, links)
    real = {k: x for k, x in links.items() if x['kind'] != 'related'}
    lm, rm, rel_l, rel_r = (defaultdict(list) for _ in range(4))
    for (l, r), x in sorted(links.items()):
        (rel_l if x['kind'] == 'related' else lm)[l].append(r)
        (rel_r if x['kind'] == 'related' else rm)[r].append(l)
    prime = {}
    for r in range(len(R)):
        o = [best[r, b] for b in range(len(lb)) if (r, b) in best]
        if o:
            prime[r] = max(o, key=lambda l: (links[l, r]['kind'] == 'same', links[l, r]['kind'] == 'position', -l))
    ORDER = ('same', 'position', 'reframed')


    def st(i, right):
        ks = {links[(o, i) if right else (i, o)]['kind'] for o in (rm if right else lm)[i]}
        return next((k for k in ORDER if k in ks), 'only')
    ls, rs = [st(i, False) for i in range(len(L))], [st(i, True) for i in range(len(R))]
    where = lambda side, i: f"{(lb if side == 'L' else rb)[(L if side == 'L' else R)[i]['book']]}, p.{(L if side == 'L' else R)[i]['label']}"

    def fig(side, i, extra=''):
        P = L if side == 'L' else R
        return (f'<figure><a href="{src(side, i)}"><img loading="lazy" src="{src(side, i)}" alt=""></a>'
                f'<figcaption>p.{e(P[i]["label"])}{extra}</figcaption></figure>')

    def pair(l, r):
        x = links[l, r]
        return (f'<div class="pair"><div>{fig("R", r)}{fig("L", l)}</div><span class="m">{e(rb[R[r]["book"]])}<br>'
                f'{e(lb[L[l]["book"]][:48])}<br>similarity {x["score"]:.2f}</span></div>')
    h = [f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{e(lname)} vs {e(rname)}</title><style>{CSS}</style>',
         f'<h1>{e(lname)} vs {e(rname)}: page comparison</h1>',
         '<p>Pages are compared by artwork; text and lettering are ignored. Page numbers come from the file names inside each archive.</p>',
         '<nav><a href="#sum">Summary</a><a href="#map">Where each book is</a><a href="#ro">Only in ' + e(rname) + '</a><a href="#lo">Only in ' + e(lname) +
         '</a><a href="#dup">Duplicates</a><a href="#ref">Reframed</a><a href="#low">Least similar</a><a href="#all">All pairs</a></nav>', '<h2 id="sum">Summary</h2>']
    stats = {}
    for nm, books, P, s in ((rname, rb, R, rs), (lname, lb, L, ls)):
        h.append(f'<h3>{e(nm)}</h3><table><tr><th>Book<th class=n>Pages<th class=n>Same page<th class=n>Design page (by position)<th class=n>Same art, reframed<th class=n>Only in {e(nm)}</tr>')
        tot = Counter(s)
        rows = [(b, Counter(s[i] for i, p in enumerate(P) if p['book'] == bi)) for bi, b in enumerate(books)] + [('Total', tot)]
        stats[nm] = {b: dict(c, total=sum(c.values())) for b, c in rows}
        for b, c in rows:
            h.append(f'<tr><td>{e(b)}<td class=n>{sum(c.values())}' + ''.join(f'<td class=n>{c[k]}' for k in ORDER + ('only',)) + '</tr>')
        h.append('</table>')
    h.append(f'<p class="m"><b>Same page</b>: identical artwork. <b>Design page</b>: almost no artwork (title card, blank), accepted because it sits in the same place. '
             '<b>Reframed</b>: same picture but cropped, framed or combined (mostly covers). <b>Only in</b>: no counterpart; may still reuse a crop of a panel.</p>')
    # map
    h.append(f'<h2 id="map">Where each {e(rname)} book is in {e(lname)}</h2><p>Consecutive stretches, in {e(rname)} reading order. A stretch can skip up to 3 pages. Isolated reframed covers are left out.</p><table><tr><th>{e(rname)} book<th>{e(lname)} location</tr>')
    maps = {}
    for bi, b in enumerate(rb):
        cell = []
        for li, lbk in enumerate(lb):
            seq = [(r, best[r, li]) for r, p in enumerate(R) if p['book'] == bi and (r, li) in best and links[best[r, li], r]['kind'] != 'reframed']
            rr = [x for x in runs(seq, 4) if len(x) >= 3]
            if rr:
                txt = [f"{rng(R, x[0][0], x[-1][0])} \u2192 {rng(L, x[0][1], x[-1][1])}" for x in rr]
                maps.setdefault(b, {})[lbk] = txt
                cell.append(f'<b>{e(lbk)}</b><br>' + '<br>'.join(map(e, txt)))
        h.append(f'<tr><td>{e(b)}<td>{"<br>".join(cell) or "\u2014"}</tr>')
    h.append('</table>')
    h.append('<h3>Different reading order</h3>')
    order = []
    for bi, b in enumerate(rb):
        for li, lbk in enumerate(lb):
            seq = [(r, best[r, li]) for r, p in enumerate(R) if p['book'] == bi and (r, li) in best and links[best[r, li], r]['kind'] == 'same']
            rr = [x for x in runs(seq, 4) if len(x) >= 3]
            for x, y in zip(rr, rr[1:]):
                if y[0][1] < x[-1][1]:
                    order.append(f'{b}: {rng(R, x[0][0], x[-1][0])} then {rng(R, y[0][0], y[-1][0])} is {rng(L, x[0][1], x[-1][1])} then {rng(L, y[0][1], y[-1][1])} in {lbk}')
    h.append('<ul>' + ''.join(f'<li>{e(o)}</li>' for o in order) + '</ul>' if order else '<p>None.</p>')
    # only
    blocks = {}
    for nm, sid, side, books, P, s, rel, oside in ((rname, 'ro', 'R', rb, R, rs, rel_r, 'L'), (lname, 'lo', 'L', lb, L, ls, rel_l, 'R')):
        h.append(f'<h2 id="{sid}">Only in {e(nm)}</h2>')
        for bi, b in enumerate(books):
            ids = [i for i, p in enumerate(P) if p['book'] == bi and s[i] == 'only']
            rr = [(x[0][0], x[-1][0]) for x in runs([(i, i) for i in ids])]
            blocks.setdefault(nm, {})[b] = [rng(P, *x) for x in rr]
            big = [x for x in rr if x[1] - x[0] >= 3]
            small = [i for x in rr if x[1] - x[0] < 3 for i in range(x[0], x[1] + 1)]
            h.append(f'<h3>{e(b)} <span class="m">({len(ids)} pages)</span></h3>')
            note = lambda i: f'<br>art reused from<br>{e((rb if oside == "R" else lb)[(R if oside == "R" else L)[rel[i][0]]["book"]][:26])} p.{e((R if oside == "R" else L)[rel[i][0]]["label"])}' if rel[i] else ''
            for x in big:
                h.append(f'<details><summary>{e(rng(P, *x))}: {x[1] - x[0] + 1} consecutive pages</summary><div class=g>{"".join(fig(side, i, note(i)) for i in range(x[0], x[1] + 1))}</div></details>')
            if small:
                h.append(f'<details><summary>Isolated pages (1 to 3 in a row): {len(small)}</summary><div class=g>{"".join(fig(side, i, note(i)) for i in small)}</div></details>')
    # duplicates between left books
    h.append(f'<h2 id="dup">Printed twice in {e(lname)}</h2><p>{e(rname)} pages found in more than one {e(lname)} book.</p><table>')
    dups = []
    for a in range(len(lb)):
        for c in range(a + 1, len(lb)):
            seq = [r for r in range(len(R)) if (r, a) in best and (r, c) in best and links[best[r, a], r]['kind'] == links[best[r, c], r]['kind'] == 'same']
            if seq:
                dups.append((lb[a], lb[c], len(seq)))
                rr = [(x[0][0], x[-1][0]) for x in runs([(i, i) for i in seq], 4)]
                h.append(f'<tr><td>{e(lb[a])}<br>{e(lb[c])}<td class=n>{len(seq)} pages<td>' + '<br>'.join(e(f"{rb[R[x[0]]['book']]} {rng(R, *x)} \u2192 {rng(L, best[x[0], a], best[x[1], a])} and {rng(L, best[x[0], c], best[x[1], c])}") for x in rr) + '</tr>')
    h.append('</table>')
    h.append(f'<h2 id="ref">Same art, reframed</h2><p>{e(rname)} on the left, {e(lname)} on the right.</p><div class=g>' + ''.join(pair(l, r) for (l, r), x in sorted(real.items(), key=lambda t: t[0][1]) if x['kind'] == 'reframed') + '</div>')
    low = sorted((k for k, x in real.items() if x['kind'] == 'same' and x['score'] < .97), key=lambda k: real[k]['score'])
    h.append(f'<h2 id="low">Matched pages that look least alike</h2><p>Same page, but the picture differs most: recolouring, moved lettering, repainted sound effects or a different crop. {len(low)} pairs score below 0.97; up to 80 shown.</p><div class=g>' + ''.join(pair(*k) for k in low[:80]) + '</div>')
    h.append('<h2 id="all">All matched pairs</h2>')
    for bi, b in enumerate(rb):
        ps = [(prime[r], r) for r, p in enumerate(R) if p['book'] == bi and r in prime]
        h.append(f'<details><summary>{e(b)} ({len(ps)})</summary><div class=g>{"".join(pair(*k) for k in ps)}</div></details>')
    (out / 'report.html').write_text('\n'.join(h), encoding='utf-8')
    NAMES = dict(same='same page', position='design page (by position)', reframed='same art, reframed', only='only here')
    for fn, side, books, P, s, m, rel, O, ob in (('pages_right.csv', 'R', rb, R, rs, rm, rel_r, L, lb), ('pages_left.csv', 'L', lb, L, ls, lm, rel_l, R, rb)):
        fn = f"{(rname if side == 'R' else lname).lower()}_pages.csv"
        with open(out / fn, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f); w.writerow(['book', 'page', 'file', 'status', 'similarity', 'matches', 'art also reused in'])
            for i, p in enumerate(P):
                sc = [links[(o, i) if side == 'R' else (i, o)]['score'] for o in m[i]]
                w.writerow([books[p['book']], p['label'], p['name'], NAMES[s[i]], max(sc) if sc else ''] +
                           [' | '.join(f"{ob[O[o]['book']]} p.{O[o]['label']}" for o in q[i]) for q in (m, rel)])
    side = lambda name, books, P, s: dict(name=name, books=books, pages=[[p['book'], p['label'], p['name'], k, int(p['wide'])] for p, k in zip(P, s)])
    data = dict(left=side(lname, lb, L, ls), right=side(rname, rb, R, rs),
                links=[[l, r, x['kind'], x['score']] for (l, r), x in sorted(links.items())],
                best=[[r, b, l] for (r, b), l in sorted(best.items())])
    (out / 'data.json').write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    js = dict(stats=stats, order=order, maps=maps, only=blocks, duplicates=dups, least_similar=len(low))
    (out / 'summary.json').write_text(json.dumps(js, indent=1, ensure_ascii=False), encoding='utf-8')
    return js


def main():
    ap = argparse.ArgumentParser(description='Compare two editions of a comic collection by artwork.')
    ap.add_argument('--left', default='English'); ap.add_argument('--right', default='French')
    ap.add_argument('--out', default='comparison_report')
    ap.add_argument('--no-cache', action='store_true', help='re-read every page even if already analysed')
    a = ap.parse_args()
    t = time.time()
    cache = Path(tempfile.gettempdir()) / 'compare_comics_cache'
    cache.mkdir(exist_ok=True)
    with ProcessPoolExecutor(WORKERS) as pool, ThreadPoolExecutor(2) as two:
        (lb, L), (rb, R) = two.map(lambda f: load_side(f, pool, cache, not a.no_cache), (a.left, a.right))
        print(f'{len(L)} + {len(R)} pages read ({time.time() - t:.0f}s)', flush=True)
        links, nc = match(L, R, pool)
    print(f'{nc} candidate pairs checked ({time.time() - t:.0f}s)', flush=True)
    correct('corrections.json', lb, rb, L, R, links)
    js = report(Path(a.out), Path(a.left).name, Path(a.right).name, lb, rb, L, R, links)
    for nm, s in js['stats'].items():
        print(nm, s['Total'])
    print(f"Report: {Path(a.out).resolve() / 'report.html'} ({time.time() - t:.0f}s)")
    return L, R, links


if __name__ == '__main__':
    main()
