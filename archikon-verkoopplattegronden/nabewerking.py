"""Lokale nabewerking: alles wat het script exact afdwingt, zonder nieuwe AI-aanroep.
Gebruik los:  python nabewerking.py UITVOERMAP   (past de bewaarde instellingen opnieuw toe)."""
import math, sys
from pathlib import Path
import yaml
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat
from instellingen import catalogus, haal

STERKTE={'uit':0,'zeer_subtiel':.10,'subtiel':.18,'gemiddeld':.28,'sterk':.40,'dramatisch':.55}

def font(grootte,vet=False):
    from matplotlib import font_manager
    pad=font_manager.findfont(font_manager.FontProperties(family='DejaVu Sans',weight='bold' if vet else 'normal'))
    return ImageFont.truetype(pad,max(8,int(grootte)))

def kleur(waarde,standaard='#ffffff'):
    from PIL import ImageColor
    opties=catalogus()['index']['grafisch.achtergrond']['opties']
    waarde=opties.get(waarde,{}).get('kleur',waarde) if isinstance(waarde,str) else waarde
    try:
        return ImageColor.getrgb(str(waarde))[:3]
    except (ValueError,TypeError):
        return ImageColor.getrgb(standaard)

def papiermasker(im,tolerantie=14):
    """Wit papier rond het gebouw: bijna-witte pixels die vanaf de beeldrand bereikbaar zijn (255 = papier)."""
    grijs=ImageOps.grayscale(im).point(lambda v:255 if v>=255-tolerantie else 0)
    # sluit dunne openingen zodat lichte balkons met een randlijn niet leeglopen
    dicht=grijs.filter(ImageFilter.MinFilter(5))
    werk=Image.new('L',(im.width+2,im.height+2),255)
    werk.paste(dicht,(1,1))
    ImageDraw.floodfill(werk,(0,0),128,thresh=0)
    masker=werk.crop((1,1,im.width+1,im.height+1)).point(lambda v:255 if v==128 else 0)
    return masker.filter(ImageFilter.MaxFilter(5))

def buitenschaduw(im,papier,hoek,zonhoogte,niveau,px_per_m):
    """Slagschaduw van het gebouw op het papier, exact tegenover de zonrichting."""
    sterkte=STERKTE.get(niveau,0)
    if not sterkte:
        return im
    hoogte_m=0.35     # grafische schaduwhoogte: houdt de schaduw rustig, ook bij lage zon
    lengte=hoogte_m/math.tan(math.radians(max(8,min(80,zonhoogte))))*(px_per_m or im.width/14)
    lengte=max(im.width*0.004,min(im.width*0.03,lengte))
    rad=math.radians(hoek if hoek is not None else 315)
    dx,dy=-math.sin(rad)*lengte,math.cos(rad)*lengte        # weg van de zon
    gebouw=ImageChops.invert(papier)
    verschoven=Image.new('L',im.size,0)
    verschoven.paste(gebouw,(round(dx),round(dy)))
    schaduw=verschoven.filter(ImageFilter.GaussianBlur(max(2,lengte*0.45)))
    schaduw=ImageChops.multiply(schaduw,papier).point(lambda v:int(v*sterkte))
    donker=Image.new('RGB',im.size,(60,55,50))
    return Image.composite(donker,im,schaduw)

def achtergrond(im,papier,waarde):
    if waarde in (None,'wit'):
        return im
    zacht=papier.filter(ImageFilter.GaussianBlur(1))
    if waarde=='transparant':
        uit=im.convert('RGBA')
        uit.putalpha(ImageChops.invert(zacht))
        return uit
    # vermenigvuldigen behoudt een eventuele schaduw op het papier
    getint=ImageChops.multiply(im,Image.new('RGB',im.size,kleur(waarde)))
    return Image.composite(getint,im,zacht)

