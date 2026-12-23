"""Losse uitsneden laten herstellen en terugplaatsen.
python3 herstel.py vraag <werkmap> <panorama> <keuken|tafel>   (betaald)
python3 herstel.py plaats <werkmap> <panorama> <uitvoer.jpg>   (gratis, inclusief kleur, kunstwerk en plafond)"""
import sys, os, numpy as np, cv2
from nano_banana import *
from afwerken_hulp import vaag, stap

KIJK = {'keuken': (185, -10, 84, PRO, '2K'), 'tafel': (-86, -24, 84, FLASH, '2K')}
BEGIN = "Edit the first image, a photograph of a room. Keep it identical in framing, perspective, light, sharpness and every object position; change only what is listed. The second image is the design drawing of the same view: it shows the correct shapes and has priority for shapes only, not for materials or light.\n"
OPDRACHT = {
 'keuken': BEGIN + "Changes: 1. Remove the stone upstand strip behind the worktop completely; plain white wall runs down to the worktop. 2. The worktop is one continuous slab of honed light stone with straight unbroken edges. 3. The hob is a plain flat black glass rectangle, no round extractor. 4. All cabinet fronts, upper and lower, are matt dark forest green lacquer, clearly green, evenly coloured, with the same door joints as the design drawing. 5. Remove the vertical tone patches on the wall and ceiling so the paint is even.",
 'tafel': BEGIN + "Changes: 1. The dining table top is a crisp rectangle with perfectly straight edges as in the design drawing, no wavy live edge, in the same solid oak. Everything else stays exactly the same: leather chairs, mug, plate, lamps, window, garden, floor and shadows."}

def terug(crop, yaw, pitch, fov, W, H):
    """Uitsnede naar panorama, met een masker dat naar de randen zacht uitloopt."""
    lon = ((np.arange(W) + .5) / W - .5) * 2 * np.pi - np.radians(yaw); lat = (.5 - (np.arange(H) + .5) / H) * np.pi
    lon, lat = np.meshgrid(lon, lat); X, Y, Z = np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)
    c, n = np.cos(np.radians(pitch)), np.sin(np.radians(pitch)); y, z = Y * c - Z * n, Z * c + Y * n
    k = np.tan(np.radians(fov) / 2); z = np.where(z > .05, z, np.nan); u, v = X / z / k, -y / z / k
    m = 1 - stap(np.nan_to_num(np.maximum(abs(u), abs(v)), nan=9), .84, .97)
    s = crop.shape[0]; f = lambda t: np.nan_to_num((t + 1) / 2 * s - .5, nan=-9).astype('float32')
    return cv2.remap(crop, f(u), f(v), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), m[..., None].astype('float32')

# lijn tussen wand en vloer (beeldbreedte 2576), voor een aparte tooncorrectie van beide
VLOERLIJN = np.array([(0, 922), (225, 820), (330, 837), (470, 838), (600, 830), (730, 818), (876, 843), (1000, 855), (1125, 858), (1424, 788), (1840, 800), (2282, 893), (2425, 896), (2448, 943), (2576, 922)])

def toonfactor(a, c, m):
    """Verhouding in toon langs de rand van de uitsnede, vloeiend naar binnen doorgetrokken; vloer en wand apart."""
    H, W = m.shape; w, h = W // 8, H // 8; kl = lambda x: cv2.resize(x, (w, h), interpolation=cv2.INTER_AREA)
    lijn = np.interp(np.arange(W) * 2576 / W, *VLOERLIJN.T) * W / 2576; af = np.arange(H)[:, None] - lijn[None]
    vloer = (af > 0).astype('float32'); band = ((m > .01) & (m < .97)).astype('float32'); uit = 0
    for klasse, ver in ((vloer, af > 14), (1 - vloer, af < -26)):
        G = kl(band * ver); A, C = kl(a * (band * ver)[..., None]), kl(c * (band * ver)[..., None]); ta = tc = 0
        for k, sig in enumerate((12, 24, 48, 96)):
            e = 1e-3 ** k; ta = ta + vaag(A, sig) * e; tc = tc + vaag(C, sig) * e
        v = (ta + 1e-12) / (tc + 1e-12)
        uit = uit + cv2.resize(v.astype('float32'), (W, H), interpolation=cv2.INTER_CUBIC) * cv2.GaussianBlur(klasse, (0, 0), 1.5)[..., None]
    return np.clip(uit, .5, 1.6)

