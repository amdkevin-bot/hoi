#!/usr/bin/env python3
"""Bouwt de drie quizpagina's uit één sjabloon.

  python3 quiz-src/make.py            # alle quizzen
  python3 quiz-src/make.py visquiz    # één quiz

Per quiz staan de teksten en kleuren in quiz-src/<quiz>.json en de soorten,
foto's en geluiden in <quiz>/data.js. Dit script schrijft <quiz>/index.html
en zet alle albumplaatjes samen in <quiz>/th.jpg, gemaakt van de foto's in <quiz>/img/.
"""
import json,os,re,sys,html
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__));ROOT=os.path.dirname(HERE)
ALBUM=(' Elke soort die je goed raadt, komt in je album; daar kun je de foto en de aanwijzingen nog eens rustig bekijken.'
       ' Soorten die je de laatste keer fout had, komen sneller terug. Je album wordt bij je Claude-account bewaard als dat lukt, en anders alleen op dit apparaat.'
       ' Tik in het spel op de foto om hem groot te zien. Het korte geluidje bij goed of fout luistert ook naar de schakelaar Natuurgeluid.')
COLS=16
def thumbs(q):
    """Eén afbeelding met alle albumplaatjes (200x150), in de volgorde van B in data.js."""
    d=open(os.path.join(ROOT,q,'data.js')).read()
    names=re.findall(r'^\{n:"([^"]+)"',d,flags=re.M);ph=dict(re.findall(r'"([^"]+)":\["(img/[^"]+)"',d))
    out=os.path.join(ROOT,q,'th.jpg');W,H=200,150
    sheet=Image.new('RGB',(COLS*W,-(-len(names)//COLS)*H),(40,44,48))
    for i,n in enumerate(names):
        im=Image.open(os.path.join(ROOT,q,ph[n])).convert('RGB');w,h=im.size;r=W/H
        if w/h>r: x=(w-h*r)/2;im=im.crop((int(x),0,int(x+h*r),h))
        else: y=(h-w/r)/2;im=im.crop((0,int(y),w,int(y+w/r)))
        sheet.paste(im.resize((W,H),Image.LANCZOS),(i%COLS*W,i//COLS*H))
    sheet.save(out,'JPEG',quality=72,optimize=True,progressive=True)
    return f'{len(names)} albumplaatjes, {os.path.getsize(out)//1024} kB, {sheet.size[0]}x{sheet.size[1]}'
def build(q):
    c=json.load(open(os.path.join(HERE,q+'.json')));t=open(os.path.join(HERE,'template.html')).read()
    conf={k:c[k] for k in ('k','noun','nlDef','poolOn','poolOff','catOn','catOff','ranks','noSnd')};conf['thCols']=COLS
    rep={'TITLE':html.escape(c['title']),'SEARCH':html.escape(c['search'],quote=True),'H1':c['h1'],'INTRO':c['intro'],
         'PALETTE':f"{c['palette']};--deep:{c['deep']};--cap:{c['cap']};--sono:{c['sono']}",
         'NLLABEL':c['nlLabel'],'COLLAGE':c['collage'].replace('\n  ','\n   '),'RULES':c['rules']+ALBUM,
         'CONFIG':json.dumps(conf,ensure_ascii=False).replace('<','\\u003c')}
    for k,v in rep.items():
        assert t.count(f'%%{k}%%')==1,k;t=t.replace(f'%%{k}%%',v)
    assert '%%' not in t
    open(os.path.join(ROOT,q,'index.html'),'w').write(t)
    print(q,len(t),'bytes;',thumbs(q))
for q in sys.argv[1:] or ['vogelquiz','herpquiz','visquiz']: build(q)
