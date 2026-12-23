from pathlib import Path
from build import out
from PIL import Image
from collections import Counter
import json,hashlib
from bear import HOME,check,check_smile
import cv2,numpy as np
cv2.setNumThreads(1)
path=out/'拍摄核验.json'
db=json.loads(path.read_text()) if path.exists() else {}
script={t['id']:t for t in json.loads((out/'分镜.json').read_text())}
for f in sorted((out/'takes').glob('*.json')):
 k=f.stem;meta=json.loads(f.read_text())
 if k in db and db[k]['time']==meta['time']:continue
 t=script[k]
 logged=f.with_suffix('.log').read_text().splitlines()
 assert len(logged)==len(t['frames']),k
 pose=HOME.copy()
 for move,frame in zip(logged,t['frames']):
  a,b,data=move.split()
  assert a=='MOVE' and b==k
  if data!='hold':
   fields=data.split(',')
   assert fields[0]=='!M'
   for c in fields[2:]:
    ch=c[0];v=(int(c[1:])-500)//10
    pose[ch]=200-v if ch=='M' else v
  check(pose);check_smile(pose)
 assert pose==HOME,k
 entry={'time':meta['time'],'steps':len(logged)}
 for cam in ('','-side'):
  key=k+cam
  raw=out/'raw'/(key+'.mp4')
  cap=cv2.VideoCapture(str(raw))
  fr=cap.get(cv2.CAP_PROP_FPS)
  frames=[]
  while cap.grab():
   if len(frames)%2==0:
    ok,im=cap.retrieve()
    assert ok
    frames.append(cv2.resize(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),(60,60),interpolation=cv2.INTER_AREA)[6:-9,6:-6])
   else:frames.append(None)
  cap.release()
  assert abs(len(frames)/fr-meta['secs'])<.17 and fr>11
  samples=np.stack(frames[::2]).astype('float32')
  change=float(np.mean(np.abs(samples-samples[0]),axis=(1,2)).max())
  reset=float(np.mean(np.abs(samples[-1]-samples[0])))
  p=out/'gif'/(key+'.gif')
  with Image.open(p) as g:
   assert g.is_animated and g.n_frames>=20
   assert abs(g.n_frames/12-meta['secs'])<.18,(key,g.n_frames)
   entry[cam or 'front']={'frames':g.n_frames,'gif_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'motion':round(change,1),'return':round(reset,1)}
 db[k]=entry
path.write_text(json.dumps(db,indent=1))
hashes=[v[c]['gif_sha256'] for v in db.values() for c in ('front','-side')]
assert len(hashes)==len(set(hashes))
print(len(db),Counter(k[0] for k in db),len(hashes),'distinct GIF')
print('check',[(k,c,v[c]['motion'],v[c]['return']) for k,v in db.items() for c in ('front','-side') if v[c]['motion']<5 or v[c]['return']>14][:12])
