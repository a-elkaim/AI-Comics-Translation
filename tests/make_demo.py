"""Create a small made-up comic in two languages, to try every tool without owning any book.
Usage, from an empty project folder: make_demo.py     (run get_fonts.py first)
English has 14 pages. French has 11 of them, in another size and with other margins; pages 5 and 9 and the title card are missing."""
import io, sys, zipfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
F = Path('Translation/fonts'); W, H = 1400, 2150
if not (F / 'ComicNeue-Bold.ttf').exists(): sys.exit('Run get_fonts.py first')
font = lambda n, s: ImageFont.truetype(str(F / n), s)
SAY = [("WHERE DID EVERYBODY GO?", "OÙ EST PASSÉ TOUT LE MONDE ?"), ("THE LIGHTHOUSE HAS BEEN DARK FOR THREE DAYS.", "LE PHARE EST ÉTEINT DEPUIS TROIS JOURS."), ("I HEARD SOMETHING DOWN BY THE WATER.", "J'AI ENTENDU QUELQUE CHOSE PRÈS DE L'EAU."),
       ("DON'T TOUCH THAT LAMP!", "NE TOUCHE PAS À CETTE LAMPE !"), ("THE KEEPER LEFT US A MAP.", "LE GARDIEN NOUS A LAISSÉ UNE CARTE."), ("THEN WE FOLLOW IT UNTIL SUNRISE.", "ALORS ON LA SUIT JUSQU'À L'AUBE.")]


def wrap(d, t, f, w):
    L = ['']
    for x in t.split():
        if d.textlength((L[-1] + ' ' + x).strip(), font=f) > w: L.append('')
        L[-1] = (L[-1] + ' ' + x).strip()
    return '\n'.join(L)


def art(n):
    r = np.random.default_rng(n); im = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(im)
    for y0, y1 in ((60, 1020), (1070, 2090)):
        p = Image.new('RGB', (W - 120, y1 - y0), tuple(int(v) for v in r.integers(90, 220, 3))); q = ImageDraw.Draw(p)
        for _ in range(70):
            x, y = r.integers(-80, W - 120), r.integers(-80, y1 - y0); a, b = r.integers(30, 330, 2); c = tuple(int(v) for v in r.integers(20, 235, 3))
            if r.random() < .5: q.ellipse((x, y, x + a, y + b), fill=c, outline='black', width=5)
            else: q.polygon([(x, y), (x + a, y + int(b * .3)), (x + int(a * .4), y + b)], fill=c, outline='black', width=5)
        im.paste(p.filter(ImageFilter.GaussianBlur(.8)), (60, y0)); d.rectangle((60, y0, W - 60, y1), outline='black', width=7)
    return im


def page(n, lang):
    im = art(n); d = ImageDraw.Draw(im); f = font('ComicNeue-Bold.ttf', 40)
    for k, (cx, cy) in enumerate(((430, 260), (960, 1290))):
        t = wrap(d, SAY[(n + k * 3) % 6][lang], f, 330); b = d.multiline_textbbox((cx, cy), t, font=f, anchor='mm', align='center')
        d.ellipse((b[0] - 75, b[1] - 60, b[2] + 75, b[3] + 60), fill='white', outline='black', width=5); d.multiline_text((cx, cy), t, font=f, fill='black', anchor='mm', align='center')
    return im


def card():
    im = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(im); f = font('LeagueGothic.ttf', 170)
    im.paste(art(99).crop((60, 60, W - 60, 800)).resize((W, 800)), (0, 0)); d.line((150, 1100, W - 150, 1100), fill=(190, 190, 190), width=4); d.line((150, 1500, W - 150, 1500), fill=(190, 190, 190), width=4)
    d.text((W / 2, 1360), 'THE LAST LIGHTHOUSE', font=f, fill=(36, 53, 120), anchor='ms'); return im


def book(path, pages):
    path.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(path, 'w') as z:
        for i, im in enumerate(pages, 1):
            o = io.BytesIO(); im.save(o, 'JPEG', quality=93); z.writestr(f'{i:03d}.jpg', o.getvalue())


en = [page(n, 0) for n in range(1, 15)]; en[2] = card(); book(Path('English/The Last Lighthouse.cbz'), en)
fr = []
for n in range(1, 15):
    if n in (3, 5, 9): continue
    im = page(n, 1).resize((1190, 1828)); c = Image.new('RGB', (1200, 1844), 'white'); c.paste(im, (5, 8)); fr.append(c)
book(Path('French/Le Dernier Phare.cbz'), fr); print('English/ and French/ created: 14 and 11 pages')
