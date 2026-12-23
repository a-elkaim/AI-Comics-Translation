"""Add the missing French accented letters to a comic font without accents, using the shapes of the font itself.
Usage: add_accents.py <roman.ttf> <bold.ttf> <output folder>     writes whizbang-fr-roman.ttf, whizbang-fr-bold.ttf and sample.png
Made for WhizBang (roman and bold italic): with another font, look at sample.png and adjust the constants.
The result is still a copy of the original font: keep it for yourself unless its licence allows sharing."""
import os,sys,math
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.misc.transform import Transform
if len(sys.argv)<4: sys.exit(__doc__)
D=dict(roman=sys.argv[1],bold=sys.argv[2]); O=sys.argv[3]; RF=TTFont(D['roman']); RG=RF.getGlyphSet(); RH=RF.getBestCmap()[ord('-')]
for v in('roman','bold'):
    f=TTFont(D[v]); gs=f.getGlyphSet(); c=f.getBestCmap(); hm=f['hmtx']; new={}
    def bb(n):
        p=BoundsPen(gs); gs[n].draw(p); return p.bounds
    ch=lambda x:c[ord(x)]
    H=bb(ch('E'))[3]; slant=0.22 if v=='bold' else 0.0
    if v=='roman': print({x:(bb(ch(x)),hm[ch(x)]) for x in 'EeAiICO-.,ˆ'})
    _p=BoundsPen(RG); RG[RH].draw(_p); hy=_p.bounds; hw=hy[2]-hy[0]; hh=hy[3]-hy[1]; g_=lambda n:RG[RH] if n=='ACC' else gs[n]
    def bar(L,ang,T):   # hyphen stroke scaled to length L / thickness T, rotated
        cx,cy=(hy[0]+hy[2])/2,(hy[1]+hy[3])/2
        return Transform().rotate(math.radians(ang)).scale(L/hw,T/hh).translate(-cx,-cy)
    T=hh*(0.95 if v=='roman' else 0.95)
    def acc(kind,cx,y0):   # list of (glyph,transform); y0 = bottom of accent
        L=H*(0.30 if v=='roman' else 0.48); r=[]
        if kind=='acute': r=[('ACC',bar(L,42 if v=='roman' else 24,T))]
        if kind=='grave': r=[('ACC',bar(L,-42 if v=='roman' else -34,T))]
        if kind=='circ': d=H*0.085; r=[('ACC',Transform().translate(-d,0).transform(bar(L*.86,42,T*.92))),('ACC',Transform().translate(d,0).transform(bar(L*.86,-42,T*.92)))]
        if kind=='diaer':
            b=bb(ch('.')); mx,my=(b[0]+b[2])/2,(b[1]+b[3])/2; g=H*0.15; s=.92
            r=[(ch('.'),Transform(s,0,0,s,x-mx*s,-my*s)) for x in(-g,g)]
        lo=1e9
        for n,t in r:
            p=BoundsPen(gs); g_(n).draw(TransformPen(p,t)); lo=min(lo,p.bounds[1])
        dy=y0-lo; return [(n,Transform(1,0,0,1,cx+slant*y0*.0,dy).transform(t)) for n,t in r]
    def make(name,uni,parts,adv):
        pen=TTGlyphPen(None)
        for n,t in parts: g_(n).draw(TransformPen(pen,t))
        g=pen.glyph(); f['glyf'][name]=g; g.recalcBounds(f['glyf']); hm[name]=(adv,g.xMin); new[uni]=name
        if name not in f.getGlyphOrder(): f.setGlyphOrder(f.getGlyphOrder()+[name])
    I=Transform()
    def topx(n):
        b=bb(n); return (b[0]+b[2])/2+slant*H*.45
    for base,ks in {'A':('grave','circ'),'E':('acute','grave','circ','diaer'),'I':('circ','diaer'),'O':('circ',),'U':('grave','circ','diaer'),'Y':('diaer',)}.items():
        for k in ks:
            U={'grave':'\u0300','acute':'\u0301','circ':'\u0302','diaer':'\u0308'}[k]
            import unicodedata as ud
            up=ud.normalize('NFC',base+U); b=bb(ch(base)); parts=[(ch(base),I)]+acc(k,topx(ch(base)),b[3]+H*.07)
            for u in(up,up.lower()): make('wb%04X'%ord(u),ord(u),parts,hm[ch(base)][0])
    cb,cm=bb(ch('C')),bb(ch(',')); s=.8
    ced=[(ch('C'),I),(ch(','),Transform(s,0,0,s,(cb[0]+cb[2])/2-(cm[0]+cm[2])/2*s,cb[1]-cm[3]*s+H*.10))]
    for u in 'Çç': make('wb%04X'%ord(u),ord(u),ced,hm[ch('C')][0])
    for u,a,k in(('Œœ','O',.16 if v=='roman' else .36),('Ææ','A',.22 if v=='roman' else .36)):
        ab,eb=bb(ch(a)),bb(ch('E')); dx=ab[2]-eb[0]-H*k
        for x in u: make('wb%04X'%ord(x),ord(x),[(ch(a),I),(ch('E'),Transform(1,0,0,1,dx,0))],int(hm[ch('E')][0]+dx))
    pw=bb(ch('.')); st=(pw[2]-pw[0])*1.75
    make('wb2026',0x2026,[(ch('.'),Transform(1,0,0,1,i*st,0)) for i in range(3)],int(hm[ch('.')][0]+2*st))
    make('wb2013',0x2013,[(ch('-'),Transform(1.5,0,0,1,0,0))],int(hm[ch('-')][0]+hw*.5))
    make('wb2014',0x2014,[(ch('-'),Transform(2,0,0,1,0,0))],int(hm[ch('-')][0]+hw))
    make('wb00A0',0xA0,[],hm['space'][0] if 'space' in hm.metrics else hm[ch(' ')][0])
    for t in f['cmap'].tables:
        if t.isUnicode(): t.cmap.update(new)
        else:
            pass
    f['maxp'].numGlyphs=len(f.getGlyphOrder())
    os2=f['OS/2']; top=max(f['glyf'][n].yMax for n in new.values() if hasattr(f['glyf'][n],'yMax'))
    f['hhea'].ascent=max(f['hhea'].ascent,int(top)); os2.usWinAscent=max(os2.usWinAscent,int(top))
    fam='WhizBang FR '+v.capitalize()
    for r in list(f['name'].names):
        if r.nameID in(1,4,6,16): f['name'].setName(fam if r.nameID!=6 else fam.replace(' ',''),r.nameID,r.platformID,r.platEncID,r.langID)
        if r.nameID==2: f['name'].setName('Regular',2,r.platformID,r.platEncID,r.langID)
    if 'post' in f: f['post'].formatType=3.0
    f.save(f'{O}/whizbang-fr-{v}.ttf'); print(v,'added',len(new),'letters')
from PIL import Image,ImageDraw,ImageFont
im=Image.new('RGB',(1700,760),'white'); d=ImageDraw.Draw(im)
for i,v in enumerate(('roman','bold')):
    F=ImageFont.truetype(f'{O}/whizbang-fr-{v}.ttf',58)
    for j,t in enumerate(('À Â Ç É È Ê Ë Î Ï Ô Ù Û Ü Œ Æ Ÿ …  – —','ÇA, C’ÉTAIT LE MAÎTRE DU KUNG-FU ! OÙ ÇA ?','“MÊME À NOËL, UN HÉROS A BON CŒUR…”','L’ÂGE, LA FORÊT, LE GOÛT, DÉJÀ, NAÏF')): d.text((14,10+i*375+j*88),t,font=F,fill='black')
im.save(f'{O}/sample.png')
