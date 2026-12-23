from mkjob import *
from PIL import Image,ImageChops
from collections import Counter
import hashlib
from concurrent.futures import ThreadPoolExecutor
ls=json.load(open(out/'src/catalog.json'))
p=original('basis.txt')
assert all(ls[i]['pose']==p[i][1] for i in range(100))
assert len({t['id'] for t in ls})==840
assert len({tuple(vector(t['pose'])) for t in ls})==840
for t in ls:
 for level in [75,100]:compile_scene(t,level)
 q=HOME.copy()
 for i,f in enumerate(t['frames']):
  q.update(f['targets']) if f['targets'] else q.update(HOME)
  check_smile(q)
  if i==t['peak']:assert t['pose']==q,t['id']
 assert q==HOME
 if t.get('ref'):
  with Image.open(out/t['ref']) as im:
   assert getattr(im,'n_frames',1)==1
   im.load()
 if t.get('photo'):
  with Image.open(out/t['photo']) as im:im.load()
def audit(data):
 t,k=data
 path=out/'gif'/(k+'.gif')
 with Image.open(path) as f:
  assert f.is_animated and f.info['loop']==0 and f.size==(320,320)
  duration=0
  for i in range(f.n_frames):
   f.seek(i);f.load()
   duration+=f.info['duration']
  assert f.n_frames==len(sample(t['frames'],t['peak'])[0]),k
 with Image.open(out/'still'/(k+'.jpg')) as f:f.load()
 for i in range(len(t['frames'])+1):
  with Image.open(out/'steps'/(k+'-'+str(i)+'.jpg')) as f:
   assert f.size==(320,320);f.load()
 return k,(duration,hashlib.sha256(path.read_bytes()).hexdigest(),i+1)
pairs=[(t,t['id']) for t in ls]+[(t,t['id']+'-arm') for t in ls if t.get('arm')]
res={}
with ThreadPoolExecutor(5) as pool:
 for j,(k,row) in enumerate(pool.map(audit,pairs)):
  if j%40==0:print(j,k,flush=True)
  res[k]=row
print('unique',len(set(x[1] for x in res.values())),'shots',sum(x[2] for x in res.values()),'minutes',sum(x[0] for x in res.values())/60000)
Path('checked.json').write_text(json.dumps(res))
