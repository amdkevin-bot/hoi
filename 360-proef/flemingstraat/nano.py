"""python3 nano.py vraag <standpunt> [achtervoegsel] [voorbeeld-standpunt]   betaald (4K)
python3 nano.py herstel <standpunt> <naam> <yaw> <pitch> <fov> "<opdracht>" [voorbeeldfoto's]   betaald (2K)
python3 nano.py afwerk <standpunt>   gratis: uitsneden terugplaatsen, lucht en naad glad
Kostenrem via MAX_USD, geldt voor de map tour/bron."""
import sys, os, json; H_ = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(H_), os.path.join(os.path.dirname(H_), 'tour')]
from nano_banana import *
from afwerken_hulp import vaag, stap
from herstel import terug
from tour import naadkolom, BEGIN, BEGIN_VB
T = os.path.join(H_, 'tour'); BRON = os.path.join(T, 'bron'); W, H = 5504, 2752
PROMPT = """Edit the first image into a real photograph, as shot by a top architectural photographer with a full-frame 360 camera for a Dutch architecture magazine. The first image is only a crude 3D model; the result must not look like a 3D render at all.

LOCKED, exactly as in the first image, pixel for pixel: equirectangular 360 projection (2:1, with its curved lines) between plain grey bars above and below; camera position; outline, size and position of every building; every window, door, frame division, lintel, balcony, dormer, white window surround, roof edge, gutter and downpipe of the pale-brick new buildings; roof shapes; course of paths, kerbs, hedges, flower beds, swale and lawns; position and size of every tree, car, person, bench, lamp post; direction of the sun and every shadow edge. Left and right edges join seamlessly. Add no buildings, cars, people, signs or text; remove none.

MATERIALS AND LIFE (change these boldly):
@@NIEUW@@
- Existing neighbouring houses: ordinary Dutch post-war houses in red-brown brick with white window frames, net curtains, tiled roofs, slightly weathered; low garage row with plain garage doors.
@@GROND@@
- Distance: the surroundings are exactly those of the first image. Low plain walls are one-storey garages and sheds and stay exactly that low. Never replace them by houses or apartment blocks, never add storeys, and leave open sky where the first image has open sky.
- Planting: lush real lawn with uneven blades and daisies, clipped beech and privet hedges, perennial borders with lavender, salvia, echinacea and grasses in bloom, a shallow planted rainwater swale with reeds, irises and a little water, real field maple, birch and pear trees with natural crowns and bark.
- The simple mannequin figures become real, ordinary, anonymous Dutch people of the same size, pose, place and clothing colours, casually walking or standing, naturally lit, seen in passing.
- The simple block cars become real, ordinary European family cars of the same size, place, direction and colour, unreadable blank number plates.
- Light: warm clear early-summer evening, low golden sun, long soft shadows, wide dynamic range, rich blue sky with thin high cirrus clouds, deep contact shadows, faint haze in the distance.
Sharp, high detail, natural photographic grain, no CGI smoothness, no painterly look."""
STEEN = "hand-moulded pale sand-beige brick (light, slightly yellow, not orange), clearly visible individual bricks with subtle tone variation and fine light recessed mortar joints, dark anthracite aluminium frames with real glass that reflects sky and trees and shows curtains and rooms faintly, flat dark anthracite roof tiles, light zinc gutters and downpipes"
RIJ = f"- The row of new terraced houses with flat-topped dormers: {STEEN}. All six houses are identical in detail. The pale brick runs on uninterrupted directly above every window and door. The dormer windows sit in a slim flat WHITE surround frame, about 12 cm wide, exactly as thin as in the first image. Only the low plinth at the ground is red-brown brick. Doors are flat, dark anthracite with one narrow vertical window. No balconies or glass balustrades on these houses."
APP_VER = " The larger building with balconies in the distance is new too: the same pale sand-beige brick, never red."
APP = f"- The new two-storey apartment building with a pitched roof: {STEEN}, a band of upright red-brown bricks above its windows exactly where the first image shows it, balconies with clear glass balustrades and a thin rail at the rear, a flat canopy and wall lamps at the street entrance."
SPLIT = "compacted pale golden crushed stone with fine grit"
ZICHT = {  # per standpunt: wat er te zien is, wat er onder de camera ligt, en waar de naad komt (kolom van 2576)
 'tuin': (RIJ + APP_VER, f"- Ground: the winding garden path and the seating area are {SPLIT}, from edge to edge. The whole bottom of the image, directly below the camera, is this same crushed stone. Only the short paths to the front doors are grey concrete tiles.", 1870),
 'hof': (APP + "\n" + RIJ, f"- Ground: the cross path between the two buildings and the path beside the apartment building are plain grey concrete tiles, the winding garden path is {SPLIT}. The ground directly below the camera is this crushed stone. The paths join each other directly: the thin leftover slivers of grass between them become path. The lane behind the hedge is dark grey concrete paving bricks. The long low wall along that lane is a row of one-storey garages with plain light-grey doors.", 1560),
 'straat': (APP, "- Ground: the street is weathered grey concrete paving bricks with worn joints and a little moss, also directly below the camera; pavements are grey concrete tiles with concrete kerbs; the two parking bays in front of the building are red-brown clinkers.", None),
 'hoek': (f"- There is exactly ONE new building: the two-storey building left of the narrow lane. Its street front AND its whole side gable along the lane are the same {STEEN}, a band of upright red-brown bricks above its windows, a flat canopy at the street entrance. The side gable is one even pale sand-beige wall, never red or brown. This building has no railings, balustrades or balconies on these sides: all windows are plain anthracite frames with a horizontal bar near the top.\n- ALL other houses, also the row across the street, are existing post-war houses in red-brown brick with simple flush white window frames, without any projecting surrounds.", "- Ground: pavements are grey concrete tiles, also directly below the camera; the street and the lane are weathered grey concrete paving bricks; the parking area with the parked cars is dark grey concrete paving bricks; only the two parking bays in front of the new building are red-brown clinkers. The thin green strip on the pavement becomes a plain concrete kerb line.", 1300),
 'parkeren': (f"- There is exactly ONE new building here: the end of the terraced row at the left, with its whole gable wall and the flat-topped dormers: {STEEN}. The gable is one even pale sand-beige wall with a red-brown plinth and one window with a slim flat white surround. No railings or balconies.\n- ALL other buildings are existing: small post-war houses, sheds and one-storey garages in red-brown brick, standing firmly on the ground, with hedges, fences and planting around their gardens. The long low wall at the right, beyond the lane, is a row of one-storey garages with plain light-grey doors.", f"- Ground: the yard is {SPLIT}, everywhere up to the parking bays, also directly below the camera, and it runs on into the winding garden path without any grass in between. The parking bays are red-brown clinkers, separated by flush light-grey concrete lines. The lane at the right is dark grey concrete paving bricks.", 1290),
 'balkon': (f"- The camera stands on a first-floor balcony of the new apartment building. That building is directly behind and beside the camera: {STEEN}, a band of upright red-brown bricks above its windows. The balcony has a clear glass balustrade with one slim anthracite handrail on top, exactly where the first image shows it.\n- The second new building is the terraced row in the garden, seen from its end gable: the same pale sand-beige brick, one plain gable wall with nothing but sky beside and above it (no dormers visible), and in front of it a low flat-roofed storage block in the same brick with a grey bitumen roof, a red-brown brick plinth and four flat closed anthracite storage doors without glass.\n- ALL other buildings are existing: post-war houses, sheds and one-storey garages in red-brown brick with tiled or flat roofs and green gardens.", f"- Ground: the balcony floor directly below the camera is smooth light-grey concrete. Everything seen through the glass balustrade (hedges, lawns, the grey tiled cross path, people, tree) stays exactly as in the first image; add nothing there. Down in the garden: lawns with clipped hedges, a cross path of grey concrete tiles and, at the right, a winding path of {SPLIT}.", None)}
