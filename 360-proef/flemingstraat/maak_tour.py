"""python3 maak_tour.py <uitvoermap>: tour van Flemingstraat, met situatie als kaart (straat links, zoals de situatietekening)."""
import json, os, sys, re
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(H, 'tour'); uit = sys.argv[1]; os.makedirs(uit, exist_ok=True)
P = [('straat', 'Straat', 10.4, -9.2, 1.65, 0), ('hoek', 'Hoek', 18.4, -2.4, 1.65, -.75), ('hof', 'Hof', 15.9, 16.7, 1.65, -.6), ('tuin', 'Tuin', 12, 33, 1.65, -.45), ('parkeren', 'Parkeren', 11.5, 56.3, 1.65, 3.35), ('balkon', 'Balkon', 4.72, 12.15, 4.58, .35)]
ROUTE = dict(straat=['hoek'], hoek=['straat', 'hof'], hof=['hoek', 'tuin', 'balkon'], tuin=['hof', 'parkeren'], parkeren=['tuin'], balkon=['hof'])  # pijlen in beeld
lijst = []
for id_, naam, x, y, z, kijk in P:
    if not os.path.exists(f'{T}/{id_}_nano.jpg'): continue
    for s, f in (('model', 'basis'), ('impressie', 'nano')):
        im = Image.open(f'{T}/{id_}_{f}.jpg').convert('RGB'); im = im if im.width == 4096 else im.resize((4096, 2048), Image.LANCZOS); im.save(f'{uit}/{id_}_{s}.jpg', quality=86)
    lijst.append(dict(id=id_, naam=naam, x=x, y=y, z=z, kijk=kijk, naar=ROUTE[id_], blender=f'{id_}_model.jpg', nano=f'{id_}_impressie.jpg'))
h = open(os.path.join(os.path.dirname(H), 'tour', 'tour_sjabloon.html')).read()
def ruil(a, b):
    global h
    assert h.count(a) == 1, (h.count(a), a[:60]); h = h.replace(a, b)
ruil('@@PLEKKEN@@', json.dumps(lijst, ensure_ascii=False)); ruil('<title>360-tour testkamer</title>', '<title>360-tour Flemingstraat</title>')
h = re.sub(r'<meta name="claude:search" content="[^"]*">', '<meta name="claude:search" content="Interactieve 360-graden tour buiten door het woningbouwplan Flemingstraat in Hoogerheide: straat, hof, tuin met wadi, parkeren en balkon. Een situatiekaart toont waar je staat en waarheen je kijkt; klik op een pijl of stip om te lopen en wissel tussen het model en de sfeerimpressie. Virtuele rondleiding, panorama-viewer.">', h)
ruil('<button id="b0" aria-pressed="false">Blender</button><button id="b1" aria-pressed="true">Met Nano Banana</button>', '<button id="b0" aria-pressed="false">Model</button><button id="b1" aria-pressed="true">Impressie</button>')
ruil('aria-label="360-gradenbeeld van een testkamer met zithoek, eettafel en keuken"', 'aria-label="360-gradenbeeld van het plan Flemingstraat"'); ruil('360-gradenbeeld van de testkamer, standpunt', '360-gradenbeeld van Flemingstraat, standpunt')
ruil('VOORUIT = -120 * Math.PI / 180', 'VOORUIT = 90 * Math.PI / 180')
ruil('${-Math.atan((OOGHOOGTE - PIJLHOOGTE) / Math.hypot(dx, dy))}', '${Math.atan((q.z - OOGHOOGTE + PIJLHOOGTE - p.z) / Math.hypot(dx, dy))}')
# kaart: X = y (straat links), Y = x (west onder)
i, j = h.index('<!-- Plattegrond van de testkamer'), h.index('</svg></div></aside>'); r = lambda x0, x1, y0, y1, k, e='': f'<rect class="{k}" x="{y0}" y="{x0}" width="{round(y1-y0,2)}" height="{round(x1-x0,2)}"{e}/>'
h = h[:i] + '<!-- Situatie Flemingstraat in meters: straat links, west onder. Naar de situatietekening van ARCHIKON (26.141). -->\n<svg viewBox="-13 -5 79 26" aria-hidden="true">\n' + r(-5, 21, -11.8, -6.6, 'weg') + r(-2.1, 17.25, -3, 64.5, 'groen') + r(-2.8, 17.3, 54, 59.6, 'pad') + r(-2.8, 17.3, 59.7, 64.5, 'vak') + r(3.6, 14.5, -6.5, -4.6, 'vak') + r(-2, 15.2, 15.7, 17, 'pad') + r(15.6, 17.2, -3, 15.7, 'pad') + \
  '<path class="slinger" d="M14.8 16.4C20 15.6 25 12 32 11.8S46 12.6 54 13.3"/><ellipse class="wadi" cx="33.4" cy="15.3" rx="7.6" ry="1.4"/>' + r(0, 15.62, 0, 11.17, 'huis') + r(1.8, 8.8, 17, 52.6, 'huis') + ''.join(r(-.3, 1.8, a, b, 'huis') for a, b in ((22.3, 28.5), (33, 39.5), (43.8, 50.2))) + \
  '<path id="kijk" d=""/>\n' + h[j:]
ruil('#kijk{fill:rgba(255,180,92,.55)}', '#kijk{fill:rgba(255,180,92,.6)}\n#kaart .weg{fill:#77736d}#kaart .groen{fill:#56743c}#kaart .pad{fill:#d3bd92}#kaart .vak{fill:#96594a}#kaart .wadi{fill:#8fb8cc}#kaart .huis{fill:#ece4cf;stroke:#1b1a18;stroke-width:.35}#kaart .slinger{fill:none;stroke:#d3bd92;stroke-width:2}')
i = h.index("  const hier = PLEKKEN[nu]"); j = h.index("  // pijlen naar de andere standpunten op hun plek")
h = h[:i] + "  const hier = PLEKKEN[nu], half = Math.atan(sx), punt = a => `${hier.y + 11 * Math.sin(VOORUIT - a)} ${hier.x + 11 * Math.cos(VOORUIT - a)}`;\n  kijk.setAttribute('d', `M${hier.y} ${hier.x}L${punt(yaw - half)}A11 11 0 0 1 ${punt(yaw + half)}Z`);\n" + h[j:]
ruil('left:${(p.x + .35) / 7.7 * 100}%;top:${(5 - p.y + .35) / 6.3 * 100}%', 'left:${(p.y + 13) / 79 * 100}%;top:${(p.x + 5) / 26 * 100}%')
ruil('  kiesVersie(versie);\n}', '  if (eerste) { eerste = false; yaw = p.kijk; pitch = -.06 }  // begin met een mooie blik op het plan\n  kiesVersie(versie);\n}'); ruil('versie = 1, bezig = 0;', 'versie = 1, bezig = 0, eerste = true;')
h = h.replace('width:216px;padding:8px', 'width:300px;padding:6px').replace('width:176px;padding:6px', 'width:260px;padding:6px').replace('#kaart{width:150px}', '#kaart{width:230px}')
ruil('@media(max-width:900px){#kaart', '@media(max-width:1200px){#kaart'); ruil("if (j === i) return '';", "if (!p.naar.includes(q.id)) return '';")
ruil('if (b) ga(+b.dataset.naar) });', 'if (!b) return; const i = +b.dataset.naar; if (el !== pijlen && i !== nu) { yaw = PLEKKEN[i].kijk; pitch = -.06 } ga(i) });')
ruil('fov = 1.35', 'fov = 1.55'); open(os.path.join(uit, 'index.html'), 'w').write(h); print([p['id'] for p in lijst])