if __name__ == '__main__':
    doe, map_, pano = sys.argv[1:4]; a = lees(pano); H, W = a.shape[:2]
    if doe == 'vraag':
        n = sys.argv[4]; y, p, f, model, maat = KIJK[n]
        vraag(map_, 'h_' + n, model, maat, '1:1', OPDRACHT[n], [perspectief(x, y, p, f, 2048) for x in (a, lees(BASIS))]); sys.exit()
    a = a.astype('float32')
    for n, (y, p, f, *_) in KIJK.items():
        q = next(p2 for e in ('png', 'jpg') if os.path.exists(p2 := os.path.join(map_, f'h_{n}_ruw.{e}')))
        c, m = terug(lees(q).astype('float32'), y, p, f, W, H)
        a = a * (1 - m) + c * toonfactor(a, c, m[..., 0]) * m
    L = cv2.cvtColor(np.clip(a, 0, 255) / 255, cv2.COLOR_RGB2LAB); B = cv2.cvtColor(cv2.resize(lees(BASIS), (W, H)).astype("float32") / 255, cv2.COLOR_RGB2LAB)
    # oranje vlak in het kunstwerk
    k = np.zeros((H, W), 'float32'); cv2.fillPoly(k, [np.int32(np.array([(1620.5, 639), (1659.5, 639.5), (1659.5, 679.5), (1620.5, 679.5)]) * W / 2576)], 1.); k = cv2.GaussianBlur(k, (0, 0), 1.2)
    v = k > .9; 
    for i in range(3): L[..., i] += k * (np.median(B[..., i][v]) - np.median(L[..., i][v]))
    # plafond: rustiger, witter; recht omhoog helemaal glad
    h = 90 - (np.arange(H) + .5) / H * 180; m = stap(h, 38, 52)[:, None]
    x = np.arange(W) * 2576 / W; m = np.maximum(m, stap(h, 30, 38)[:, None] * (1 - stap(np.minimum(x, 2576 - x), 330, 520))[None])  # boven de keuken eerder
    for i in range(3):
        s = vaag(L[..., i], 45); boven = stap(h, 55, 80)[:, None]; s = s * (1 - boven) + s[: H // 10].mean() * boven; L[..., i] = L[..., i] * (1 - m) + s * m
    wit = stap(h, 14, 40)[:, None] * stap(vaag(L[..., 0], 110), 30, 62); L[..., 0] += 9 * wit; L[..., 1] *= 1 - .5 * wit; L[..., 2] *= 1 - .4 * wit
    ruis = np.random.default_rng(1).normal(0, .35, (H, W)).astype('float32'); L[..., 0] += ruis * m
    L[..., 1] -= 1.5 * stap(L[..., 0], 40, 70) * (1 - wit)  # roze zweem in lichte vlakken
    # naad ligt op de lege wand: daarheen draaien, gladstrijken, terugdraaien
    r = W * 340 // 2576; L = np.roll(L, -r, 1)
    for b, s in ((600, 25), (24, 2)):
        d = (L[:, :4].mean(1) - L[:, -4:].mean(1)) / 2; d = cv2.GaussianBlur(d[:, None], (0, 0), sigmaX=.1, sigmaY=s); t = (1 - stap(np.arange(b), 0, b))[None, :, None].astype('float32')
        L[:, :b] -= d * t; L[:, -b:] += (d * t)[:, ::-1]
    bewaar(cv2.cvtColor(np.roll(L, r, 1).astype('float32'), cv2.COLOR_LAB2RGB) * 255, sys.argv[4])
