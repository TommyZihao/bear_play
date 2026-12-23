from pathlib import Path
import json,base64,hashlib
from PIL import Image
from build import out
from zipfile import ZipFile
from collections import Counter
single=(out.parent/'毛眉齐-摄像头实拍.html').read_text()
live=(out/'index.html').read_text()
items=json.loads(live.split('const DATA=',1)[1].split(';\n',1)[0])
assert json.loads(single.split('const DATA=',1)[1].split(';\n',1)[0])==items
assert len({t['id'] for t in items})==len(items)
a=[]
for s in items:
 for ext in (['','-side'] if s.get('side') else ['']):
  k=s['id']+ext
  for folder,suffix in [('gif','.gif'),('still','.jpg')]:
   rel=folder+'/'+k+suffix
   a.append(rel)
   with Image.open(out/rel) as im:
    if suffix=='.gif': assert im.n_frames>1
   with Image.open(out/'compact'/rel) as im:
    if suffix=='.gif':assert im.n_frames>1
    im.seek(getattr(im,'n_frames',1)-1);im.load()
print(Counter(s['id'][0] for s in items),len(a)//2,'GIFs tested')
book=json.loads((out/'分镜.json').read_text())
a+=list({t['ref'] for t in book if t.get('ref')})
embedded=single.split('<script type="application/octet-stream" id="f')[1:]
assert len(a)==len(embedded)
expected=set(a)
for chunk in embedded:
 key,data=chunk.split('">',1)
 assert key in expected
 expected.remove(key)
 assert base64.b64decode(data.split('</script>',1)[0])==((out if key.startswith('refs/') else out/'compact')/key).read_bytes()
assert not expected
print(len(embedded),'portable sources verified')
with ZipFile(out.parent/'毛眉齐-高清实拍剧场.zip') as z:
 assert all('毛眉齐实拍放映/'+f in z.namelist() for f in a)
 assert z.read('毛眉齐实拍放映/index.html')==live.encode()
 print('ZIP ok')
