"""Find and read the text of source pages. Usage: read_text.py <page id> ...
Writes Translation/blocks/<id>.json: a list of blocks. A block's position in the list, from 0, is its number.
Runs with the Python of the comic-translate environment."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
want = sys.argv[1:] or sorted(p.stem for p in SRC.glob('b*_*'))
from ct import read, load, dump
BLOCKS.mkdir(parents=True, exist_ok=True)
for w in want:
    B = [dump(b) for b in read(load(need(SRC, w, 'run extract.py first')), config()['source']['language'])]
    (BLOCKS / f'{w}.json').write_text(json.dumps(B, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'--- {w}: {len(B)} blocks')
    for i, b in enumerate(B):
        print(f"  {i} [{b['cls']}] {b['xyxy']} {b['text']}", flush=True)
