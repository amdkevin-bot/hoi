"""Gedeelde hulpfuncties voor afwerken.py en herstel.py."""
import numpy as np, cv2

def rand(a, n): return cv2.copyMakeBorder(cv2.copyMakeBorder(a, 0, 0, n, n, cv2.BORDER_WRAP), n, n, 0, 0, cv2.BORDER_REPLICATE)
def vaag(a, s):
    n = int(s * 3) + 1; return cv2.GaussianBlur(rand(a, n), (0, 0), s)[n:-n, n:-n]
def geleid(I, p, r, eps):
    """Gladmaken met behoud van randen; de randen komen uit I (de basis)."""
    n = 2 * r + 2; I, p = rand(I, n), rand(p, n); f = lambda x: cv2.blur(x, (2 * r + 1, 2 * r + 1))
    mi, mp = f(I), f(p); a = (f(I * p) - mi * mp) / (f(I * I) - mi * mi + eps); b = mp - a * mi
    return (f(a) * I + f(b))[n:-n, n:-n]
def stap(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
