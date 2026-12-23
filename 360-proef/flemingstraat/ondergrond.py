"""python3 ondergrond.py <x_rd> <y_rd> <straal_m> <map>: actuele BGT-vlakken en luchtfoto van PDOK (gratis, open data)."""
import sys, json, os, urllib.request, urllib.parse
X, Y, R = map(float, sys.argv[1:4]); map_ = sys.argv[4]; os.makedirs(map_, exist_ok=True)
RD = 'http://www.opengis.net/def/crs/EPSG/0/28992'; bb = f'{X-R},{Y-R},{X+R},{Y+R}'
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'tour-script'}), timeout=60).read()
uit = {}
cols = [c['id'] for c in json.loads(get('https://api.pdok.nl/lv/bgt/ogc/v1/collections?f=json'))['collections']]
for c in cols:
    if not any(c.startswith(p) for p in ('wegdeel', 'begroeidterreindeel', 'onbegroeidterreindeel', 'ondersteunendwegdeel', 'vegetatieobject', 'pand', 'paal', 'scheiding', 'overigbouwwerk', 'waterdeel')): continue
    u = f'https://api.pdok.nl/lv/bgt/ogc/v1/collections/{c}/items?f=json&limit=1000&crs={urllib.parse.quote(RD)}&bbox-crs={urllib.parse.quote(RD)}&bbox={bb}'; fs = []
    while u:
        d = json.loads(get(u)); fs += d['features']; u = next((l['href'] for l in d.get('links', []) if l['rel'] == 'next'), None)
    fs = [f for f in fs if not (f['properties'].get('eind_registratie') or f['properties'].get('object_eind_tijd'))]
    if fs: uit[c] = [dict(t={k: v for k, v in f['properties'].items() if k in ('functie', 'fysiek_voorkomen', 'plus_fysiek_voorkomen', 'type', 'plus_type', 'bgt_type', 'bgt_functie', 'plus_functie', 'relatieve_hoogteligging')}, g=f['geometry']) for f in fs]
json.dump(uit, open(map_ + '/bgt.json', 'w'))
from collections import Counter
for c, v in uit.items(): print(c, len(v), Counter('/'.join(str(x) for k, x in f['t'].items() if x and 'hoogte' not in k) for f in v).most_common(8))
q = urllib.parse.urlencode(dict(service='WMS', version='1.3.0', request='GetMap', layers='Actueel_orthoHR', styles='', crs='EPSG:28992', bbox=bb, width=2500, height=2500, format='image/jpeg'))
open(map_ + '/luchtfoto.jpg', 'wb').write(get('https://service.pdok.nl/hwh/luchtfotorgb/wms/v1_0?' + q))
