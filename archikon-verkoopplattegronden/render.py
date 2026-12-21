"""Lokale proef, gratis verbindingstest of betaalde beeldaanvraag. Python 3.11+.

  python render.py --project MAP --type A --verdieping bg            lokale proef, niets verzonden
  python render.py --project MAP --type A --verdieping bg --send     betaalde aanvraag volgens de instellingen
  python render.py --project MAP --alle [--send]                     alle woningtypen en verdiepingen met een bron
  python render.py TEKENING.pdf --crop 0.1 0.1 0.9 0.9               losse proef met de projectinstellingen
  python render.py TEKENING.pdf --analyse                            tekst, schaal en opbouw van de tekening
  python render.py --check                                           sleutel, verbinding en model, zonder kosten
"""
import argparse, base64, io, json, os, re, sys, tempfile, urllib.request, urllib.error, uuid
from pathlib import Path
import yaml
from instellingen import SKILL, Project, boek, besteed, catalogus, haal, kosten, providers, schrijf, slug, fout

GOOGLE='https://generativelanguage.googleapis.com/v1beta/models'
OPENAI='https://api.openai.com/v1'
RATIOS=[(1,1),(3,4),(4,3),(2,3),(3,2),(4,5),(5,4),(9,16),(16,9)]
SLEUTEL={'google':'GEMINI_API_KEY','openai':'OPENAI_API_KEY'}
EENHEID={1:25.4,2:304.8,4:1,5:10,6:1000}     # DXF $INSUNITS naar millimeter

def read_plan(bestand,pagina,crop,verbergen,schaal,wis=()):
    """Geeft (beeld, pixels per meter of None)."""
    import pymupdf
    from PIL import Image
    bestand=Path(bestand)
    if not bestand.is_file():
        fout(f'Bestand niet gevonden: {bestand}')
    if bestand.suffix.lower()=='.pdf':
        with pymupdf.open(bestand) as doc:
            if not 1<=pagina<=len(doc):
                fout(f'Kies pagina 1 t/m {len(doc)}')
            p=doc[pagina-1]
            r=p.rect
            x,y,u,v=crop
            clip=pymupdf.Rect(r.x0+x*r.width,r.y0+y*r.height,r.x0+u*r.width,r.y0+v*r.height)
            z=3000/max(clip.width,clip.height)
            pix=p.get_pixmap(matrix=pymupdf.Matrix(z,z),clip=clip,alpha=False,annots=False)
            ppm=z/(0.0254/72*schaal) if schaal else None
            im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
            from PIL import ImageDraw
            for a,b,c,d in wis:          # vlakken van buurwoningen wit maken, in fracties van de pagina
                ImageDraw.Draw(im).rectangle([(a-x)/(u-x)*im.width,(b-y)/(v-y)*im.height,(c-x)/(u-x)*im.width,(d-y)/(v-y)*im.height],fill='white')
            return im,ppm
    if bestand.suffix.lower()!='.dxf':
        fout('Kies een PDF of DXF.')
    import ezdxf, matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy
    try:
        doc=ezdxf.readfile(bestand)
    except (OSError,ezdxf.DXFError) as e:
        fout(f'DXF niet leesbaar: {e}')
    namen=[laag.dxf.name for laag in doc.layers]
    print('Lagen',namen)
    klein={n.lower():n for n in namen}
    for naam in verbergen:
        if naam.lower() not in klein:
            fout(f'Laag "{naam}" bestaat niet. Kies uit de lagen hierboven.')
        doc.layers.get(klein[naam.lower()]).off()
    fig=plt.figure(figsize=(10,10))
    ax=fig.add_axes([0,0,1,1])
    cfg=Configuration(background_policy=BackgroundPolicy.WHITE,color_policy=ColorPolicy.BLACK)
    Frontend(RenderContext(doc),MatplotlibBackend(ax),config=cfg).draw_layout(doc.modelspace(),finalize=True)
    x0,x1=ax.get_xlim()
    buf=io.BytesIO()
    fig.savefig(buf,format='png',dpi=300,bbox_inches='tight',pad_inches=.05,facecolor='white')
    plt.close(fig)
    im=Image.open(buf).convert('RGB')
    mm=EENHEID.get(doc.header.get('$INSUNITS',4),1)*(schaal or 1)   # schaal 1 = tekening op ware grootte
    ppm=float((im.width-30)/abs(x1-x0)/mm*1000) if x1!=x0 else None
    return im.crop(tuple(round(n*d) for n,d in zip(crop,im.size*2))),ppm

