"""Hulpfuncties: panorama naar Nano Banana sturen met een harde kostenrem.

Gebruik: python3 nano_banana.py <werkmap> <stap>
Stap 'proef': heel panorama, Flash 1K.  Stap 'groot': heel panorama, Pro 2K of 4K.
De sleutel komt uit GEMINI_API_KEY en wordt nooit getoond.
"""
import base64, io, json, os, sys, time, urllib.request, urllib.error
import numpy as np, cv2
from PIL import Image

MAX_USD = float(os.environ.get('MAX_USD', 1.00))  # kostenrem per werkmap
FLASH, PRO = 'gemini-3.1-flash-image', 'gemini-3-pro-image'
# dollar per miljoen tokens: invoer, tekst/denken, beeld
TARIEF = {FLASH: (.5, 3, 60), PRO: (2, 12, 120)}
# ruime bovengrens per aanroep, vooraf gecontroleerd
MAX_PER_BEELD = {(FLASH, '1K'): .08, (FLASH, '2K'): .12, (FLASH, '4K'): .17, (PRO, '1K'): .16, (PRO, '2K'): .16, (PRO, '4K'): .27}
HIER = os.path.dirname(os.path.abspath(__file__))
BASIS = os.path.join(HIER, 'basis_360.jpg')

PROMPT = """Edit this image: turn this simple 3D render into a photograph of the same room, with only surface realism added.
The image is a 360-degree equirectangular panorama (2:1) with plain grey bars above and below. Keep the grey bars.
Keep pixel-for-pixel the same: the equirectangular projection and its curved lines, the camera, all geometry, the position, size and outline of every wall, window frame and mullion, sliding door, cabinet door, worktop, table, table leg, chair, lamp and cord, picture frame, sideboard, sofa, cushion, rug and floorboard joint, the light direction, every sun patch and every shadow edge. Do not add, remove, move or reshape any object. Left and right edges must still join seamlessly.
Change only the materials: real oiled oak wood grain on floor, table and sideboard; woven green upholstery fabric on the sofa with natural seams; linen cushions; wool rug with visible pile; fine painted plaster walls and ceiling; matt dark green lacquered kitchen fronts; a real living houseplant with the same leaves in the same places; outside a real garden with a real brick wall, real lawn, concrete paving and real leafy trees with the same silhouettes, at the same heights. Neutral, natural photographic colour and contrast.
Mind these: the sofa backrest is one continuous piece without a middle seam; add no skirting boards where there are none; the garden has only the existing trees behind the wall, no tree in front of it; ceiling and walls are smooth matt paint without visible grain or pattern; the rug is light cream with a very fine short pile, no coarse weave."""

def lees(p): return np.asarray(Image.open(p).convert('RGB'))
def bewaar(a, p): Image.fromarray(np.clip(np.round(a), 0, 255).astype('uint8')).save(p, quality=94)

def jpg(a):
    b = io.BytesIO(); Image.fromarray(a).save(b, 'JPEG', quality=95); return base64.b64encode(b.getvalue()).decode()

def uitgegeven(map_):
    p = os.path.join(map_, 'kosten.json')
    return json.load(open(p)) if os.path.exists(p) else []

