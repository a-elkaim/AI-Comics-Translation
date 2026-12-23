"""Write the translation into the cleaned pages. Usage: letter.py [page id ...]
Reads Translation/text/<id>.json (format: docs/text-format.md) and writes Translation/work/out/<id>.png."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

FONTS = config()['fonts']; PITCH, MIN = 1.375, .6      # line spacing and smallest size, as a share of the letter height
_f, _c = {}, {}


def path(p):
    q = Path(os.path.expandvars(p))
    return q if q.is_absolute() else ROOT / q


def covers(p, text):
    if p not in _c:
        _c[p] = set(TTFont(str(p), fontNumber=0, lazy=True).getBestCmap())
    return all(ord(c) in _c[p] for c in text if c not in '\n\u00a0*')


def pick(name, bold, text):
    """font entry of config.json that has every character of the text -> (path, axes, width)"""
    for n in dict.fromkeys((name, 'fallback')):
        if n not in FONTS:
            sys.exit(f'Font "{n}" is not in config.json')
        e = FONTS[n]; p = path(e.get('bold', e['regular']) if bold else e['regular'])
        if not p.exists():
            sys.exit(f'Font file not found: {p}')
        if covers(p, text):
            if n != name: print(f'   FALLBACK FONT used for: {text[:40]!r}')
            return p, e.get('bold_axes', e.get('axes')) if bold else e.get('axes'), e.get('width', 1)
    sys.exit(f'No font has every character of: {text!r}')


def font(p, axes, h):
    """font whose capitals are h pixels high"""
    k = (p, tuple(axes or ()), round(h * 4) / 4)
    if k not in _f:
        def make(s):
            f = ImageFont.truetype(str(p), s)
            if axes: f.set_variation_by_axes(axes)
            return f
        _f[k] = make(max(4, k[2] * 1000 / -make(1000).getbbox('H', anchor='ls')[1]))
    return _f[k]


def typo(t):
    """typography of the target language"""
    t = t.replace("'", '’').replace('...', '…')
    if config()['target']['iso'] == 'fr':
        t = re.sub(r' ([?!:;»])', '\u00a0\\1', t).replace('« ', '«\u00a0')
    return t


# ------------------------------------------------------------------ balloons: wrap the text inside the real shape
class Balloon:
    def __init__(self, name, text):
        self.f = {b: pick(name, b, typo(text)) for b in (0, 1)}
        if self.f[0][2] != 1:
            print(f'   note: "width" is ignored in balloons (font "{name}"). Use make_font.py instead')
        self.words, on = [], 0
        for w in typo(text).replace('\n', ' ').split(' '):
            if not w: continue
            a, b = w.startswith('*'), '*' in w[1:]
            self.words.append((w.replace('*', ''), 1 if on or a else 0))
            on = 0 if b else 1 if a else on

    def F(self, h, b): return font(self.f[b][0], self.f[b][1], h)
    def space(self, h): return self.F(h, 0).getlength(' ') * .85
    def width(self, ws, h): return sum(self.F(h, b).getlength(w) for w, b in ws) + self.space(h) * (len(ws) - 1)

    def wrap(self, wid, h):
        """most even wrapping into len(wid) lines, or None"""
        ws, n, L, INF = self.words, len(self.words), len(wid), 1e18
        best = [[INF] * (n + 1) for _ in range(L + 1)]; prev = [[0] * (n + 1) for _ in range(L + 1)]; best[0][0] = 0
        ww = {(a, e): self.width(ws[a:e], h) for a in range(n) for e in range(a + 1, min(n, a + 16) + 1)}
        for k in range(1, L + 1):
            for e in range(1, n + 1):
                for a in range(max(0, e - 16), e):
                    if best[k - 1][a] < INF and ww[a, e] <= wid[k - 1]:
                        c = best[k - 1][a] + ((wid[k - 1] - ww[a, e]) / max(wid[k - 1], 1)) ** 2
                        if c < best[k][e]: best[k][e] = c; prev[k][e] = a
        if best[L][n] >= INF: return None
        o, e = [], n
        for k in range(L, 0, -1): a = prev[k][e]; o.append(ws[a:e]); e = a
        return best[L][n] / L, o[::-1]

    def fit(self, m, target, cx, cy):
        h = target
        while h >= target * MIN:
            opt = None
            for n in range(1, min(len(self.words), 14) + 1):
                p = h * PITCH; top = cy - ((n - 1) * p + h) / 2
                wid = [spans(m, cx, top + k * p - h * .15, top + k * p + h + 2) for k in range(n)]
                if min(wid) <= 0: continue
                r = self.wrap(wid, h)
                if r and (opt is None or r[0] < opt[0]): opt = (r[0], r[1], top)
            if opt: return h, opt[1], opt[2]
            h -= .4
        return None

    def draw(self, d, lines, h, cx, top, col):
        for k, l in enumerate(lines):
            x, base = cx - self.width(l, h) / 2, top + k * h * PITCH + h
            for w, b in l:
                d.text((x, base), w, font=self.F(h, b), fill=col, anchor='ls'); x += self.F(h, b).getlength(w) + self.space(h)


def interior(im, b):
    """shape of the balloon or caption around a block (letters are holes in it), and its flat colour"""
    x0, y0, x1, y1 = b['xyxy']; h, w = im.shape[:2]; P = 70; X0, Y0, X1, Y1 = max(0, x0 - P), max(0, y0 - P), min(w, x1 + P), min(h, y1 + P)
    c = im[Y0:Y1, X0:X1].astype(int); q = im[y0:y1, x0:x1].reshape(-1, 3).astype(int); g = q.sum(1) // 24; bg = np.median(q[g == np.bincount(g).argmax()], 0)
    m = (np.abs(c - bg).max(2) <= (15 if bg.max() < 90 else 26)).astype(np.uint8); _, l = cv2.connectedComponents(m, connectivity=4)
    s = (slice(y0 - Y0, y1 - Y0), slice(x0 - X0, x1 - X0)); k = (l == np.bincount(l[s][m[s] > 0]).argmax()).astype(np.uint8)
    o = cv2.copyMakeBorder(1 - k, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0); n, l, st, _ = cv2.connectedComponentsWithStats(o, connectivity=8)
    for j in range(1, n):
        a, t, bw, bh = st[j][:4]; a -= 1; t -= 1
        if a >= x0 - X0 - 6 and t >= y0 - Y0 - 6 and a + bw <= x1 - X0 + 6 and t + bh <= y1 - Y0 + 6: k[l[1:-1, 1:-1] == j] = 1
    return k, bg, (X0, Y0)


def region(k, b, B, i, X0, Y0):
    """keep only the part of the shape nearest to this block (balloons can be joined), with a margin"""
    m = k.copy(); yy, xx = np.mgrid[Y0:Y0 + m.shape[0], X0:X0 + m.shape[1]]
    d = lambda q: np.maximum(np.maximum(q[0] - xx, xx - q[2]), 0) ** 2 + np.maximum(np.maximum(q[1] - yy, yy - q[3]), 0) ** 2.
    me = d(b['xyxy'])
    for j, o in enumerate(B):
        if j != i and o['cls'] == 'text_bubble': m[d(o['xyxy']) < me] = 0
    m = cv2.copyMakeBorder(m, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    return cv2.erode(m, np.ones((3, 3), np.uint8), iterations=5)[1:-1, 1:-1]


def spans(m, cx, ya, yb):
    """free width, centred on cx, between two heights"""
    ya, yb, cx = int(ya), int(np.ceil(yb)), int(cx)
    if ya < 0 or yb > m.shape[0]: return 0
    r = m[ya:yb].min(0) if yb > ya else m[ya]
    if not 0 <= cx < len(r) or not r[cx]: return 0
    z = np.flatnonzero(r == 0); L = z[z < cx].max() + 1 if (z < cx).any() else 0; Q = z[z > cx].min() if (z > cx).any() else len(r)
    return 2 * min(cx - L, Q - cx)


def ink_mask(im, b):
    x0, y0, x1, y1 = b['xyxy']; o = im[y0:y1, x0:x1].astype(int); q = o.reshape(-1, 3); g = q.sum(1) // 24
    bg = np.median(q[g == np.bincount(g).argmax()], 0); d = np.abs(o - bg).sum(2)
    return o, d, d >= max(np.quantile(d, .93), 60)


def ink(im, b):
    o, d, m = ink_mask(im, b)
    return tuple(int(v) for v in np.median(o[m], 0)) if m.any() else (20, 20, 20)


def letter_height(im, B):
    """height of the original capitals on this page, in pixels"""
    H = []
    for b in B:
        _, d, _ = ink_mask(im, b)
        if d.max() < 60: continue
        _, _, st, _ = cv2.connectedComponentsWithStats((d > .45 * np.percentile(d, 99)).astype(np.uint8), connectivity=8)
        h = [s[3] for s in st[1:] if 7 < s[3] < 90 and s[2] < 2 * s[3]]
        if len(h) > 5: H += h
    return float(np.median(H)) if H else 22.


# ------------------------------------------------------------------ boxes and signs: one block of text fitted into an area
def flat(e, text, size=110):
    """tight transparent image of one or more lines"""
    p, axes, xs = pick(e.get('font', 'title'), e.get('bold', False), typo(text)); f = font(p, axes, size); L = typo(text).split('\n')
    ow, sh = int(e.get('outline_width', 0)) if e.get('outline') else 0, int(e.get('shadow', 0)); left = e.get('align') == 'left'
    pitch = size * e.get('line_spacing', 1.45); w = max(f.getlength(x) for x in L); im = Image.new('RGBA', (int(w + 4 * size), int(pitch * len(L) + 3 * size)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    X = 2 * size if left else im.width / 2; fg = tuple(e['color']) + (255,)
    for k, x in enumerate(L):
        y = 2 * size + k * pitch
        for dx in range(sh, 0, -1): d.text((X + dx, y), x, font=f, fill=(125, 125, 125, 255), anchor='ls' if left else 'ms')
        d.text((X, y), x, font=f, fill=fg, anchor='ls' if left else 'ms', stroke_width=ow, stroke_fill=tuple(e['outline']) + (255,) if ow else None)
    im = im.crop(im.getbbox())
    return im if xs == 1 else im.resize((max(1, round(im.width * xs)), im.height), Image.LANCZOS)


def paste(im, pat, q):
    """draw the image into four corners: top left, top right, bottom right, bottom left"""
    tw = np.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1]); k = tw * 2 / pat.width
    if k < 1: pat = pat.resize((max(1, int(pat.width * k)), max(1, int(pat.height * k))), Image.LANCZOS)
    h, w = im.shape[:2]; a = np.array(pat).astype(np.float32); a[..., :3] *= a[..., 3:] / 255
    M = cv2.getPerspectiveTransform(np.float32([(0, 0), (a.shape[1], 0), (a.shape[1], a.shape[0]), (0, a.shape[0])]), np.float32(q))
    o = cv2.warpPerspective(a, M, (w, h), flags=cv2.INTER_AREA); al = o[..., 3:] / 255
    return im * (1 - al) + o[..., :3] * al


def fit_box(pat, box, left=False):
    x0, y0, x1, y1 = box; k = min((x1 - x0) / pat.width, (y1 - y0) / pat.height); w, h = pat.width * k, pat.height * k
    X, cy = x0 if left else (x0 + x1 - w) / 2, (y0 + y1) / 2
    return [(X, cy - h / 2), (X + w, cy - h / 2), (X + w, cy + h / 2), (X, cy + h / 2)]


def lettered(pid):
    T = text_of(pid); rd = lambda p: cv2.cvtColor(cv2.imdecode(np.fromfile(str(p), np.uint8), 1), cv2.COLOR_BGR2RGB)
    im = rd(need(SRC, pid, 'run extract.py first')); blocks = T.get('blocks', {})
    cl = rd(need(CLEAN, pid, 'run clean.py first')) if blocks or T.get('clean') else im
    B = json.loads((BLOCKS / f'{pid}.json').read_text(encoding='utf-8')) if blocks else []
    out, info, areas, late = cl.astype(np.float32), [], [], []
    target = T.get('letter_height') or (letter_height(im, [B[int(i)] for i in blocks if isinstance(blocks[i], str)]) if blocks else 0)
    for i, t in blocks.items():
        i = int(i); b = B[i]
        if isinstance(t, dict):      # title-like block: one fitted box instead of wrapped text
            areas.append(({'color': ink(im, b), **t}, b['xyxy'])); continue
        k, bg, (X0, Y0) = interior(im, b); m = region(k, b, B, i, X0, Y0); x0, y0, x1, y1 = b['xyxy']
        z = out[Y0:Y0 + k.shape[0], X0:X0 + k.shape[1]]; e = np.zeros_like(k); e[max(0, y0 - Y0 - 12):y1 - Y0 + 12, max(0, x0 - X0 - 12):x1 - X0 + 12] = 1
        z[(cv2.erode(k, np.ones((3, 3), np.uint8)) > 0) & (e > 0) & (np.abs(z - bg).max(2) > 6)] = bg      # leftovers of the cleaning
        L = Balloon(T.get('font', 'dialogue'), t); cx, cy = (x0 + x1) / 2 - X0, (y0 + y1) / 2 - Y0; C = [(cx, cy)]; ys, xs = np.nonzero(m); r = None
        if len(xs): C += [((xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2), (cx, (ys.min() + ys.max()) / 2), ((xs.min() + xs.max()) / 2, cy)]
        for c in C:
            q = L.fit(m, target, *c)
            if q and (r is None or q[0] > r[0][0] + .4): r = (q, c)
        if r is None:
            info.append(f'{i}:NOFIT'); continue
        (h, lines, top), c = r; info.append(f'{i}:{h / target:.0%}'); late.append((L, lines, h, c[0] + X0, top + Y0, ink(im, b)))
    for e in T.get('boxes', []):
        x0, y0, x1, y1 = e['box']; q = im[y0:y1, x0:x1].reshape(-1, 3).astype(int); e = dict(e)
        if 'erase' in e or 'color' not in e:      # flat background: measure its colour and the colour of the ink
            a = e.get('erase') or e['box']; a = e['box'] if a is True else a; q = im[a[1]:a[3], a[0]:a[2]].reshape(-1, 3).astype(int)
            bg = np.median(q, 0); d = np.abs(q - bg).max(1); e.setdefault('color', tuple(int(v) for v in np.median(q[d >= .85 * d.max()], 0)))
            if e.get('erase'): out[a[1]:a[3], a[0]:a[2]] = bg
        areas.append((e, e['box']))
    signs = []
    for S in T.get('signs', []):
        for q in S.get('fill', []): cv2.fillPoly(out, [np.int32(q)], tuple(S.get('fill_color', (0, 0, 0))), cv2.LINE_AA)
        for q in S.get('erase', []):      # bright letters on a flat dark background
            k = np.zeros(out.shape[:2], np.uint8); cv2.fillPoly(k, [np.int32(q)], 1); g = out.max(2); thr = S.get('threshold', 70)
            z = (k > 0) & (cv2.dilate((g > thr).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0); r = (k > 0) & (g <= thr)
            out[z] = np.median(out[r], 0) if r.any() else 0
        signs += [(flat({'color': (255, 255, 255), **S}, x['text']), x['corners']) for x in S['texts']]
    for e, box in areas: out = paste(out, p := flat(e, e['text']), fit_box(p, box, e.get('align') == 'left'))
    for p, q in signs: out = paste(out, p, q)
    img = Image.fromarray(np.clip(out + .5, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(img)
    for L, *a in late: L.draw(d, *a)
    OUT.mkdir(parents=True, exist_ok=True); img.save(OUT / f'{pid}.png')
    return target, info


if __name__ == '__main__':
    bad = 0
    for w in ids(sys.argv[1:]):
        h, info = lettered(w); small = [x for x in info if x.endswith('NOFIT') or int(x.split(':')[1][:-1]) < 75]; bad += len(small)
        print(w, f'letter height {h:.0f}px;' if h else 'no balloon;', ' '.join(info), ('  <-- SHORTEN: ' + ' '.join(small)) if small else '', flush=True)
    sys.exit(1 if bad else 0)
