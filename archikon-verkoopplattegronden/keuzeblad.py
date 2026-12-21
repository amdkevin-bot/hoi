"""Maakt lokaal een genummerd visueel keuzeblad. Kost niets: er gaat niets naar een beeldmodel.

  python keuzeblad.py vloer --out MAP
  python keuzeblad.py vloer --optie "vloer.houtkleur=honing_eiken,vloer.patroon=visgraat" --optie "..." --out MAP
Thema's: vloer, keuken, wand, licht, interieur. Kies daarna met: instellingen.py kies MAP/keuzeblad-vloer.yaml 3
"""
import argparse, math, random, sys
from pathlib import Path
from PIL import Image, ImageColor, ImageDraw, ImageFilter
from instellingen import Project, catalogus, haal, meng, normaliseer, plaats, schrijf, toon_waarde, fout
from nabewerking import font
from prompt import lichtrichting

T=520
PALET={
 'scandinavisch_japandi':['#e9e2d5','#cdb892','#b9a98f','#7d8466','#3b3835'],
 'scandinavisch':['#f3f0ea','#dcc9a8','#c9ced1','#9aa5a8','#44474a'],
 'japandi':['#e6dfd2','#b89a72','#8d8476','#55503f','#23211f'],
 'modern':['#efefec','#bdbab4','#8c8a86','#3c3d40','#b4623c'],
 'minimalistisch':['#f7f6f3','#e3e1dc','#c6c3bd','#8f8c86','#2e2e2e'],
 'hotel_chic':['#e7ded0','#b9975b','#6f5a48','#2f3a44','#1d1c1b'],
 'warm_modern':['#e8dccb','#c79a6b','#a4583a','#6b4a33','#3a332e'],
 'industrieel':['#cfccc6','#8f8f8c','#6b4a33','#3a3a3a','#141414'],
 'landelijk':['#f0e9dc','#d6c3a1','#a8a48a','#8b6f52','#5d5547'],
 'klassiek':['#efe8da','#c9b48e','#8a6f52','#39475a','#2a2623'],
 'mid_century':['#ece2cf','#c58f3d','#8a8a4a','#7a4e2c','#2f4a4a'],
 'luxe_appartement':['#ebe6de','#cdbfa8','#9b8f80','#4c4640','#b08d57'],
 'starterswoning':['#f4f2ee','#dfd5c3','#b9c2c4','#8d9aa0','#55595c'],
 'gezinswoning':['#f1ece2','#d9bf93','#a9b18f','#c98f6b','#4a4d52'],
 'seniorenwoning':['#f2ede4','#d8c6a6','#b7b9a4','#8e7a66','#5a5550'],
 'zorgwoning':['#f4f1ea','#dccfb6','#b9c7bd','#9aa9b0','#6a6660'],
}
STANDAARD={
 'vloer':[{'vloer.materiaal':'eiken','vloer.houtkleur':k} for k in
          ('zeer_licht_eiken','licht_naturel_eiken','naturel_eiken','honing_eiken','warm_eiken','gerookt_eiken')],
 'keuken':[{'keuken.fronten_kleur':a,'keuken.werkblad':b} for a,b in
           (('zandkleur','licht_natuursteen'),('gebroken_wit','marmer'),('naturel_eiken','donker_natuursteen'),('donkergroen','travertin'))],
 'wand':[{'grafisch.wandkleur':k} for k in ('wit','antraciet','zwart','warm_donkergrijs','middengrijs','lichtgrijs')],
 'licht':[{'licht.richting':'linksonder','licht.zonhoogte':'laag','licht.intensiteit':'sterk'},
          {'licht.richting':'linksboven','licht.zonhoogte':'middel','licht.intensiteit':'gemiddeld'},
          {'licht.intensiteit':'geen','schaduw.alleen_contact':True}],
 'interieur':[{'interieur.stijl':k} for k in ('scandinavisch_japandi','japandi','warm_modern','hotel_chic','industrieel','mid_century')],
}

def rgb(waarde,standaard='#c9a97c'):
    try:
        return ImageColor.getrgb(str(waarde))[:3]
    except ValueError:
        return ImageColor.getrgb(standaard)

