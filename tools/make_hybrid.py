#!/usr/bin/env python
"""Build the hybrid books: the source edition with every available page of the target edition swapped in.

    python tools/make_hybrid.py [--dry-run]        (run compare_comics.py first)

Order of preference for each page: a page forced in config.json, a page of a supplement, the matching page of the
target edition, a page of Translation/pages/, and last the untouched source page.
Pages are copied byte for byte and the originals are never modified."""
import argparse, csv, hashlib, os, re, shutil, sys, tempfile, time, zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *


def within(rules, book, num, first=False):
    return next((r['reason'] for r in rules if r['book'] == book + 1 and r.get('from', 0) <= num <= r.get('to', 10 ** 9)), None)


def supplements(d):
    """page id -> (archive path, file name, page label). Stories found outside the main target books."""
    out, C = {}, config()
    for s in C.get('supplements', []):
        path = folder('target') / s['file']
        if not path.exists():
            print(f"Note: {s['file']} not found, its pages are not used"); continue
        by = {}
        for n in members(path):      # a double page may be called 012-013.jpg: it counts as page 12
            m = re.search(r'(\d+)(-\d+)?$', Path(n).stem)
            if m: by[int(m[1])] = (n, str(int(m[1])) + (f'-{int(m[2][1:])}' if m[2] else ''))
        nums = [n for a, z in s['pages'] for n in range(a, z + 1)]
        for k, n in enumerate(nums):
            out[page_id(s['book'], s['first'] + k)] = (path.stem, *by[n])
    return out


def plan(d):
    C = config(); lp, rp = d['left']['pages'], d['right']['pages']
    main = re.compile(C.get('main_target_books', '.'))
    links = defaultdict(list)
    for l, r, k, s in d['links']:
        if k != 'related' and main.search(d['right']['books'][rp[r][0]]):
            links[l].append((k, s, r))
    best = {(b, r): l for r, b, l in d['best']}
    idx = {(d['right']['books'][p[0]], p[1]): i for i, p in enumerate(rp)}
    force = {}
    for x in C.get('replace', []):
        key = (x['book'], str(x['page']))
        if key not in idx:
            sys.exit(f'config.json, "replace": page {key[1]} not found in {key[0]}')
        force[x['id']] = idx[key]
    extra, first = supplements(d), {}
    for i, p in enumerate(lp):
        first.setdefault(p[0], i)
    done = {p.stem: p for p in PAGES.glob('b*_*') if p.suffix.lower() in IMG} if PAGES.exists() else {}
    unknown = set(done) | set(force) | set(extra)
    unknown -= {page_id(p[0] + 1, p[1]) for p in lp}
    if unknown:
        sys.exit(f'These pages do not exist in the source edition: {sorted(unknown)}')
    out = []
    for l, (b, label, name, _, wide) in enumerate(lp):
        pid, num = page_id(b + 1, label), int(label) if label.isdigit() else 10 ** 6
        opts = sorted(links[l], key=lambda o: (o[0] != 'reframed', best.get((b, o[2])) == l, o[1]), reverse=True)
        pick, why, keep = None, '', within(C.get('keep_source', []), b, num)
        if l == first[b] and C.get('keep_covers', True):
            keep = keep or 'Cover: the clean source page is kept'
        if pid in force:
            pick = force[pid]
        elif keep:
            why = keep
        elif opts and rp[opts[0][2]][4] == wide:
            pick = opts[0][2]
        else:
            why = within(C.get('reasons', []), b, num) or 'No version found in the target language'
        sup = extra.get(pid)
        if sup:
            pick = None
        tr = done.get(pid) if pick is None and not sup else None
        out.append(dict(id=pid, book=b, label=label, name=name, l=l, r=pick, sup=sup, tr=tr, why=why, alt=[o[2] for o in opts] if pick is None and not sup else []))
    return out


