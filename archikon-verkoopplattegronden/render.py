"""One local proof, one free connection check or one Gemini image request. Python 3.11+."""
import argparse, base64, io, json, os, re, sys, tempfile, urllib.request, urllib.error
from pathlib import Path

API='https://generativelanguage.googleapis.com/v1beta/models'
RATIOS=[(1,1),(3,4),(4,3),(2,3),(3,2),(4,5),(5,4),(9,16),(16,9)]

def read_plan(a):
    import pymupdf
    from PIL import Image
    if not a.file.is_file():
        raise SystemExit(f'Bestand niet gevonden: {a.file}')
    if a.file.suffix.lower()=='.pdf':
        with pymupdf.open(a.file) as doc:
            if not 1<=a.page<=len(doc):
                raise SystemExit(f'Kies pagina 1 t/m {len(doc)}')
            p=doc[a.page-1]
            r=p.rect
            x,y,u,v=a.crop
            clip=pymupdf.Rect(r.x0+x*r.width,r.y0+y*r.height,r.x0+u*r.width,r.y0+v*r.height)
            z=3000/max(clip.width,clip.height)
            pix=p.get_pixmap(matrix=pymupdf.Matrix(z,z),clip=clip,alpha=False,annots=False)
            return Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
    if a.file.suffix.lower()!='.dxf':
        raise SystemExit('Kies een PDF of DXF.')
    import ezdxf, matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy
    try:
        doc=ezdxf.readfile(a.file)
    except (OSError,ezdxf.DXFError) as e:
        raise SystemExit(f'DXF niet leesbaar: {e}')
    names=[layer.dxf.name for layer in doc.layers]
    print('Lagen', names)
    lower={n.lower():n for n in names}
    for name in a.hide:
        if name.lower() not in lower:
            raise SystemExit(f'Laag "{name}" bestaat niet. Kies uit de lagen hierboven.')
        doc.layers.get(lower[name.lower()]).off()
    fig=plt.figure(figsize=(10,10))
    ax=fig.add_axes([0,0,1,1])
    cfg=Configuration(background_policy=BackgroundPolicy.WHITE,color_policy=ColorPolicy.BLACK)
    Frontend(RenderContext(doc),MatplotlibBackend(ax),config=cfg).draw_layout(doc.modelspace(),finalize=True)
    buf=io.BytesIO()
    fig.savefig(buf,format='png',dpi=300,bbox_inches='tight',pad_inches=.05,facecolor='white')
    plt.close(fig)
    im=Image.open(buf).convert('RGB')
    return im.crop(tuple(round(n*d) for n,d in zip(a.crop,im.size*2)))

def part(im):
    buf=io.BytesIO()
    im.save(buf,'PNG')
    return {'inlineData':{'mimeType':'image/png','data':base64.b64encode(buf.getvalue()).decode()}}

def api_key():
    key=(os.getenv('GEMINI_API_KEY') or '').strip()
    if not key:
        raise SystemExit('GEMINI_API_KEY ontbreekt. Geen aanvraag verstuurd.')
    return key

def call(url,key,payload=None,timeout=60):
    """Return (status, json). The key only travels in a header, never in the URL or output."""
    data=json.dumps(payload).encode() if payload is not None else None
    req=urllib.request.Request(url,data,{'Content-Type':'application/json','x-goog-api-key':key})
    try:
        with urllib.request.urlopen(req,timeout=timeout) as res:
            return res.status,json.load(res)
    except urllib.error.HTTPError as e:
        try:
            body=json.load(e)
        except ValueError:
            body={}
        return e.code,body

def reason(body):
    msg=str(body.get('error',{}).get('message','')).replace('\n',' ')
    return msg[:300] or 'geen toelichting'

def check(model):
    """Free check: reads model metadata only. Generates nothing."""
    key=api_key()
    try:
        status,body=call(f'{API}/{model}',key)
        if status==200:
            methods=body.get('supportedGenerationMethods',[])
            print(f'Verbinding en sleutel in orde. Model {model} ({body.get("displayName","?")}) is beschikbaar.')
            if 'generateContent' not in methods:
                raise SystemExit('Let op: dit model ondersteunt generateContent niet.')
            print('Er is geen beeld gegenereerd en er zijn geen kosten gemaakt.')
            return
        if status in (400,401,403):
            raise SystemExit(f'Google weigert de sleutel (HTTP {status}): {reason(body)}')
        print(f'Sleutel werkt, maar model {model} is niet gevonden (HTTP {status}).')
        names,token=[],''
        while True:
            status,body=call(f'{API}?pageSize=200'+(f'&pageToken={token}' if token else ''),key)
            if status!=200:
                raise SystemExit(f'Modellenlijst niet opgehaald (HTTP {status}): {reason(body)}')
            names+=[m['name'].removeprefix('models/') for m in body.get('models',[])
                    if 'generateContent' in m.get('supportedGenerationMethods',[])]
            token=body.get('nextPageToken','')
            if not token:
                break
        images=[n for n in names if 'image' in n or 'banana' in n]
        print('Beschikbare beeldmodellen voor deze sleutel:',', '.join(images) or 'geen')
        raise SystemExit('Kies een van deze modellen met --model.')
    except OSError as e:
        raise SystemExit(f'Geen verbinding met Google: {e}')