def analyse(bestand,pagina,crop):
    import pymupdf
    bestand=Path(bestand)
    if bestand.suffix.lower()!='.pdf':
        im,_=read_plan(bestand,1,[0,0,1,1],[],None)
        print(f'DXF, weergave {im.width}x{im.height} px. Lagen staan hierboven.')
        return
    with pymupdf.open(bestand) as doc:
        print(f'{len(doc)} pagina(s)')
        p=doc[pagina-1]
        r=p.rect
        tekst=p.get_text()
        print(f'Pagina {pagina}: {r.width/72*25.4:.0f} x {r.height/72*25.4:.0f} mm · {len(p.get_drawings())} vectorpaden · '
              f'{len(p.get_images())} rasterbeeld(en) · {len(tekst)} tekens tekst')
        schalen=sorted(set(re.findall(r'1\s*:\s*(\d{2,4})',tekst)))
        print('Schaal in de tekst:',', '.join('1:'+s for s in schalen) or 'niet gevonden')
        if not p.get_drawings() and p.get_images():
            print('De plattegrond is een rasterbeeld: ruimtenamen in het beeld zijn niet uitleesbaar, lijnwerk-overlay heeft weinig zin.')
        x,y,u,v=crop
        print('Tekst binnen de uitsnede (positie als fractie van de uitsnede):')
        for x0,y0,x1,y1,woord,*_ in p.get_text('words'):
            fx,fy=((x0+x1)/2-r.x0)/r.width,((y0+y1)/2-r.y0)/r.height
            if x<=fx<=u and y<=fy<=v:
                print(f'  {(fx-x)/(u-x):.3f} {(fy-y)/(v-y):.3f}  {woord}')

def png(im):
    buf=io.BytesIO()
    im.save(buf,'PNG')
    return buf.getvalue()

def sleutel(provider):
    key=(os.getenv(SLEUTEL[provider]) or '').strip()
    if not key:
        fout(f'{SLEUTEL[provider]} ontbreekt. Geen aanvraag verstuurd.')
    return key

def call(url,kop,data=None,timeout=60):
    """Geeft (status, json). Sleutels reizen alleen in headers, nooit in de URL of de uitvoer."""
    req=urllib.request.Request(url,data,kop)
    try:
        with urllib.request.urlopen(req,timeout=timeout) as res:
            return res.status,json.load(res)
    except urllib.error.HTTPError as e:
        try:
            body=json.load(e)
        except ValueError:
            body={}
        return e.code,body

def reden(body):
    err=body.get('error',{})
    msg=str(err.get('message','') if isinstance(err,dict) else err).replace('\n',' ')
    return msg[:300] or 'geen toelichting'

def kop(provider,soort='application/json'):
    key=sleutel(provider)
    return {'Content-Type':soort,**({'x-goog-api-key':key} if provider=='google' else {'Authorization':f'Bearer {key}'})}

def check(provider,model):
    """Gratis controle: leest alleen modelgegevens. Genereert niets."""
    naam={'google':'Google','openai':'OpenAI'}[provider]
    try:
        status,body=call(f'{GOOGLE}/{model}' if provider=='google' else f'{OPENAI}/models/{model}',kop(provider))
        if status==200:
            print(f'{naam}: verbinding en sleutel in orde. Model {model} is beschikbaar. Geen beeld gemaakt, geen kosten.')
            return
        if status in (400,401,403):
            fout(f'{naam} weigert de sleutel (HTTP {status}): {reden(body)}')
        print(f'{naam}: sleutel werkt, maar model {model} is niet gevonden (HTTP {status}).')
        status,body=call(f'{GOOGLE}?pageSize=200' if provider=='google' else f'{OPENAI}/models',kop(provider))
        if status!=200:
            fout(f'Modellenlijst niet opgehaald (HTTP {status}): {reden(body)}')
        namen=[m.get('name','').removeprefix('models/') or m.get('id','') for m in body.get('models',body.get('data',[]))]
        print('Beschikbare beeldmodellen:',', '.join(n for n in namen if 'image' in n or 'banana' in n) or 'geen')
        fout('Kies een van deze modellen als modelnaam.')
    except OSError as e:
        fout(f'Geen verbinding met {naam}: {e}')

