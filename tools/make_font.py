"""Make a copy of a font with another width, weight or slant, to match the original lettering.
Usage: make_font.py <in.ttf> <out.ttf> [--width 1.1] [--weight 600] [--slant 12] [--lowercase-as-capitals]
--lowercase-as-capitals: many comic fonts keep a second set of capitals in the lowercase letters (a plain I without bars).
TrueType outlines only. Read the licence of the font before sharing the result."""
import argparse, math
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('src'); a.add_argument('dst')
a.add_argument('--width', type=float, default=1); a.add_argument('--weight', type=float); a.add_argument('--slant', type=float, default=0); a.add_argument('--lowercase-as-capitals', action='store_true'); a = a.parse_args()
f = TTFont(a.src)
if 'glyf' not in f: raise SystemExit('This font has no TrueType outlines (.otf): convert it first')
if 'fvar' in f:
    f = instancer.instantiateVariableFont(f, {x.axisTag: a.weight if x.axisTag == 'wght' and a.weight else x.defaultValue for x in f['fvar'].axes})
elif a.weight: raise SystemExit('--weight needs a variable font')
t = (a.width, 0, math.tan(math.radians(a.slant)), 1, 0, 0); gs = f.getGlyphSet(); new = {}; hm = f['hmtx']; cm = f.getBestCmap()
for n in f.getGlyphOrder():
    r = DecomposingRecordingPen(gs); gs[n].draw(r); p = TTGlyphPen(None); r.replay(TransformPen(p, t)); new[n] = p.glyph()
for n, g in new.items():
    f['glyf'][n] = g; g.recalcBounds(f['glyf']); hm[n] = (round(hm[n][0] * a.width), getattr(g, 'xMin', 0) or 0)
for k in f['kern'].kernTables if 'kern' in f else []:
    if hasattr(k, 'kernTable'): k.kernTable = {p: round(v * a.width) for p, v in k.kernTable.items()}
if a.lowercase_as_capitals:
    for s in f['cmap'].tables:
        if s.isUnicode():
            for c in list(s.cmap):
                l = chr(c).lower()
                if len(l) == 1 and l != chr(c) and ord(l) in cm: s.cmap[c] = cm[ord(l)]
for x in ('fpgm', 'prep', 'cvt ', 'gasp', 'hdmx', 'VDMX', 'LTSH', 'GPOS', 'GSUB', 'GDEF', 'DSIG', 'STAT', 'avar', 'HVAR', 'MVAR', 'gvar', 'fvar'):
    if x in f: del f[x]
f.save(a.dst); print('saved', a.dst)
