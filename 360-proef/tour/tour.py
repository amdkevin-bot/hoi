"""Extra standpunten door Nano Banana halen, in dezelfde stijl als standpunt 1.
python3 tour.py vraag <p2|p3|p4>     betaald (4K), bewaart bron/<p>_ruw.png
python3 tour.py afwerk <p2|p3|p4>    gratis, maakt <p>_nano.jpg
Kostenrem: omgevingsvariabele MAX_USD (geldt voor de map bron/)."""
import sys, os, json, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nano_banana import *
from afwerken_hulp import vaag, stap
from herstel import terug
HIER = os.path.dirname(os.path.abspath(__file__)); BRON = os.path.join(HIER, 'bron'); W, H = 5504, 2752
# materiaalnummers in <p>_id.png (grijswaarde / 16)
KLASSE = dict(lucht=0, baksteen=1, blad=2, groen=3, vloer=4, gras=5, keuken=6, kleed=7, licht=8, linnen=9, meubel=10, plafond=11, bank=12, wand=13, zwart=14)

PROMPT = """Edit the first image into a real photograph of this room, as shot by a top architectural interior photographer on a full-frame 360 camera for a design magazine. The first image is only a crude 3D massing model of the room, seen from the exact camera position of the new photo; the result must not look like a 3D render at all.

LOCKED, exactly as in the first image: equirectangular 360 projection (2:1, with its curved lines) between plain grey bars above and below; camera position; walls, ceiling, corners; window and sliding door openings with the same number and position of frames and mullions; kitchen cabinets with the same door divisions, worktop, hob, sink and tap; position and size of the dining table, chairs, two pendant lamps, wall art, floating sideboard, plant, coffee table, sofa and rug; direction of the sunlight and the position and outline of every sun patch on floor, wall and furniture. Left and right edges join seamlessly. No extra furniture, no people, no text.

REFERENCE: the other five images are ordinary (non-panoramic) snapshots of details of this very same room, taken a minute earlier. Use them only as a material and colour sample book: the same materials, colours, furniture designs, plant, styling objects, garden and light must appear. Never copy their framing, viewpoint or layout: the layout of the new photo is the layout of the first image, pixel for pixel, because the camera now stands in a different spot than in the snapshots.

The room, so that it stays identical:
- Walls: clean warm-white painted plaster. Ceiling: smooth, even, bright white paint without stains. Low white skirting.
- Floor: wide matt oiled oak planks, honey brown, varied tone per plank, fine grain, laid in the same direction as in the first image.
- Sofa: heavy olive green wool, two deep seat cushions, soft back cushions, piped seams, slightly lived-in; two crumpled light linen scatter cushions.
- Rug: thick cream hand-woven wool with chunky loops.
- Coffee table: round solid light oak top on a black drum base, with a grey cloth-bound book and a small white ceramic vase.
- Dining table: rectangular solid oak top with perfectly straight edges on black steel legs. Chairs: cognac leather seat and back on a black tubular steel cantilever frame. On the table a shallow off-white ceramic plate and a stoneware mug.
- Two matt black conical pendant lamps with a warm glowing bulb, on thin black cords with a small black ceiling canopy.
- Kitchen: flat matt dark forest-green lacquered fronts, clearly green, with thin shadow gaps; light grey honed stone worktop as one thin flat slab with straight edges; the painted wall runs straight down to the worktop, with no upstand, no backsplash strip and no tiles; flat black glass hob without extractor; black tap; small undermount sink.
- Wall-hung light oak sideboard with a ceramic bowl, a book and two small vases. Above it framed art: one burnt-orange square on off-white paper in a thin black frame.
- Plant: exactly one plant in the whole room, a fiddle-leaf fig with large glossy leaves in a grey speckled ceramic pot, standing only where the first image shows the plant (in the corner beside the sliding door). No second plant anywhere.
- Garden: early summer, weathered red brick garden wall with climbers at the same height as in the first image, lush lawn, shrub border along the wall, young trees, large grey concrete terrace tiles, slightly brighter than the room.
- Light: neutral daylight white balance, crisp warm sun, soft cool skylight, wide dynamic range, deep natural contact shadows under and behind every object, faint reflections in the glass.
Sharp, high detail, natural photographic grain, no CGI smoothness."""