def vraag_google(beelden,prompt,model,size,ratio):
    from PIL import Image
    parts=[{'inlineData':{'mimeType':'image/png','data':base64.b64encode(png(b)).decode()}} for b in beelden]+[{'text':prompt}]
    payload={'contents':[{'role':'user','parts':parts}],'generationConfig':{
        'responseModalities':['TEXT','IMAGE'],'imageConfig':{'aspectRatio':ratio,'imageSize':size}}}
    status,data=call(f'{GOOGLE}/{model}:generateContent',kop('google'),json.dumps(payload).encode(),600)
    if status!=200:
        fout(f'Google HTTP {status}: {reden(data)}\nControleer toegang, model, quota en beeldinstellingen.')
    gezegd=[]
    for c in data.get('candidates',[]):
        for p in c.get('content',{}).get('parts',[]):
            if 'inlineData' in p and not p.get('thought'):
                return Image.open(io.BytesIO(base64.b64decode(p['inlineData']['data']))).convert('RGB')
            if p.get('text') and not p.get('thought'):
                gezegd.append(p['text'].strip()[:300])
        gezegd.append(f'finishReason={c.get("finishReason")}')
    fout('Google leverde geen beeld. Controleer de aanvraag voor herhaling.\n'+' | '.join(gezegd))

def vraag_openai(beelden,prompt,model,kwaliteit):
    from PIL import Image
    grens=uuid.uuid4().hex
    delen=[]
    for naam,waarde in (('model',model),('prompt',prompt),('quality',kwaliteit),('size','auto'),('n','1')):
        delen.append(f'--{grens}\r\nContent-Disposition: form-data; name="{naam}"\r\n\r\n{waarde}\r\n'.encode())
    for n,b in enumerate(beelden):
        delen.append(f'--{grens}\r\nContent-Disposition: form-data; name="image[]"; filename="beeld{n}.png"\r\n'
                     f'Content-Type: image/png\r\n\r\n'.encode()+png(b)+b'\r\n')
    delen.append(f'--{grens}--\r\n'.encode())
    status,data=call(f'{OPENAI}/images/edits',kop('openai',f'multipart/form-data; boundary={grens}'),b''.join(delen),600)
    if status!=200:
        fout(f'OpenAI HTTP {status}: {reden(data)}\nControleer toegang, model, quota en beeldinstellingen.')
    try:
        return Image.open(io.BytesIO(base64.b64decode(data['data'][0]['b64_json']))).convert('RGB')
    except (KeyError,IndexError,TypeError):
        fout('OpenAI leverde geen beeld. Controleer de aanvraag voor herhaling.')

