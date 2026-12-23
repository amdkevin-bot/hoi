"""Gratis nabewerking: python3 afwerken.py <ruw beeld van Nano Banana> <uitvoer.jpg>
Snijdt terug naar 2:1, legt de kleurtoon van de Blender-basis terug (binnen), maakt plafond boven en naad glad."""
import sys, numpy as np, cv2
from nano_banana import BASIS, lees, bewaar, zonder_balken

def rand(a, n): return cv2.copyMakeBorder(cv2.copyMakeBorder(a, 0, 0, n, n, cv2.BORDER_WRAP), n, n, 0, 0, cv2.BORDER_REPLICATE)
def vaag(a, s):
    n = int(s * 3) + 1; return cv2.GaussianBlur(rand(a, n), (0, 0), s)[n:-n, n:-n]
def geleid(I, p, r, eps):
    """Gladmaken met behoud van randen; de randen komen uit I (de basis)."""
    n = 2 * r + 2; I, p = rand(I, n), rand(p, n); f = lambda x: cv2.blur(x, (2 * r + 1, 2 * r + 1))
    mi, mp = f(I), f(p); a = (f(I * p) - mi * mp) / (f(I * I) - mi * mi + eps); b = mp - a * mi
    return (f(a) * I + f(b))[n:-n, n:-n]
def stap(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

W, H = 5504, 2752
lab = lambda a: cv2.cvtColor(a.astype('float32') / 255, cv2.COLOR_RGB2LAB)
beeld = zonder_balken(lees(sys.argv[1]), (W, H)); basis = cv2.resize(lees(BASIS), (W, H), interpolation=cv2.INTER_CUBIC)
A, B = lab(beeld), lab(basis)
# glas (tuin): eigen kleur houden; vlakken van raam en schuifpui in delen van de beeldbreedte/-hoogte
buiten = np.zeros((H, W), 'float32')
for vlak in ([(784, 556), (1004, 534), (1004, 740), (784, 716)], [(1130, 536), (1250, 545), (1350, 557), (1424, 572), (1424, 786), (1350, 806), (1250, 830), (1130, 848)]):
    cv2.fillPoly(buiten, [np.int32(np.array(vlak) / [2576, 1288] * [W, H])], 1.)
buiten = vaag(buiten, 3)
for k in (1, 2):
    d = geleid(B[..., 0] / 100, B[..., k] - A[..., k], 16, 2e-4); A[..., k] += d * (1 - buiten)
# recht omhoog: egaal plafond uit de basis, met de helderheid van het nieuwe beeld
hoogte = 90 - (np.arange(H) + .5) / H * 180; m = stap(hoogte, 38, 60)[:, None]
dL = vaag(A[..., 0] - B[..., 0], 60); dL = dL * (1 - stap(hoogte, 50, 80)[:, None]) + dL[: H // 6].mean() * stap(hoogte, 50, 80)[:, None]
A[..., 0] = A[..., 0] * (1 - m) + (vaag(B[..., 0], 6) + dL) * m
for k in (1, 2): A[..., k] = A[..., k] * (1 - m) + vaag(B[..., k], 6) * m
# naad: verschil per hoogte over een brede strook uitsmeren, fijn verschil over een smalle
for n, s in ((500, 25), (24, 2)):
    d = (A[:, :4].mean(1) - A[:, -4:].mean(1)) / 2; d = cv2.GaussianBlur(d[:, None], (0, 0), sigmaX=.1, sigmaY=s)
    f = (1 - stap(np.arange(n), 0, n))[None, :, None]; A[:, :n] -= d * f; A[:, -n:] += (d * f)[:, ::-1]
bewaar(cv2.cvtColor(A.astype('float32'), cv2.COLOR_LAB2RGB) * 255, sys.argv[2])
