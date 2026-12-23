import base64,io,sys
from PIL import Image
h=open(sys.argv[3]).read()
h=h.replace('</title>\n','</title>\n<meta name="claude:search" content="Interactieve 360-graden viewer met een in Blender doorgerekende testkamer: zithoek, eettafel en keuken in zonlicht. Sleep om rond te kijken, scroll of knijp om te zoomen. Panorama-viewer, vergelijkbaar met Street View.">\n',1)
import numpy as np
a=np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype(float);n=12
d=(a[:,0]-a[:,-1])/2  # verschil op de naad, uitgesmeerd over n pixels
for i in range(n):
    f=1-i/n;a[:,i]-=d*f;a[:,-1-i]+=d*f
im=Image.fromarray(a.clip(0,255).round().astype('uint8'))
b=io.BytesIO();im.save(b,'JPEG',quality=92);open(sys.argv[2],'w').write(h.replace('@@IMG@@',base64.b64encode(b.getvalue()).decode()))