def build(b, d, pl, src, target):
    """Write one hybrid book, then read it back and check every page."""
    C = config(); S, T = C['source']['tag'], C['target']['tag']
    title = d['left']['books'][b] + f' (Hybrid {T}-{S})'
    dst = ROOT / 'Hybrid' / f'{title}.cbz'; tmp = dst.with_suffix('.partial'); sums = {}
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_STORED) as o:
        for n, p in enumerate([p for p in pl if p['book'] == b], 1):
            if p['sup']:
                path, tag = target(p['sup'][0])[p['sup'][1]], f"{T}-{p['sup'][0]}-p{p['sup'][2]}"
            elif p['tr']:
                path, tag = p['tr'], f'{T}-translated'
            elif p['r'] is None:
                path, tag = src[p['name']], S
            else:
                q = d['right']['pages'][p['r']]
                path, tag = target(d['right']['books'][q[0]])[q[2]], f"{T}{q[0] + 1:02d}-p{q[1]}"
            body = path.read_bytes(); out = f"{n:04d}_p{p['label'].zfill(4)}_{tag}{path.suffix.lower()}"
            sums[out] = hashlib.sha256(body).digest(); o.writestr(out, body)
        if 'ComicInfo.xml' in src:
            x = src['ComicInfo.xml'].read_text(encoding='utf-8', errors='replace')
            x = re.sub(r'<LanguageISO>.*?</LanguageISO>', f"<LanguageISO>{C['target']['iso']}</LanguageISO>", x)
            x = re.sub(r'<PageCount>.*?</PageCount>', f'<PageCount>{len(sums)}</PageCount>', x)
            o.writestr('ComicInfo.xml', x)
    with zipfile.ZipFile(tmp) as o:
        got = [n for n in o.namelist() if n != 'ComicInfo.xml']
        if got != sorted(sums) or any(hashlib.sha256(o.read(n)).digest() != sums[n] for n in got):
            sys.exit(f'Verification failed: {dst.name}')
    os.replace(tmp, dst)
    return dst, len(got)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true', help='only write the lists'); a = ap.parse_args()
    t, d = time.time(), data(); L, R = d['left'], d['right']; pl = plan(d); H = ROOT / 'Hybrid'; H.mkdir(exist_ok=True)
    if not a.dry_run:
        need_ = 2.5 * sum(p.stat().st_size for s in ('source', 'target') for p in folder(s).iterdir())
        if shutil.disk_usage(H).free < need_:
            sys.exit(f'Not enough free disk space (about {need_ / 1e9:.0f} GB needed)')
        tmp = Path(tempfile.mkdtemp(prefix='hybrid_'))
        try:
            jobs = [('source', x) for x in L['books']] + [('target', x) for x in dict.fromkeys(R['books'] + [p['sup'][0] for p in pl if p['sup']])]
            with ThreadPoolExecutor(6) as ex:
                got = dict(zip(jobs, ex.map(lambda j: unpack(archive(*j[1]), tmp / str(j[0])), enumerate(jobs))))
            print(f'Books unpacked ({time.time() - t:.0f}s)', flush=True)
            with ThreadPoolExecutor(3) as ex:
                for dst, n in ex.map(lambda b: build(b, d, pl, got['source', L['books'][b]], lambda s: got['target', s]), range(len(L['books']))):
                    print(f'{dst.name}: {n} pages, verified ({time.time() - t:.0f}s)', flush=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    fn = lambda r: f"{R['books'][R['pages'][r][0]]} p.{R['pages'][r][1]}"

    def table(name, head, rows):
        with open(H / name, 'w', newline='', encoding='utf-8-sig') as f:
            csv.writer(f).writerows([head, *rows])
    bk = lambda p: [p['id'], L['books'][p['book']], p['label']]
    table('pages_replaced.csv', ['id', 'book', 'page', 'target page used'], [bk(p) + [f"{p['sup'][0]} p.{p['sup'][2]}" if p['sup'] else fn(p['r'])] for p in pl if p['sup'] or p['r'] is not None])
    table('pages_translated.csv', ['id', 'book', 'page', 'file'], [bk(p) + [f"Translation/pages/{p['tr'].name}"] for p in pl if p['tr']])
    table('pages_not_replaced.csv', ['id', 'book', 'page', 'reason', 'similar target pages'],
          [bk(p) + [p['why'], ' | '.join(map(fn, p['alt']))] for p in pl if p['r'] is None and not p['sup'] and not p['tr']])
    used = {p['r'] for p in pl} | {(p['sup'][0], p['sup'][1]) for p in pl if p['sup']}
    table('target_pages_not_used.csv', ['book', 'page', 'status in comparison'],
          [[R['books'][q[0]], q[1], q[3]] for i, q in enumerate(R['pages']) if i not in used and (R['books'][q[0]], q[2]) not in used])
    for b, name in enumerate(L['books']):
        q = [p for p in pl if p['book'] == b]
        print(name[:60], len(q), dict(Counter('TRANSLATED' if p['tr'] else 'REPLACED' if p['sup'] or p['r'] is not None else 'KEPT: ' + p['why'] for p in q)))
    return pl


if __name__ == '__main__':
    main()