BEGIN = "Edit the first image, a photograph of a room. Keep it identical in framing, perspective, light, colours, sharpness and every object position; change only what is listed. The second image is the design drawing of the same view: it shows which objects exist and their correct shapes, and has priority for shapes only, not for materials or light.\nChanges: "

BEGIN_VB = "Edit the first image, a photograph of a room. Keep it identical in framing, perspective, light, sharpness and the position and size of every object; change only what is listed. The other images are photos of the same room from another spot: they show what the listed furniture really looks like. Copy only the design, material and colour of that furniture from them, never their framing.\nChanges: "

def klassen(p): return (np.asarray(Image.open(os.path.join(HIER, p + '_id.png')).convert('L')).astype(int) + 8) // 16

def naadkolom(k):
    """Kolom waar het minste gebeurt: daar komt de naad van het beeld dat naar Nano Banana gaat."""
    wissels = (k != np.roll(k, 1, 1))[H // 5: H * 9 // 10].sum(0).astype('float32')
    n = W // 30; glad = np.convolve(np.tile(wissels, 3), np.ones(2 * n + 1), 'same')[W: 2 * W]
    return int(np.argmin(glad))

def voorbeelden():
    """Alleen gewone uitsneden van standpunt 1. Een heel panorama als voorbeeld wordt nagetekend, dat ging mis."""
    p1 = lees(os.path.join(HIER, 'p1_nano.jpg'))
    return [perspectief(p1, y, pi, 84, 1024) for y, pi in ((-86, -24), (10, -10), (60, -15), (105, -20), (185, -10))]

if __name__ == '__main__':
    doe, p = sys.argv[1:3]; os.makedirs(BRON, exist_ok=True); k = klassen(p)
    if doe == 'vraag':
        b = lees(os.path.join(HIER, p + '_basis.jpg')).astype(float); kb = cv2.resize(k.astype('uint8'), (b.shape[1], b.shape[0]), interpolation=cv2.INTER_NEAREST)
        wand = np.median(b[kb == KLASSE['wand']], 0); b = np.clip(b * (wand.mean() / wand) ** .9, 0, 255).astype('uint8')  # oranje zweem uit de invoer
        r = naadkolom(k); json.dump(dict(naad=r), open(os.path.join(BRON, p + '.json'), 'w'))
        naam = p + (sys.argv[3] if len(sys.argv) > 3 else '')
        vraag(BRON, naam, PRO, '4K', '16:9', PROMPT, [met_balken(np.roll(b, -(r * b.shape[1] // W), 1))] + voorbeelden())
        ruw = lees(os.path.join(BRON, naam + '_ruw.png')); bewaar(np.roll(zonder_balken(ruw, (W, H)), r, 1), os.path.join(BRON, naam + '_recht.jpg'))
    if doe == 'herstel':  # tour.py herstel <p> <naam> <yaw> <pitch> <fov> "<opdracht>": losse uitsnede laten corrigeren
        naam, (yaw, pitch, fov), tekst = sys.argv[3], map(float, sys.argv[4:7]), sys.argv[7]
        pano = lees(os.path.join(BRON, p + '_recht.jpg')); lijst = json.load(open(os.path.join(BRON, p + '.json')))
        if len(sys.argv) > 8:  # met voorbeeldfoto's van hetzelfde meubel uit een ander standpunt
            beelden = [perspectief(pano, yaw, pitch, fov, 2048)] + [lees(f) for f in sys.argv[8:]]; kop = BEGIN_VB
        else: beelden = [perspectief(x, yaw, pitch, fov, 2048) for x in (pano, lees(os.path.join(HIER, p + '_basis.jpg')))]; kop = BEGIN
        vraag(BRON, f'{p}_h_{naam}', PRO, '2K', '1:1', kop + tekst, beelden)
        lijst.setdefault('herstel', {})[naam] = [yaw, pitch, fov]; json.dump(lijst, open(os.path.join(BRON, p + '.json'), 'w'))

# ---------- gratis nabewerking ----------
lab = lambda a: cv2.cvtColor(np.clip(a, 0, 255).astype('float32') / 255, cv2.COLOR_RGB2LAB)
def groot(p, soort): return cv2.resize(lees(os.path.join(HIER, f'{p}_{soort}.jpg')), (W, H), interpolation=cv2.INTER_CUBIC)

def vaag_binnen(x, m, s, f=4):
    """Vervagen binnen een masker, zonder dat kleur van buiten het masker meedoet (op 1/f schaal)."""
    kl = lambda y: cv2.resize(y, (W // f, H // f), interpolation=cv2.INTER_AREA)
    mm = kl(m); t = vaag(kl(x * m[..., None] if x.ndim == 3 else x * m), s / f); n = vaag(mm, s / f)
    uit = t / np.maximum(n[..., None] if x.ndim == 3 else n, 1e-4)
    return cv2.resize(uit.astype('float32'), (W, H), interpolation=cv2.INTER_LINEAR)

def tabel(p, klasse, bakken=20):
    f = os.path.join(BRON, f'tabel_{p}_{klasse}.json')  # eenmaal uitrekenen, daarna hergebruiken
    if not os.path.exists(f): json.dump([x.tolist() for x in _tabel(p, klasse, bakken)], open(f, 'w'))
    x, med = json.load(open(f)); return np.array(x), np.array(med)

def _tabel(p, klasse, bakken):
    """Per materiaal: welke kleur heeft het Nano Banana-beeld bij welke helderheid in de Blender-basis?"""
    k = klassen(p) == KLASSE[klasse]; B = lab(groot(p, 'basis'))[..., 0][k]; N = lab(lees(os.path.join(BRON, p + '_recht.jpg')))[k]
    rand = np.linspace(0, 100, bakken + 1); mid = (rand[:-1] + rand[1:]) / 2; i = np.clip(np.digitize(B, rand) - 1, 0, bakken - 1)
    ok = [j for j in range(bakken) if (i == j).sum() > 4000]
    med = np.array([np.median(N[i == j], 0) for j in ok])
    return mid[ok], med

def toonfactor(a, c, m, k):
    """Toonverhouding tussen panorama en teruggeplaatste uitsnede langs de rand, naar binnen doorgetrokken; vloer en wand apart."""
    w, h = W // 8, H // 8; kl = lambda x: cv2.resize(x, (w, h), interpolation=cv2.INTER_AREA)
    band = ((m > .01) & (m < .97)).astype('float32'); uit = 0; som = 0
    for groep in (('vloer', 'kleed'), ('wand', 'plafond')):
        kern = cv2.erode(np.isin(k, [KLASSE[n] for n in groep]).astype('float32'), np.ones((15, 15))) * band
        A, C = kl(a * kern[..., None]), kl(c * kern[..., None]); ta = tc = 0
        for i, sig in enumerate((12, 24, 48, 96, 192)):
            e = 1e-3 ** i; ta = ta + vaag(A, sig) * e; tc = tc + vaag(C, sig) * e
        v = cv2.resize(((ta + 1e-12) / (tc + 1e-12)).astype('float32'), (W, H), interpolation=cv2.INTER_CUBIC)
        g = (np.isin(k, [KLASSE[n] for n in groep]) if groep[0] == 'vloer' else ~np.isin(k, [KLASSE['vloer'], KLASSE['kleed']])).astype('float32')
        g = cv2.GaussianBlur(g, (0, 0), 1.5)[..., None]; uit = uit + v * g; som = som + g
    return np.clip(uit / np.maximum(som, 1e-3), .6, 1.5)

def lichter(L, k):
    """Wit plafond en witte wanden wat lichter, zoals op een goed belichte foto. Donkere pixels blijven, dus geen randjes."""
    for naam, mate in (('plafond', .32), ('wand', .16)):
        m = cv2.GaussianBlur((k == KLASSE[naam]).astype('float32'), (0, 0), 2)
        L[..., 0] += m * mate * stap(L[..., 0], 35, 60) * (100 - L[..., 0])
    return L

def afwerk(p, gelijk=(('wand', .7), ('plafond', .7), ('vloer', 1), ('keuken', 1)), bron=None):
    k = klassen(p)
    if p == 'p1':  # standpunt 1 is de maat: alleen lichter maken
        return cv2.cvtColor(lichter(lab(lees(os.path.join(BRON, 'p1_recht.jpg'))), k), cv2.COLOR_LAB2RGB) * 255
    r = json.load(open(os.path.join(BRON, p + '.json')))['naad']; B = lab(groot(p, 'basis'))[..., 0]
    rgb = lees(bron or os.path.join(BRON, p + '_recht.jpg')).astype('float32')
    for naam, (yaw, pitch, fov) in json.load(open(os.path.join(BRON, p + '.json'))).get('herstel', {}).items():
        c, m = terug(lees(next(q for e in ('png', 'jpg') if os.path.exists(q := os.path.join(BRON, f'{p}_h_{naam}_ruw.{e}')))).astype('float32'), yaw, pitch, fov, W, H)
        rgb = rgb * (1 - m) + c * toonfactor(rgb, c, m[..., 0], k) * m
    L = lab(rgb)
    # 1. zelfde materiaal, zelfde kleur als in standpunt 1: grove toon bijsturen via de Blender-basis
    for naam, sterkte in gelijk:
        m = (k == KLASSE[naam]).astype('float32'); kern = cv2.erode(m, np.ones((13, 13)))
        if kern.sum() < 20000: continue
        x, med = tabel('p1', naam); doel = np.stack([np.interp(B, x, med[:, c]) for c in range(3)], -1).astype('float32')
        d = vaag_binnen(doel - L, kern, 110) * cv2.GaussianBlur(m, (0, 0), 2)[..., None]
        L += d * np.float32([sterkte, 1, 1])
    # 2. plafond: vlekkerigheid weg, duidelijke dingen (rozet, schaduwrand) blijven
    m = (k == KLASSE['plafond']).astype('float32'); kern = cv2.erode(m, np.ones((9, 9))); zacht = cv2.GaussianBlur(kern, (0, 0), 3)[..., None]
    glad = vaag_binnen(L, kern, 40, 2); rest = L - glad
    houd = stap(np.abs(vaag(rest[..., 0], 3)), 5, 11)[..., None]
    L = L * (1 - zacht) + (glad + rest * houd) * zacht
    # 3. recht omhoog: alles loopt in één punt samen, dus per ring middelen
    for y in range(H // 5):
        el = 90 - (y + .5) / H * 180; t = float(stap(np.array(el), 62, 84))
        if t > 0: L[y] = L[y] * (1 - t) + L[y].mean(0) * t
    L = lichter(L, k)
    # 4. naad gladstrijken
    L = np.roll(L, -r, 1)
    for b, s in ((600, 25), (24, 2)):
        d = (L[:, :4].mean(1) - L[:, -4:].mean(1)) / 2; d = cv2.GaussianBlur(d[:, None], (0, 0), sigmaX=.1, sigmaY=s); t = (1 - stap(np.arange(b), 0, b))[None, :, None].astype('float32')
        L[:, :b] -= d * t; L[:, -b:] += (d * t)[:, ::-1]
    return cv2.cvtColor(np.roll(L, r, 1).astype('float32'), cv2.COLOR_LAB2RGB) * 255

if __name__ == '__main__' and sys.argv[1] == 'afwerk':
    bewaar(afwerk(sys.argv[2]), os.path.join(HIER, sys.argv[2] + '_nano.jpg'))