def vraag(map_, naam, model, maat, verhouding, prompt, beelden):
    """Eén betaalde aanroep. Geen automatische herhaling; bij onduidelijkheid telt de bovengrens."""
    log = uitgegeven(map_); som = sum(x['usd'] for x in log); grens = MAX_PER_BEELD[(model, maat)]
    if som + grens > MAX_USD: raise SystemExit(f'Kostenrem: {som:.3f} + {grens} > {MAX_USD}')
    regel = dict(naam=naam, model=model, maat=maat, usd=grens, status='bezig'); log.append(regel)
    schrijf = lambda: json.dump(log, open(os.path.join(map_, 'kosten.json'), 'w'), indent=1)
    schrijf()
    body = {'contents': [{'parts': [{'text': prompt}] + [{'inlineData': {'mimeType': 'image/jpeg', 'data': jpg(b)}} for b in beelden]}],
            'generationConfig': {'responseModalities': ['TEXT', 'IMAGE'], 'imageConfig': {'aspectRatio': verhouding, 'imageSize': maat}}}
    r = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
        json.dumps(body).encode(), {'Content-Type': 'application/json', 'x-goog-api-key': os.environ.get('GEMINI_API_KEY', 'proxy')})
    t = time.time()
    try: d = json.load(urllib.request.urlopen(r, timeout=400))
    except urllib.error.HTTPError as e:
        regel.update(usd=0, status=f'geweigerd {e.code}'); schrijf(); raise SystemExit(e.read().decode()[:600])
    u = d.get('usageMetadata', {}); ti, tt, tb = TARIEF[model]
    beeldtok = sum(x['tokenCount'] for x in u.get('candidatesTokensDetails', []) if x['modality'] == 'IMAGE')
    if beeldtok:
        tekst = u.get('candidatesTokenCount', 0) - beeldtok + u.get('thoughtsTokenCount', 0)
        regel['usd'] = round((u.get('promptTokenCount', 0) * ti + tekst * tt + beeldtok * tb) / 1e6, 4)
    regel.update(status='ok', tokens={k: v for k, v in u.items() if isinstance(v, int)}); schrijf()
    delen = [p for c in d.get('candidates', []) for p in c.get('content', {}).get('parts', []) if 'inlineData' in p and not p.get('thought')]
    if not delen: raise SystemExit('Geen beeld: ' + json.dumps(d)[:600])
    ruw = base64.b64decode(delen[-1]['inlineData']['data']); a = lees(io.BytesIO(ruw))
    Image.fromarray(a).save(os.path.join(map_, naam + '_ruw.png'))
    print(naam, a.shape, f"${regel['usd']} totaal ${sum(x['usd'] for x in log):.3f}", f'{time.time()-t:.0f}s'); return a

def met_balken(a):
    h, w = a.shape[:2]; H = round(w * 9 / 16); y = (H - h) // 2
    u = np.full((H, w, 3), 128, 'uint8'); u[y:y + h] = a; return u

def zonder_balken(a, maat=None):
    """Snijd het 2:1-deel terug, exact in het midden, en schaal naar de maat van de basis."""
    h, w = a.shape[:2]; y = (h - w / 2) / 2; W, H = maat or (w, w // 2)
    M = np.float32([[w / W, 0, .5 * w / W - .5], [0, (w / 2) / H, y + .5 * (w / 2) / H - .5]])
    return cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)

def perspectief(pano, yaw, pitch, fov, maat):
    """Gewone uitsnede (vierkant). Zelfde kijkrichting-afspraak als de viewer; hoeken in graden."""
    h, w = pano.shape[:2]; k = np.tan(np.radians(fov) / 2); s = (np.arange(maat) + .5) / maat * 2 - 1
    x, y = np.meshgrid(s * k, -s * k); d = np.stack([x, y, np.ones_like(x)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True)
    c, n = np.cos(np.radians(pitch)), np.sin(np.radians(pitch)); X, Y, Z = d[..., 0], d[..., 1] * c + d[..., 2] * n, d[..., 2] * c - d[..., 1] * n
    u = ((np.arctan2(X, Z) + np.radians(yaw)) / (2 * np.pi) + .5) % 1 * w - .5; v = (.5 - np.arcsin(np.clip(Y, -1, 1)) / np.pi) * h - .5
    p = cv2.copyMakeBorder(pano, 0, 0, 4, 4, cv2.BORDER_WRAP)
    return cv2.remap(p, (u + 4).astype('float32'), v.astype('float32'), cv2.INTER_LINEAR if maat > w / 6 else cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)

if __name__ == '__main__':
    map_, stap = sys.argv[1:3]; os.makedirs(map_, exist_ok=True); basis = lees(BASIS)
    if stap == 'proef': model, maat = FLASH, '1K'
    elif stap == 'groot': model, maat = PRO, sys.argv[3]
    r = vraag(map_, stap, model, maat, '16:9', PROMPT, [met_balken(basis)])
    bewaar(zonder_balken(r, (basis.shape[1], basis.shape[0])), os.path.join(map_, stap + '.jpg'))