def opdracht(project,type_,verdieping,a):
    """Eén plattegrond: lokale proef en, met --send, de betaalde aanvragen."""
    from PIL import Image, ImageOps
    import nabewerking, prompt as promptbouw
    inst,_,vloer=project.oplossen(type_,verdieping)
    if a.provider:
        inst['model']['provider']=a.provider
    bron=vloer.get('bron') or {}
    bestand=a.file or (project.wortel/bron['bestand'] if bron.get('bestand') else None)
    if not bestand:
        fout('Geen brontekening: geef een PDF of DXF op of leg de bron vast met instellingen.py bron.')
    crop=a.crop or bron.get('crop') or [0,0,1,1]
    x,y,u,v=crop
    if not (0<=x<u<=1 and 0<=y<v<=1):
        fout('Controleer de uitsnede: links boven rechts onder als fracties van 0 tot 1.')
    im,ppm=read_plan(bestand,a.page or bron.get('pagina',1),crop,a.hide or bron.get('verbergen') or [],a.schaal or bron.get('schaal'),bron.get('wis') or [])
    if min(im.size)<50:
        fout('Uitsnede is te klein of de tekening is leeg.')
    rand=round(max(im.size)*0.04)           # wit papier rondom, nodig voor marge, schaalbalk en buitenschaduw
    im=ImageOps.expand(im,rand,'white')
    w,h=min(RATIOS,key=lambda t:abs(im.width*t[1]/(im.height*t[0])-1))
    unit=3000//max(w,h)
    frame=(w*unit,h*unit)
    if ppm:
        ppm*=min(frame[0]/im.width,frame[1]/im.height)
    plan=ImageOps.pad(im,frame,color='white')
    notities=Path(a.notes).read_text(encoding='utf-8-sig') if a.notes else None
    refs=([{'bestand':str(p)} for p in a.ref] if a.ref else list(haal(inst,'referenties') or []))
    presentatie=promptbouw.catalogus()['index']['presentatie.stijl']['opties'].get(haal(inst,'presentatie.stijl')) or {}
    lijnstijl=bool(presentatie.get('lijnstijl'))
    if lijnstijl and not a.ref:      # 2D-stijl: de fotorealistische referenties zouden de stijl tegenwerken
        refs=[{'bestand':presentatie['voorbeeld'],'alleen':'presentatie'}]
    wand=(promptbouw.catalogus()['index']['grafisch.wandkleur']['opties'].get(haal(inst,'grafisch.wandkleur')) or {}).get('voorbeeld')
    if wand and not lijnstijl and haal(inst,'grafisch.wandvoorbeeld',True):
        refs.append({'bestand':wand,'alleen':'wand'})
    meubels=(promptbouw.catalogus()['index']['meubilair.kleurstijl']['opties'].get(haal(inst,'meubilair.kleurstijl')) or {}).get('voorbeeld')
    if meubels and not lijnstijl and haal(inst,'meubilair.stijlvoorbeeld',True) and haal(inst,'meubilair.modus')!='ongemeubileerd':
        refs.append({'bestand':meubels,'alleen':'meubels'})
    inst['referenties']=refs
    tekst=promptbouw.bouw(inst,vloer,ppm,frame[0],notities)
    hoek,zonhoogte,toelichting=promptbouw.lichtrichting(inst)
    basis=Path(a.out) if a.out else Path(bestand).resolve().parent
    basis.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='Archikon-'+(f'{slug(type_)}-' if type_ else ''),dir=basis))
    plan.save(out/'bron.png')
    (out/'opdracht.txt').write_text(tekst,encoding='utf8')
    beelden=[plan]
    for i,r in enumerate(refs,1):
        pad=next((p for p in (Path(r['bestand']),SKILL/r['bestand'],project.wortel/r['bestand']) if p.is_file()),None)
        if not pad:
            fout(f'Stijlreferentie niet gevonden: {r["bestand"]}')
        ref=ImageOps.exif_transpose(Image.open(pad)).convert('RGB')
        ref.thumbnail((1600,1600))
        ref.save(out/f'stijl-{i}.png')
        beelden.append(ref)
    schrijf(out/'instellingen.yaml',{'instellingen':inst,'verdieping':vloer,'px_per_m':ppm,'lichthoek':hoek,'zonhoogte':zonhoogte,
                                     'woningtype':type_,'verdiepingsnaam':verdieping})
    per,totaal=kosten(inst)
    kwaliteit=haal(inst,'model.kwaliteit')
    varianten=int(haal(inst,'model.varianten',1))
    print(f'{out} · {w}:{h} · {kwaliteit} · {varianten} variant(en) · {", ".join(per)} · geschat ${totaal:.2f}'
          +(f' · schaal {ppm:.0f} px per meter' if ppm else ' · schaal onbekend')+(f' · {toelichting}' if toelichting else ''))
    # gratis voorvertoning van alles wat het script zelf tekent
    proef,meldingen=nabewerking.verwerk(plan,inst,vloer,plan,ppm,hoek,zonhoogte)
    proef.save(out/'proef-opmaak.png')
    for m in meldingen:
        print('Let op:',m)
    if not a.send:
        print('Lokale proef. Niets verzonden. Bekijk bron.png, opdracht.txt en proef-opmaak.png.')
        return out,0
    grens_beeld,grens_project=haal(inst,'model.max_kosten_per_beeld'),haal(inst,'model.max_kosten_per_project')
    for p,prijs in per.items():
        sleutel(p)
        if grens_beeld is not None and prijs>grens_beeld:
            fout(f'Niet verzonden: een beeld bij {p} op kwaliteit {kwaliteit} kost naar schatting ${prijs:.3f}, '
                 f'boven de limiet van ${grens_beeld} per afbeelding.')
    al=besteed(project)
    if grens_project is not None and al+totaal>grens_project:
        fout(f'Niet verzonden: dit project staat op ${al:.2f} en deze opdracht kost naar schatting ${totaal:.2f}, '
             f'samen boven de projectlimiet van ${grens_project}.')
    cat=catalogus()['kwaliteit']
    for p in per:
        for n in range(1,varianten+1):
            naam=f'impressie-{p}-{n}'
            boek(project,{'provider':p,'kwaliteit':kwaliteit,'usd':per[p],'omschrijving':f'{type_ or Path(bestand).name} {verdieping or ""} {naam}'.strip()})
            if p=='google':
                ruw=vraag_google(beelden,tekst,haal(inst,'model.google_model'),cat['google'][kwaliteit],f'{w}:{h}')
            else:
                ruw=vraag_openai(beelden,tekst,haal(inst,'model.openai_model'),cat['openai'][kwaliteit])
            ruw.save(out/f'{naam}-ruw.png')
            klaar,meldingen=nabewerking.verwerk(ruw,inst,vloer,plan,ppm,hoek,zonhoogte)
            klaar.save(out/f'{naam}.png')
            if haal(inst,'uitvoer.vergelijkingsblad',True):
                nabewerking.vergelijking(plan,klaar,out/f'{naam.replace("impressie","vergelijking")}.jpg')
            for m in meldingen:
                print('Let op:',m)
            print(f'Klaar: {out/naam}.png')
    return out,totaal

