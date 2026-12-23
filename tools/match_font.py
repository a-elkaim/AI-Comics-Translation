"""Rank fonts by how close they are to the original lettering of one block.
Usage: match_font.py <page id> <block number> "<first line|second line|...>" <font file> ...
Type the text exactly as printed, with | between the lines. Prints a score (1 = identical) and the width factor to use,
and writes Translation/work/fonts.png with the best candidates under the original."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
if len(sys.argv) < 5: sys.exit(__doc__)
pid, bi, text, files = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:]


def tight(a, t=.4):
    y, x = np.flatnonzero((a > t).any(1)), np.flatnonzero((a > t).any(0)); return a[y[0]:y[-1] + 1, x[0]:x[-1] + 1]


def runs(v):
    e = np.flatnonzero(np.diff(np.r_[0, v.astype(int), 0])); return list(zip(e[::2], e[1::2]))


x0, y0, x1, y1 = json.loads((BLOCKS / f'{pid}.json').read_text(encoding='utf-8'))[bi]['xyxy']
g = cv2.imdecode(np.fromfile(str(need(SRC, pid, 'run extract.py')), np.uint8), 0)[max(0, y0 - 3):y1 + 3, max(0, x0 - 4):x1 + 4].astype(float)
bg = np.median(g); m = np.clip(np.abs(g - bg) / max(np.percentile(np.abs(g - bg), 97), 1), 0, 1); c = (m > .4).sum(1); L = text.split('|')
R = [(a, b) for a, b in runs(c > max(2, .04 * c.max())) if b - a > 9]
if len(R) != len(L): sys.exit(f'{len(R)} lines found in the image but {len(L)} given')
W = []
for (a, b), line in zip(R, L):
    q = m[max(0, a - 1):b + 1]; seg = runs((q > .4).any(0)); ws = line.split(' '); gaps = sorted((v[0] - u[1] for u, v in zip(seg, seg[1:])), reverse=True)
    cut = gaps[len(ws) - 2] if 1 < len(ws) <= len(gaps) + 1 else 999; o = [list(seg[0])]
    for u, v in zip(seg, seg[1:]):
        if v[0] - u[1] >= cut: o.append(list(v))
        else: o[-1][1] = v[1]
    if len(o) == len(ws): W += [(tight(q[:, u:v]), w) for (u, v), w in zip(o, ws) if len(w) > 2 and not set(w) & set(",.'’")]
if not W: sys.exit('No usable word: choose another block')


def rend(f, t):
    b = f.getbbox(t); im = Image.new('L', (b[2] - b[0] + 4, b[3] - b[1] + 4)); ImageDraw.Draw(im).text((2 - b[0], 2 - b[1]), t, font=f, fill=255); return tight(np.array(im) / 255.)


res = []
for p in files:
    try:
        f = ImageFont.truetype(p, 90); best = None
        for case in (str.upper, str.lower):
            s, asp = [], []
            for a, w in W:
                r = rend(f, case(w)); h, wd = a.shape; asp.append(wd / h / (r.shape[1] / r.shape[0])); q = cv2.resize(r, (wd, h), interpolation=cv2.INTER_AREA); s.append(np.minimum(q, a).sum() / np.maximum(q, a).sum())
            best = max(best or (0,), (float(np.mean(s)), float(np.mean(asp)), case))
        res.append((*best, p, f))
    except Exception as e: print('skipped', p, repr(e)[:80])
res.sort(key=lambda r: -r[0]); S = Image.new('RGB', (1900, 60 * (len(res[:15]) + 1) + 10), 'white'); D = ImageDraw.Draw(S); lab = ImageFont.load_default(20)
for k, r in enumerate([None] + res[:15]):
    x = 5
    for a, w in W[:5]:
        q = a if r is None else rend(r[4], r[2](w)); j = Image.fromarray((255 - q * 255).astype(np.uint8)); j = j.resize((max(1, int(j.width * 46 / j.height)), 46)); S.paste(j, (x, 5 + 60 * k)); x += j.width + 25
    D.text((1350, 15 + 60 * k), 'ORIGINAL' if r is None else f'{os.path.basename(r[3])}  {r[0]:.2f}  width {r[1]:.2f}', font=lab, fill='red' if r is None else 'black')
    if r: print(f"{r[0]:.3f}  width {r[1]:.2f}  {'lowercase letters  ' if r[2] is str.lower else ''}{r[3]}")
S.save(WORK / 'fonts.png')
