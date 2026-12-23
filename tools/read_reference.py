"""Read the text of every book of the TARGET edition, to have a searchable reference for names and wording.
Usage: read_reference.py [part number from 0] [number of parts]     (several parts can run at the same time)
Writes Translation/reference/<book>__<position>.json. Can be stopped and started again: finished pages are skipped.
Runs with the Python of the comic-translate environment. Takes a few seconds per page."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
k, n = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1)
os.environ.setdefault('CT_THREADS', '3')
D = data()['right']; REF.mkdir(parents=True, exist_ok=True); jobs, pos = [], {}
for b, label, name, *_ in D['pages']:
    pos[b] = pos.get(b, 0) + 1; jobs.append((b, label, name, REF / f"{b + 1:02d}__{pos[b]:04d}.json"))
jobs = [j for j in jobs[k::n] if not j[3].exists()]
print(len(jobs), 'pages to read', flush=True)
from ct import read, load, dump
t = time.time(); done = 0
for b in sorted({j[0] for j in jobs}):
    with tempfile.TemporaryDirectory() as tmp:
        files = unpack(archive('target', D['books'][b]), Path(tmp))
        for _, label, name, out in [j for j in jobs if j[0] == b]:
            try:
                r = dict(book=D['books'][b], page=label, blocks=[dump(x) for x in read(load(files[name]), config()['target']['language'])])
                out.write_text(json.dumps(r, ensure_ascii=False), encoding='utf-8')
            except Exception as e:
                print('ERROR', D['books'][b], label, repr(e)[:200], flush=True)
            done += 1
            if done % 20 == 0: print(f'{done} of {len(jobs)} ({time.time() - t:.0f}s)', flush=True)
print('done', flush=True)