def tint(kleur,factor):
    return tuple(max(0,min(255,int(c*factor))) for c in kleur)

def optiekleur(sleutel,waarde,standaard='#c9a97c'):
    optie=(catalogus()['index'][sleutel].get('opties') or {}).get(waarde,{})
    return rgb(optie.get('kleur',waarde),standaard)

def hout(kleur,patroon,rng,maat=T):
    groot=maat*2
    im=Image.new('RGB',(groot,groot),kleur)
    d=ImageDraw.Draw(im)
    voeg=tint(kleur,0.72)
    def plank(vak):
        d.rectangle(vak,fill=tint(kleur,rng.uniform(0.91,1.08)),outline=voeg)
    def planken(breedte):
        y=0
        while y<groot:
            x=-rng.randint(0,300)
            while x<groot:
                lengte=rng.randint(380,760)
                plank([x,y,x+lengte,y+breedte])
                x+=lengte
            y+=breedte
    if patroon in ('visgraat','versailles'):
        w,l=34,136
        n=groot//w+4
        for i in range(-n,n):
            for j in range(-n,n):
                x,y=i*w+j*l+groot//2,i*w-j*l+groot//2
                if -l<x<groot+l and -l<y<groot+l:
                    plank([x,y,x+l,y+w])
                    plank([x,y+w,x+w,y+w+l])
        im=im.rotate(45,resample=Image.BICUBIC).crop((maat//2,maat//2,maat//2+maat,maat//2+maat))
        if patroon=='versailles':
            d=ImageDraw.Draw(im)
            for k in range(0,maat+1,maat//2):
                d.rectangle([k-13,0,k+13,maat],fill=tint(kleur,0.95),outline=voeg)
                d.rectangle([0,k-13,maat,k+13],fill=tint(kleur,1.03),outline=voeg)
        return im
    if patroon=='hongaarse_punt':
        kolom,dik=150,40
        for c in range(groot//kolom+1):
            richting=1 if c%2==0 else -1
            for k in range(-6,groot//dik+6):
                y=k*dik
                d.polygon([(c*kolom,y),(c*kolom+kolom,y+richting*kolom),(c*kolom+kolom,y+richting*kolom+dik),(c*kolom,y+dik)],
                          fill=tint(kleur,rng.uniform(0.91,1.08)),outline=voeg)
        return im.crop((0,maat//2,maat,maat//2+maat))
    if patroon=='halfsteens':
        w,h=220,60
        for r in range(groot//h+1):
            for c in range(-1,groot//w+1):
                plank([c*w+(w//2 if r%2 else 0),r*h,c*w+(w//2 if r%2 else 0)+w,r*h+h])
    elif patroon=='tegelpatroon':
        return tegel(kleur,rng,maat=maat)
    else:
        planken({'brede_planken':74,'smalle_planken':26}.get(patroon,50))
    return im.crop((0,0,maat,maat))

def tegel(kleur,rng,stap=130,maat=T):
    im=Image.new('RGB',(maat,maat),kleur)
    d=ImageDraw.Draw(im)
    for y in range(0,maat,stap):
        for x in range(0,maat,stap):
            d.rectangle([x,y,x+stap,y+stap],fill=tint(kleur,rng.uniform(0.96,1.04)),outline=tint(kleur,0.82))
    return im

def vlak(kleur,rng,maat=T):
    im=Image.effect_noise((maat,maat),14).convert('RGB')
    return Image.blend(Image.new('RGB',(maat,maat),kleur),im,0.06)

def staal_vloer(inst,rng):
    materiaal=haal(inst,'vloer.materiaal','eiken')
    m=catalogus()['index']['vloer.materiaal']['opties'].get(materiaal,{})
    soort=m.get('soort','hout')
    if soort=='hout':
        kleur=optiekleur('vloer.houtkleur',haal(inst,'vloer.houtkleur')) if haal(inst,'vloer.houtkleur') else rgb(m.get('kleur','#c9a97c'))
        if materiaal in ('walnoot','essen') and haal(inst,'vloer.houtkleur') in (None,'naturel_eiken'):
            kleur=rgb(m['kleur'])
        return hout(kleur,haal(inst,'vloer.patroon','brede_planken'),rng)
    kleur=rgb(m.get('kleur','#bdb6aa'))
    return tegel(kleur,rng) if soort=='tegel' else vlak(kleur,rng)

def staal_keuken(inst,rng):
    front=optiekleur('keuken.fronten_kleur',haal(inst,'keuken.fronten_kleur'),'#cdbfa8')
    blad=optiekleur('keuken.werkblad',haal(inst,'keuken.werkblad'),'#e7e1d6')
    im=hout(optiekleur('vloer.houtkleur',haal(inst,'vloer.houtkleur','naturel_eiken')),'brede_planken',rng)
    d=ImageDraw.Draw(im)
    d.rectangle([40,60,T-40,230],fill=blad,outline=tint(blad,0.7),width=3)
    d.rectangle([40,230,T-40,262],fill=front,outline=tint(front,0.7),width=2)
    for x in range(40,T-40,110):
        d.line([x,230,x,262],fill=tint(front,0.7),width=2)
    d.rounded_rectangle([90,95,230,195],8,fill=(30,30,32))
    for cx,cy in ((125,120),(195,120),(125,170),(195,170)):
        d.ellipse([cx-20,cy-20,cx+20,cy+20],outline=(110,110,112),width=3)
    d.rounded_rectangle([300,95,430,195],10,fill=(196,198,200),outline=(140,142,144),width=3)
    d.ellipse([356,82,374,100],fill=(150,152,154))
    d.rectangle([150,330,370,470],fill=blad,outline=tint(blad,0.7),width=3)
    return im

def staal_wand(inst,rng):
    wand=optiekleur('grafisch.wandkleur',haal(inst,'grafisch.wandkleur'),'#4d4a46')
    im=Image.new('RGB',(T,T),'white')
    vloer=hout(optiekleur('vloer.houtkleur',haal(inst,'vloer.houtkleur','naturel_eiken')),'brede_planken',rng)
    im.paste(vloer.crop((0,0,T-70,T-70)),(70,70))
    d=ImageDraw.Draw(im)
    d.rectangle([70,70,T,100],fill=wand); d.rectangle([70,70,100,T],fill=wand)
    d.rectangle([300,100,312,330],fill=wand); d.rectangle([100,330,220,342],fill=wand)
    d.rectangle([180,70,260,100],fill=(235,240,243),outline=wand,width=3)
    if sum(wand)>700:
        for r in ([70,70,T,100],[70,70,100,T],[300,100,312,330],[100,330,220,342]):
            d.rectangle(r,outline=(60,60,60),width=2)
    d.arc([222,252,402,432],180,270,fill=(60,60,60),width=2)
    return im

def staal_licht(inst,rng):
    hoek,hoogte,_=lichtrichting(inst)
    geen=haal(inst,'licht.intensiteit')=='geen' or haal(inst,'schaduw.alleen_contact')
    sterkte={'zeer_subtiel':.12,'zacht':.2,'gemiddeld':.32,'sterk':.46,'dramatisch':.62}.get(haal(inst,'licht.intensiteit','gemiddeld'),.32)
    hoek=225 if hoek is None else hoek
    vloer=hout(rgb('#c9a97c'),'brede_planken',rng)
    basis=Image.new('RGB',(T,T),'white')
    k0,k1=70,T-70
    basis.paste(tint_beeld(vloer,0.86 if not geen else 0.95).crop((0,0,k1-k0,k1-k0)),(k0,k0))
    rad=math.radians(hoek)
    weg=(-math.sin(rad),math.cos(rad))                # richting waarin licht en schaduw vallen
    d=ImageDraw.Draw(basis)
    onder=abs(weg[1])>=abs(weg[0])
    if onder:
        y=k1 if weg[1]<0 else k0
        raam=[(190,y),(330,y)]
    else:
        x=k1 if weg[0]<0 else k0
        raam=[(x,190),(x,330)]
    tafel=[230,225,330,295]
    if not geen:
        lengte=330
        vlek=Image.new('L',(T,T),0)
        ImageDraw.Draw(vlek).polygon(raam+[(raam[1][0]+weg[0]*lengte,raam[1][1]+weg[1]*lengte),
                                           (raam[0][0]+weg[0]*lengte,raam[0][1]+weg[1]*lengte)],fill=255)
        kamer=Image.new('L',(T,T),0); ImageDraw.Draw(kamer).rectangle([k0,k0,k1,k1],fill=255)
        from PIL import ImageChops
        vlek=ImageChops.multiply(vlek,kamer).filter(ImageFilter.GaussianBlur(5)).point(lambda v:int(v*min(1,sterkte*2.2)))
        licht=Image.new('RGB',(T,T),(255,244,220))
        basis=Image.composite(Image.blend(basis,licht,0.55),basis,vlek)
        worp=0.75/math.tan(math.radians(max(8,min(80,hoogte))))*45
        schaduw=Image.new('L',(T,T),0)
        ImageDraw.Draw(schaduw).polygon([(tafel[0],tafel[1]),(tafel[2],tafel[1]),(tafel[2],tafel[3]),(tafel[0],tafel[3])][0:4],fill=0)
        sd=ImageDraw.Draw(schaduw)
        for t in range(0,int(worp)+1,2):
            sd.rectangle([tafel[0]+weg[0]*t,tafel[1]+weg[1]*t,tafel[2]+weg[0]*t,tafel[3]+weg[1]*t],fill=255)
        schaduw=schaduw.filter(ImageFilter.GaussianBlur(4)).point(lambda v:int(v*sterkte*1.3))
        basis=Image.composite(Image.new('RGB',(T,T),(40,34,30)),basis,schaduw)
    else:
        schaduw=Image.new('L',(T,T),0)
        ImageDraw.Draw(schaduw).rectangle([tafel[0]-5,tafel[1]-5,tafel[2]+5,tafel[3]+5],fill=90)
        basis=Image.composite(Image.new('RGB',(T,T),(40,34,30)),basis,schaduw.filter(ImageFilter.GaussianBlur(6)))
    d=ImageDraw.Draw(basis)
    wand=(77,74,70)
    for vak in ([k0-22,k0-22,k1+22,k0],[k0-22,k1,k1+22,k1+22],[k0-22,k0,k0,k1],[k1,k0,k1+22,k1]):
        d.rectangle(vak,fill=wand)
    if onder:
        d.rectangle([raam[0][0],raam[0][1]-(22 if raam[0][1]==k0 else 0),raam[1][0],raam[0][1]+(22 if raam[0][1]==k1 else 0)],fill=(228,236,240))
    else:
        d.rectangle([raam[0][0]-(22 if raam[0][0]==k0 else 0),raam[0][1],raam[0][0]+(22 if raam[0][0]==k1 else 0),raam[1][1]],fill=(228,236,240))
    d.rectangle(tafel,fill=(206,180,140),outline=(150,125,95),width=2)
    if not geen:   # zonnetje aan de zijde waar het licht vandaan komt
        zx,zy=T/2+math.sin(rad)*(T/2-22),T/2-math.cos(rad)*(T/2-22)
        d.ellipse([zx-14,zy-14,zx+14,zy+14],fill=(250,196,60),outline=(214,150,20),width=2)
    return basis

def tint_beeld(im,factor):
    return im.point(lambda v:int(v*factor))

def staal_interieur(inst,rng):
    kleuren=PALET.get(haal(inst,'interieur.stijl'),PALET['scandinavisch_japandi'])
    im=Image.new('RGB',(T,T),'white')
    d=ImageDraw.Draw(im)
    d.rectangle([0,0,T,300],fill=kleuren[0])
    d.rounded_rectangle([40,150,300,270],22,fill=kleuren[2]); d.rounded_rectangle([60,170,160,250],14,fill=tint(rgb(kleuren[2]),1.1))
    d.rounded_rectangle([170,170,280,250],14,fill=tint(rgb(kleuren[2]),1.1))
    d.ellipse([340,160,460,260],fill=kleuren[1]); d.ellipse([420,60,490,130],fill=kleuren[3])
    for n,k in enumerate(kleuren):
        d.rectangle([n*T/5,320,(n+1)*T/5,T],fill=k)
    return im

STALEN={'vloer':staal_vloer,'keuken':staal_keuken,'wand':staal_wand,'licht':staal_licht,'interieur':staal_interieur}

def maak(thema,opties,basis,uit,titel=None):
    kolommen=2 if len(opties)==4 else 3 if len(opties)<=9 else 4
    rijen=math.ceil(len(opties)/kolommen)
    marge,kop,voet=40,110,96
    blad=Image.new('RGB',(marge+kolommen*(T+marge),kop+rijen*(T+voet+marge)+40),'white')
    d=ImageDraw.Draw(blad)
    d.text((marge,34),titel or f'Keuzeblad {thema}',font=font(40,True),fill=(30,30,30))
    lijst=[]
    for n,keuze in enumerate(opties,1):
        inst=meng(basis,{})
        for sleutel,waarde in keuze.items():
            plaats(inst,sleutel,waarde)
        staal=STALEN[thema](inst,random.Random(7))
        x,y=marge+((n-1)%kolommen)*(T+marge),kop+((n-1)//kolommen)*(T+voet+marge)
        blad.paste(staal,(x,y))
        d.rectangle([x,y,x+T,y+T],outline=(120,120,120))
        d.ellipse([x+14,y+14,x+74,y+74],fill='white',outline=(30,30,30),width=3)
        cijfer=str(n)
        f=font(34,True)
        d.text((x+44-d.textlength(cijfer,font=f)/2,y+24),cijfer,font=f,fill=(30,30,30))
        label=' · '.join(toon_waarde(s,w) for s,w in keuze.items() if not isinstance(w,bool))
        if keuze.get('schaduw.alleen_contact'):
            label+=' · alleen contactschaduw'
        f=font(22)
        woorden,regel,regels=label.split(),'',[]
        for woord in woorden:
            if d.textlength(regel+' '+woord,font=f)>T:
                regels.append(regel); regel=woord
            else:
                regel=(regel+' '+woord).strip()
        regels.append(regel)
        for r,tekst in enumerate(regels[:3]):
            d.text((x,y+T+10+r*28),tekst,font=f,fill=(40,40,40))
        lijst.append({'nummer':n,'label':label,'instellingen':keuze})
    d.text((marge,blad.height-44),'Lokaal opgebouwde stalen ter oriëntatie. Kleur en materiaal in de uiteindelijke impressie kunnen afwijken.',
           font=font(18),fill=(110,110,110))
    uit=Path(uit); uit.mkdir(parents=True,exist_ok=True)
    blad.save(uit/f'keuzeblad-{thema}.png')
    schrijf(uit/f'keuzeblad-{thema}.yaml',{'thema':thema,'opties':lijst})
    return uit/f'keuzeblad-{thema}.png',lijst

def main():
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('thema',choices=list(STALEN))
    p.add_argument('--optie',action='append',default=[],help='sleutel=waarde,sleutel=waarde')
    p.add_argument('--aantal',type=int)
    p.add_argument('--titel')
    p.add_argument('--project',default='.'); p.add_argument('--type'); p.add_argument('--verdieping')
    p.add_argument('--out',required=True)
    a=p.parse_args()
    basis=Project(a.project).oplossen(a.type,a.verdieping)[0]
    opties=[]
    for tekst in a.optie:
        keuze={}
        for paar in tekst.split(','):
            if '=' not in paar:
                fout(f'Schrijf "{paar}" als sleutel=waarde.')
            k,v=paar.split('=',1)
            keuze[k.strip()]=normaliseer(k.strip(),v)
        opties.append(keuze)
    opties=opties or STANDAARD[a.thema]
    if a.aantal:
        opties=opties[:a.aantal]
    if not 2<=len(opties)<=12:
        fout('Een keuzeblad heeft twee tot twaalf opties.')
    pad,lijst=maak(a.thema,opties,basis,a.out,a.titel)
    print(pad)
    for o in lijst:
        print(f'  {o["nummer"]}. {o["label"]}')
    print('Lokaal gemaakt, geen kosten. Kies met: instellingen.py kies',pad.with_suffix('.yaml'),'NUMMER')

if __name__=='__main__':
    main()
