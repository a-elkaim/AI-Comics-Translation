"""Search the text of the target edition.
  search_reference.py [-n 5] "lighthouse" "gardiens? du phare"   regular expressions; case and accents are ignored
  search_reference.py --page 01:20                                 print one page: book number, page number"""
import json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
plain = lambda s: ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if not unicodedata.combining(c))
D = [(p.stem.split('__')[0], json.loads(p.read_text(encoding='utf-8'))) for p in sorted(REF.glob('*.json'))]
if not D:
    sys.exit('Translation/reference/ is empty: run read_reference.py first')
a = sys.argv[1:] or sys.exit(__doc__)
if a[0] == '--page':
    b, p = a[1].split(':')
    for k, d in D:
        if int(k) == int(b) and d['page'].split('-')[0] == str(int(p)):
            print(d['book'], 'p.' + d['page']); [print('  ', x['text']) for x in d['blocks']]
else:
    n = 5
    if a[0] == '-n': n = int(a[1]); a = a[2:]
    for q in a:
        hits = [(d['book'], d['page'], x['text']) for _, d in D for x in d['blocks'] if re.search(plain(q), plain(x['text']))]
        print(f'===== {q}: {len(hits)} found')
        for b, p, t in hits[:n]: print(f'[{b} p.{p}] {t[:300]}')