def request_image(parts,model,size,ratio):
    from PIL import Image
    key=api_key()
    payload={'contents':[{'role':'user','parts':parts}], 'generationConfig':{
        'responseModalities':['TEXT','IMAGE'],'imageConfig':{'aspectRatio':ratio,'imageSize':size}}}
    try:
        status,data=call(f'{API}/{model}:generateContent',key,payload,timeout=600)
    except (OSError,ValueError):
        raise SystemExit('Geen bruikbaar antwoord. Controleer gebruik bij Google voor opnieuw starten.')
    if status!=200:
        raise SystemExit(f'Google HTTP {status}: {reason(data)}\nControleer toegang, model, quota en beeldinstellingen.')
    said=[]
    for c in data.get('candidates',[]):
        for p in c.get('content',{}).get('parts',[]):
            if 'inlineData' in p and not p.get('thought'):
                return Image.open(io.BytesIO(base64.b64decode(p['inlineData']['data']))).convert('RGB')
            if p.get('text') and not p.get('thought'):
                said.append(p['text'].strip()[:300])
        said.append(f'finishReason={c.get("finishReason")}')
    block=data.get('promptFeedback',{}).get('blockReason')
    if block:
        said.append(f'blockReason={block}')
    raise SystemExit('Google leverde geen beeld. Controleer de aanvraag voor herhaling.\n'+' | '.join(said))

def main():
    for stream in (sys.stdout,sys.stderr):
        stream.reconfigure(encoding='utf-8',errors='replace')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=Path,nargs='?')
    parser.add_argument('--page',type=int,default=1)
    parser.add_argument('--crop',type=float,nargs=4,default=[0,0,1,1],metavar=('LINKS','BOVEN','RECHTS','ONDER'))
    parser.add_argument('--hide',action='append',default=[])
    parser.add_argument('--ref',action='append',type=Path,default=[])
    parser.add_argument('--notes',type=Path)
    parser.add_argument('--out',type=Path,help='map waarin de Archikon-uitvoermap komt (standaard naast de bron)')
    parser.add_argument('--check',action='store_true',help='gratis test van sleutel, verbinding en model')
    parser.add_argument('--send',action='store_true',help='betaalde aanvraag bij Google')
    parser.add_argument('--model',default='gemini-nano-banana-3')
    parser.add_argument('--size',choices=['1K','2K','4K','8K'],default='2K')
    a=parser.parse_args()
    if not re.fullmatch('[a-zA-Z0-9._-]+',a.model):
        parser.error('Ongeldige modelnaam.')
    if a.check:
        if a.send or a.file:
            parser.error('--check werkt zonder bestand en zonder --send.')
        return check(a.model)
    if not a.file:
        parser.error('Geef een PDF of DXF op, of gebruik --check.')
    x,y,u,v=a.crop
    if not (0<=x<u<=1 and 0<=y<v<=1 and len(a.ref)<=3):
        parser.error('Controleer uitsnede en aantal referenties (maximaal 3).')
    for path in [*a.ref,*([a.notes] if a.notes else [])]:
        if not path.is_file():
            parser.error(f'Bestand niet gevonden: {path}')
    if a.send:
        api_key()
    from PIL import Image, ImageOps
    im=read_plan(a)
    if min(im.size)<50:
        raise SystemExit('Uitsnede is te klein of de tekening is leeg.')
    w,h=min(RATIOS,key=lambda t:abs(im.width*t[1]/(im.height*t[0])-1))
    unit=3000//max(w,h)
    frame=(w*unit,h*unit)
    plan=ImageOps.pad(im,frame,color='white')
    base=a.out or a.file.resolve().parent
    base.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='Archikon-',dir=base))
    plan.save(out/'bron.png')
    prompt=Path(__file__).with_name('stijl.txt').read_text(encoding='utf8')
    if a.notes:
        prompt+='\nProject notes:\n'+a.notes.read_text(encoding='utf-8-sig')
    (out/'opdracht.txt').write_text(prompt,encoding='utf8')
    parts=[part(plan)]
    for i,path in enumerate(a.ref,1):
        ref=ImageOps.exif_transpose(Image.open(path)).convert('RGB')
        ref.thumbnail((1600,1600))
        ref.save(out/f'stijl-{i}.png')
        parts.append(part(ref))
    print(out,a.model,a.size,f'{w}:{h}')
    if not a.send:
        print('Lokale proef. Niets verzonden.')
        return
    result=request_image(parts+[{'text':prompt}],a.model,a.size,f'{w}:{h}')
    result.save(out/'impressie.png')
    pair=Image.new('RGB',(2400,1500),'white')
    for i,pic in enumerate((plan,result)):
        pair.paste(ImageOps.pad(pic,(1190,1500),color='white'),(1200*i,0))
    pair.save(out/'vergelijking.jpg',quality=94)
    print('Klaar. Bekijk vergelijking.jpg en impressie.png.')
if __name__=='__main__':
    main()