def lijnwerk(im,bron,procent):
    """Legt het donkere lijnwerk van de brontekening over het beeld (alleen zinvol bij een lijntekening als bron)."""
    if not procent or bron is None:
        return im
    lijnen=ImageOps.grayscale(bron.resize(im.size,Image.LANCZOS)).point(lambda v:255 if v<110 else 0)
    lijnen=lijnen.point(lambda v:int(v*procent/100))
    basis=im.convert('RGB')
    uit=Image.composite(Image.new('RGB',im.size,(25,25,25)),basis,lijnen)
    if im.mode=='RGBA':
        uit.putalpha(im.getchannel('A'))
    return uit

def teksten(im,inst,vloer,px_per_m):
    d=ImageDraw.Draw(im)
    w,h=im.size
    inkt=kleur(haal(inst,'grafisch.tekstkleur'),'#2b2b2b')
    namen,opp=haal(inst,'grafisch.ruimtenamen'),haal(inst,'grafisch.oppervlaktes')
    f1,f2=font(w*0.0125,True),font(w*0.0105)
    for r in (vloer.get('ruimtes') or {}).values():
        if not r.get('label') or not (namen or opp):
            continue
        regels=[(str(r.get('naam','')).upper(),f1)] if namen else []
        if opp and r.get('oppervlakte'):
            regels.append((str(r['oppervlakte']),f2))
        x,y=r['label'][0]*w,r['label'][1]*h
        hoogte=sum(f.size*1.25 for _,f in regels)
        y-=hoogte/2
        for tekst,f in regels:
            breedte=d.textlength(tekst,font=f)
            d.text((x-breedte/2,y),tekst,font=f,fill=inkt,stroke_width=max(2,w//700),stroke_fill=(255,255,255))
            y+=f.size*1.25
    marge=w*0.035
    onder=h-marge
    if haal(inst,'grafisch.kader'):
        d.rectangle([marge/2,marge/2,w-marge/2,h-marge/2],outline=inkt,width=max(1,w//900))
    if haal(inst,'grafisch.schaalbalk') and px_per_m:
        meters=next((m for m in (10,5,2,1) if m*px_per_m<w*0.28),1)
        lang,dik=meters*px_per_m,max(3,w//350)
        x0,y0=marge,onder-dik
        for n in range(meters):
            vak=[x0+n*px_per_m,y0,x0+(n+1)*px_per_m,y0+dik]
            d.rectangle(vak,fill=inkt if n%2==0 else (255,255,255),outline=inkt)
        f=font(w*0.010)
        d.text((x0,y0-f.size*1.5),'0',font=f,fill=inkt)
        d.text((x0+lang-d.textlength(f'{meters} m',font=f),y0-f.size*1.5),f'{meters} m',font=f,fill=inkt)
    if haal(inst,'grafisch.noordpijl') and haal(inst,'licht.noord_hoek') is not None:
        r=w*0.022
        cx,cy=w-marge-r,onder-r
        a=math.radians(haal(inst,'licht.noord_hoek'))
        punt=lambda hoek,straal:(cx+math.sin(a+hoek)*straal,cy-math.cos(a+hoek)*straal)
        d.ellipse([cx-r,cy-r,cx+r,cy+r],outline=inkt,width=max(1,w//900))
        d.polygon([punt(0,r*0.85),punt(math.radians(150),r*0.6),punt(math.pi,r*0.2),punt(math.radians(210),r*0.6)],fill=inkt)
        f=font(w*0.011,True)
        nx,ny=punt(0,r*1.45)
        d.text((nx-d.textlength('N',font=f)/2,ny-f.size/2),'N',font=f,fill=inkt)
    kop=' · '.join(str(t) for t in (haal(inst,'grafisch.projectnaam'),haal(inst,'grafisch.bouwnummer') and f'bouwnummer {haal(inst,"grafisch.bouwnummer")}') if t)
    if kop:
        d.text((marge,marge),kop,font=font(w*0.016,True),fill=inkt)
    logo=haal(inst,'grafisch.logo')
    if logo and Path(logo).is_file():
        beeld=Image.open(logo).convert('RGBA')
        beeld.thumbnail((int(w*0.14),int(h*0.07)))
        im.paste(beeld,(int(w-marge-beeld.width),int(marge)),beeld)
    return im

def verwerk(ruw,inst,vloer=None,bron=None,px_per_m=None,hoek=None,zonhoogte=35):
    """ruw = AI-beeld. Geeft het afgewerkte beeld en een lijst meldingen."""
    vloer=vloer or {}
    meldingen=[]
    im=ruw.convert('RGB')
    schaal=im.width/bron.width if bron is not None else 1
    ppm=px_per_m*schaal if px_per_m else None
    script_schaduw=haal(inst,'schaduw.buiten_contour_methode')=='programmatisch' and haal(inst,'schaduw.buiten_contour','uit')!='uit'
    achter=haal(inst,'grafisch.achtergrond','wit')
    if script_schaduw or achter!='wit':
        papier=papiermasker(im)
        aandeel=ImageStat.Stat(papier).mean[0]/255
        if aandeel<0.03:
            meldingen.append('Geen witte marge rond het gebouw gevonden: buitenschaduw en achtergrondkleur zijn overgeslagen.')
        else:
            if script_schaduw:
                im=buitenschaduw(im,papier,hoek,zonhoogte,haal(inst,'schaduw.buiten_contour'),ppm)
            im=achtergrond(im,papier,achter)
    im=lijnwerk(im,bron,haal(inst,'grafisch.lijnwerk_overlay',0))
    if (haal(inst,'grafisch.schaalbalk')) and not ppm:
        meldingen.append('Schaalbalk overgeslagen: de schaal van de bron is niet bekend (stel die in bij de bron).')
    if haal(inst,'grafisch.noordpijl') and haal(inst,'licht.noord_hoek') is None:
        meldingen.append('Noordpijl overgeslagen: de noordrichting op het beeld is niet ingesteld.')
    if (haal(inst,'grafisch.ruimtenamen') or haal(inst,'grafisch.oppervlaktes')) and not any(r.get('label') for r in (vloer.get('ruimtes') or {}).values()):
        meldingen.append('Ruimtenamen of oppervlaktes overgeslagen: er zijn nog geen ruimtes met een labelpositie vastgelegd.')
    if haal(inst,'grafisch.maatvoering'):
        meldingen.append('Maatvoering wordt niet nagetekend: lever de originele technische tekening apart of gebruik een export met maatvoering als bron.')
    im=teksten(im,inst,vloer,ppm)
    return im,meldingen

def vergelijking(bron,resultaat,pad):
    paar=Image.new('RGB',(2400,1500),'white')
    for i,beeld in enumerate((bron,resultaat)):
        beeld=beeld.convert('RGBA')
        vlak=Image.new('RGBA',beeld.size,'white')
        vlak.alpha_composite(beeld)
        paar.paste(ImageOps.pad(vlak.convert('RGB'),(1190,1500),color='white'),(1200*i,0))
    paar.save(pad,quality=94)

def opnieuw(map_,inst_nieuw=None):
    """Past de nabewerking opnieuw toe op een bestaande uitvoermap. Kost niets."""
    map_=Path(map_)
    gegevens=yaml.safe_load((map_/'instellingen.yaml').read_text(encoding='utf8'))
    inst=inst_nieuw or gegevens['instellingen']
    bron=Image.open(map_/'bron.png').convert('RGB')
    klaar=[]
    for ruw in sorted(map_.glob('*-ruw.png')):
        im,meldingen=verwerk(Image.open(ruw),inst,gegevens.get('verdieping'),bron,gegevens.get('px_per_m'),
                             gegevens.get('lichthoek'),gegevens.get('zonhoogte',35))
        doel=ruw.with_name(ruw.name.replace('-ruw',''))
        im.save(doel)
        if haal(inst,'uitvoer.vergelijkingsblad',True):
            vergelijking(bron,im,doel.with_name(doel.stem.replace('impressie','vergelijking')+'.jpg'))
        klaar.append(doel)
        for m in meldingen:
            print('Let op:',m)
    return klaar

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    if len(sys.argv)!=2:
        raise SystemExit(__doc__)
    for pad in opnieuw(sys.argv[1]):
        print(pad)