VB = """

REFERENCE: the other images are ordinary snapshots of the same place on the same evening from another spot. Use them only as a sample book: identical brick, frames, roof tiles, paving, path, planting, light and sky must appear. Never copy their framing or layout: the layout is that of the first image."""
KIJK = {'tuin': [(-85, -5), (-150, -5), (-20, -5), (60, -10), (150, -5)]}
def klassen(p): return np.round(np.asarray(Image.open(os.path.join(T, p + '_id.png')).convert('L')) / 3).astype(int)
def uitsneden(v): a = lees(os.path.join(T, v + '_nano.jpg')); return [perspectief(a, y, q, 84, 1024) for y, q in KIJK.get(v, [(-90, -5), (0, -5), (90, -5), (180, -5)])]
if __name__ == '__main__':
    doe, p = sys.argv[1:3]; os.makedirs(BRON, exist_ok=True); jf = os.path.join(BRON, p + '.json')
    if doe == 'vraag':
        naam = p + (sys.argv[3] if len(sys.argv) > 3 else ''); b = lees(os.path.join(T, p + '_basis.jpg')); nieuw, grond, r = ZICHT[p]; r = r * W // 2576 if r else naadkolom(klassen(p)); json.dump(dict(naad=r), open(jf, 'w'))
        beelden, t = [met_balken(np.roll(b, -(r * b.shape[1] // W), 1))], PROMPT.replace('@@NIEUW@@', nieuw).replace('@@GROND@@', grond)
        for v in sys.argv[4:]: beelden += uitsneden(v)
        if len(beelden) > 1: t += VB
        vraag(BRON, naam, PRO, '4K', '16:9', t, beelden); ruw = lees(os.path.join(BRON, naam + '_ruw.png')); bewaar(np.roll(zonder_balken(ruw, (W, H)), r, 1), os.path.join(BRON, naam + '_recht.jpg'))
    elif doe == 'herstel':
        naam, (yaw, pitch, fov), tekst = sys.argv[3], map(float, sys.argv[4:7]), sys.argv[7]; nf = os.path.join(T, p + '_nano.jpg'); a = lees(nf if os.environ.get('OP_NANO') else os.path.join(BRON, p + '_recht.jpg')); extra = [lees(f) for f in sys.argv[8:]]
        beelden = [perspectief(a, yaw, pitch, fov, 2048)] + (extra or [perspectief(lees(os.path.join(T, p + '_basis.jpg')), yaw, pitch, fov, 2048)])
        vraag(BRON, f'{p}_h_{naam}', PRO, '2K', '1:1', (BEGIN_VB if extra else BEGIN) + tekst, beelden); d = json.load(open(jf)); d.setdefault('herstel', {})[naam] = [yaw, pitch, fov]; json.dump(d, open(jf, 'w'))
    else:
        d = json.load(open(jf)); r = d['naad']; a = lees(os.path.join(BRON, p + '_recht.jpg')).astype('float32'); k = klassen(p); lucht = (k == 0).astype('float32')
        for naam, (yaw, pitch, fov) in d.get('herstel', {}).items():
            q = next(f for e in ('png', 'jpg') if os.path.exists(f := os.path.join(BRON, f'{p}_h_{naam}_ruw.{e}'))); c, m = terug(lees(q).astype('float32'), yaw, pitch, fov, W, H)
            band = ((m[..., 0] > .02) & (m[..., 0] < .97)).astype('float32')[..., None]; f = lambda x: cv2.resize(vaag(cv2.resize(x, (W // 8, H // 8), interpolation=cv2.INTER_AREA), 40), (W, H)); zl = cv2.resize(cv2.GaussianBlur(cv2.resize(m[..., 0], (W // 8, H // 8)), (0, 0), 14), (W, H)); zl = np.clip((zl - .5) * 2, 0, 1); lk = cv2.GaussianBlur(cv2.erode(lucht, np.ones((9, 9))), (0, 0), 4) * bool(d.get('zachte_lucht')); m = (m[..., 0] * (1 - lk) + np.minimum(zl, m[..., 0]) * lk)[..., None]
            a = a * (1 - m) + c * np.clip((f(a * band) + 1e-3) / (f(c * band) + 1e-3), .75, 1.3) * m
        for y0, y1, h0, h1 in d.get('grijs', []):  # dun grasstrookje uit het model wordt een betonnen opsluitband
            ids = json.load(open(os.path.join(T, p + '_id.png.json'))); vak = np.zeros((H, W), 'float32'); vak[int((.5 - h1 / 180) * H):int((.5 - h0 / 180) * H), int((.5 + y0 / 360) * W):int((.5 + y1 / 360) * W)] = 1
            gm = cv2.dilate((k == ids['gras']).astype('float32') * vak, np.ones((9, 9))); gm = cv2.GaussianBlur(gm, (0, 0), 2)[..., None]; g = a.mean(-1, keepdims=True) * np.float32([1.32, 1.24, 1.16]); a = a * (1 - gm) + g * gm
        for y0, y1, h0, h1 in d.get('kozijnen', []):  # raamverdeling exact uit het model: kozijnkleur waar de materiaalkaart kozijn aangeeft
            ids = json.load(open(os.path.join(T, p + '_id.png.json'))); km = np.isin(k, [ids[n] for n in ids if 'RAL7016' in n or 'Kozijn' in n and 'buur' not in n]); vak = np.zeros((H, W), bool)
            vak[int((.5 - h1 / 180) * H):int((.5 - h0 / 180) * H), int((.5 + y0 / 360) * W):int((.5 + y1 / 360) * W)] = True
            km = cv2.GaussianBlur((km & vak).astype('float32'), (0, 0), 1.2)[..., None]; a = a * (1 - km) + np.float32([50, 51, 54]) * km
        L = cv2.cvtColor(np.clip(a, 0, 255) / 255, cv2.COLOR_RGB2LAB)
        for y in range(H // 6):  # recht omhoog: ringen in elkaar laten overlopen
            t = float(stap(np.array(90 - (y + .5) / H * 180), 66, 86)); L[y] = L[y] * (1 - t) + L[y].mean(0) * t
        L = np.roll(L, -r, 1)
        for b, s in ((700, 25), (24, 2)):
            e = (L[:, :4].mean(1) - L[:, -4:].mean(1)) / 2; e = cv2.GaussianBlur(e[:, None], (0, 0), sigmaX=.1, sigmaY=s); t = (1 - stap(np.arange(b), 0, b))[None, :, None].astype('float32'); L[:, :b] -= e * t; L[:, -b:] += (e * t)[:, ::-1]
        bewaar(cv2.cvtColor(np.roll(L, r, 1).astype('float32'), cv2.COLOR_LAB2RGB) * 255, os.path.join(T, p + '_nano.jpg'))
