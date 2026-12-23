"""python3 maak_tour.py <uitvoermap>: zet de tour klaar (index.html + beelden van 4096 breed)."""
import json, os, sys
from PIL import Image
HIER = os.path.dirname(os.path.abspath(__file__))
PLEKKEN = [('p1', 'midden', 'Midden', 3.95, 2.75), ('p2', 'keuken', 'Keuken', 5.6, 3.4), ('p3', 'schuifpui', 'Schuifpui', 2.6, 1.1), ('p4', 'zithoek', 'Zithoek', 1.2, 2.7)]
uit = sys.argv[1]; os.makedirs(uit, exist_ok=True); lijst = []
for p, id_, naam, x, y in PLEKKEN:
    if not os.path.exists(os.path.join(HIER, f'{p}_nano.jpg')): continue  # nog geen Nano Banana-beeld: standpunt overslaan
    for soort, bron in (('blender', f'{p}_basis.jpg'), ('nano', f'{p}_nano.jpg')):
        im = Image.open(os.path.join(HIER, bron)).convert('RGB')
        if im.width != 4096: im = im.resize((4096, 2048), Image.LANCZOS)
        im.save(os.path.join(uit, f'{id_}_{soort}.jpg'), quality=88, subsampling=0)
    lijst.append(dict(id=id_, naam=naam, x=x, y=y, blender=f'{id_}_blender.jpg', nano=f'{id_}_nano.jpg'))
h = open(os.path.join(HIER, 'tour_sjabloon.html')).read()
assert h.count('@@PLEKKEN@@') == 1
open(os.path.join(uit, 'index.html'), 'w').write(h.replace('@@PLEKKEN@@', json.dumps(lijst, ensure_ascii=False)))
