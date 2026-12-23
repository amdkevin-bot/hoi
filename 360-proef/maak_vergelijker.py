"""python3 maak_vergelijker.py <basis> <nieuw beeld> <uitvoer.html>
Maakt van viewer_sjabloon.html een viewer met een knop om te wisselen; de kijkrichting blijft gelijk."""
import base64, io, os, sys
from PIL import Image
h = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'viewer_sjabloon.html')).read()
def b64(p, breed):
    im = Image.open(p).convert('RGB')
    if im.width > breed: im = im.resize((breed, breed // 2), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, 'JPEG', quality=90, subsampling=0); return base64.b64encode(b.getvalue()).decode()
def ruil(oud, nieuw):
    global h
    assert h.count(oud) == 1, (h.count(oud), oud[:60]); h = h.replace(oud, nieuw)
ruil('</title>\n', '</title>\n<meta name="claude:search" content="Interactieve 360-graden viewer van een testkamer met zithoek, eettafel en keuken. Met een knop wissel je tussen de Blender-render en de versie met Nano Banana, terwijl de kijkrichting gelijk blijft. Voor-en-na-vergelijking, panorama-viewer.">\n')
ruil('</style>', '''div{position:fixed;top:16px;left:50%;transform:translateX(-50%);display:flex;gap:4px;padding:4px;background:rgba(20,19,17,.85);border-radius:10px;width:max-content}
button{font:600 16px/1.2 system-ui,sans-serif;min-height:44px;padding:0 18px;border:0;border-radius:7px;background:none;color:#fff;cursor:pointer;white-space:nowrap}
button[aria-pressed=true]{background:#fff;color:#1b1a18}
button:focus-visible{outline:3px solid #ffb45c;outline-offset:2px}
</style>''')
ruil('<p id="m">', '''<div role="group" aria-label="Kies het beeld">
<button id="b0" aria-pressed="false">Blender</button><button id="b1" aria-pressed="true">Met Nano Banana</button>
</div>
<p id="m">''')
ruil('const img=new Image();\nimg.onerror', '''const img=new Image(),img0=new Image(),T=[];
function kies(i){for(const j of[0,1])document.getElementById('b'+j).setAttribute('aria-pressed',i===j);if(!ready)return;g.bindTexture(g.TEXTURE_2D,T[i]);ask()}
for(const j of[0,1])document.getElementById('b'+j).onclick=()=>kies(j);
img0.onerror=img.onerror''')
ruil('img.onload=()=>{', 'Promise.all([img0,img].map(x=>new Promise(r=>x.onload=r))).then(()=>{')
ruil(' g.bindTexture(g.TEXTURE_2D,g.createTexture());\n for(', '''const max=g.getParameter(g.MAX_TEXTURE_SIZE);
 [img0,img].forEach((x,i)=>{T[i]=g.createTexture();g.bindTexture(g.TEXTURE_2D,T[i]);
 if(x.width>max){const k=document.createElement('canvas');k.width=max;k.height=max/2;k.getContext('2d').drawImage(x,0,0,max,max/2);x=k}
 for(''')
ruil('g.UNSIGNED_BYTE,img);', 'g.UNSIGNED_BYTE,x)});')
ruil("om te zoomen';draw()};", "om te zoomen';kies(+(document.getElementById('b1').getAttribute('aria-pressed')==='true'))});")
ruil("img.src='data:image/jpeg;base64,@@IMG@@';", f"img0.src='data:image/jpeg;base64,{b64(sys.argv[1], 4096)}';\nimg.src='data:image/jpeg;base64,{b64(sys.argv[2], 4096)}';")
open(sys.argv[3], 'w').write(h)
