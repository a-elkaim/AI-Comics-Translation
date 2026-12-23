"""Put images side by side to look at them. Usage: sheet.py <out.jpg> <width of each> <columns> <image> ..."""
import sys
from PIL import Image, ImageDraw
if len(sys.argv) < 5: sys.exit(__doc__)
o, w, n, f = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]; T = []
for p in f:
    im = Image.open(p).convert('RGB'); T.append(im.resize((w, round(im.height * w / im.width)), Image.LANCZOS))
h = max(t.height for t in T) + 16; S = Image.new('RGB', (n * w, -(-len(T) // n) * h), (255, 0, 255)); D = ImageDraw.Draw(S)
for i, (t, p) in enumerate(zip(T, f)): S.paste(t, (i % n * w, i // n * h + 16)); D.text((i % n * w + 4, i // n * h + 2), p[-40:], fill='white')
S.save(o, quality=90)
