"""Download the free fonts named in config.example.json into Translation/fonts/ (SIL Open Font License, from github.com/google/fonts)."""
import os, sys, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
F = ['comicneue/ComicNeue-Bold.ttf', 'comicneue/ComicNeue-BoldItalic.ttf', 'leaguegothic/LeagueGothic[wdth].ttf', 'cormorantsc/CormorantSC-Medium.ttf', 'firasanscondensed/FiraSansCondensed-Bold.ttf',
     'opensans/OpenSans[wdth,wght].ttf', 'playpensans/PlaypenSans[wght].ttf', 'anton/Anton-Regular.ttf', 'shojumaru/Shojumaru-Regular.ttf', 'creepster/Creepster-Regular.ttf']
d = TR / 'fonts'; d.mkdir(parents=True, exist_ok=True)
for f in F:
    n = re.sub(r'\[.*\]', '', f.split('/')[1])
    if (d / n).exists(): continue
    b = urllib.request.urlopen('https://raw.githubusercontent.com/google/fonts/main/ofl/' + urllib.parse.quote(f), timeout=60).read()
    if b[:4] not in (b'\x00\x01\x00\x00', b'true', b'OTTO'): sys.exit(f'{f}: not a font')
    (d / n).write_bytes(b); print(n)
print('fonts are in', d.relative_to(ROOT))
