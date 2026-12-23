"""Erase the original lettering of the blocks that have a translation. Usage: clean.py [page id ...]
Runs with the Python of the comic-translate environment."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
want = ids(sys.argv[1:])
import types
from ct import read, load, clean, cv2, np
CLEAN.mkdir(parents=True, exist_ok=True)
for w in want:
    t = text_of(w); im = load(need(SRC, w, 'run extract.py first'))
    nums = {int(k) for k in t.get('blocks', {})} | set(t.get('clean', []))
    if nums:
        saved = json.loads((BLOCKS / f'{w}.json').read_text(encoding='utf-8')); B = read(im, config()['source']['language'])
        if [[int(v) for v in b.xyxy] for b in B] != [b['xyxy'] for b in saved]:
            sys.exit(f'{w}: the text blocks are not the same as in Translation/blocks/{w}.json. Run read_text.py again and check the block numbers in Translation/text/{w}.json')
        im = clean(im, [b for i, b in enumerate(B) if i in nums])
    cv2.imencode('.png', cv2.cvtColor(im, cv2.COLOR_RGB2BGR))[1].tofile(str(CLEAN / f'{w}.png'))
    print(w, len(nums), 'blocks erased', flush=True)