def main():
    for stream in (sys.stdout,sys.stderr):
        stream.reconfigure(encoding='utf-8',errors='replace')
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('file',type=Path,nargs='?')
    p.add_argument('--project',default='.',help='projectmap met .archikon')
    p.add_argument('--type'); p.add_argument('--verdieping')
    p.add_argument('--alle',action='store_true',help='alle woningtypen en verdiepingen met een vastgelegde bron')
    p.add_argument('--page',type=int)
    p.add_argument('--crop',type=float,nargs=4,metavar=('LINKS','BOVEN','RECHTS','ONDER'))
    p.add_argument('--hide',action='append')
    p.add_argument('--schaal',type=float,help='schaal van de tekening, bijvoorbeeld 100 voor 1:100')
    p.add_argument('--ref',action='append',type=Path,help='vervangt de ingestelde stijlreferenties')
    p.add_argument('--notes',type=Path)
    p.add_argument('--out',type=Path,help='map waarin de uitvoermap komt (standaard naast de bron)')
    p.add_argument('--provider',choices=['google','openai','beide','auto'],help='overschrijft het ingestelde beeldmodel')
    p.add_argument('--analyse',action='store_true',help='toont tekst, schaal en opbouw van de tekening')
    p.add_argument('--check',action='store_true',help='gratis test van sleutel, verbinding en model')
    p.add_argument('--send',action='store_true',help='betaalde aanvraag')
    a=p.parse_args()
    project=Project(a.project)
    if a.check:
        if a.send or a.file:
            p.error('--check werkt zonder bestand en zonder --send.')
        inst=project.oplossen(a.type,a.verdieping)[0]
        if a.provider:
            inst['model']['provider']=a.provider
        for prov in providers(inst):
            check(prov,haal(inst,f'model.{prov}_model'))
        return
    if a.analyse:
        if not a.file:
            p.error('Geef een tekening op.')
        return analyse(a.file,a.page or 1,a.crop or [0,0,1,1])
    if a.alle:
        werk=[(t,v) for t in project.typen() for v,d in (project.type(t).get('verdiepingen') or {}).items() if (d.get('bron') or {}).get('bestand')]
        if not werk:
            fout('Geen woningtypen met een vastgelegde bron gevonden.')
        if a.send:
            schatting=sum(kosten(project.oplossen(t,v)[0])[1] for t,v in werk)
            print(f'Batch van {len(werk)} plattegronden, geschat ${schatting:.2f} · al besteed ${besteed(project):.2f}')
        for t,v in werk:
            opdracht(project,t,v,a)
        return
    if not a.file and not (a.type and a.verdieping):
        p.error('Geef een PDF of DXF op, of --type en --verdieping, of gebruik --check.')
    opdracht(project,a.type,a.verdieping,a)

if __name__=='__main__':
    main()
