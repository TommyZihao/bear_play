"""Measure inter-camera offset from common motion, in addition to recorded duration."""
from pathlib import Path
import json, cv2 as cv, numpy as np, concurrent.futures as cf
cv.setNumThreads(1)
ROOT=Path(__file__).resolve().parent.parent
def energy(path):
 cap=cv.VideoCapture(str(path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
 data=[];last=None
 while True:
  ok,x=cap.read()
  if not ok:break
  p=cv.cvtColor(cv.resize(x,(108,108),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)[14:97,14:94]
  if last is not None:
   z=cv.absdiff(p,last).astype(np.float32)
   data.append([np.mean(np.maximum(part-4,0)) for part in (z,z[:46],z[45:])])
  last=p
 cap.release()
 return np.array(data)
def align(t):
 k=t['id'];a,b=[energy(ROOT/'raw'/(k+q+'.mp4')) for q in ('','-side')]
 n=round(t['secs']*60)
 def sample(x):
  f=np.arange(n)/n
  return np.array([np.interp(f,(np.arange(len(x))+1)/(len(x)+1),row) for row in x.T])
 a1,b1=map(sample,(a,b))
 def norm(x):return (x-x.mean(axis=1,keepdims=True))/(x.std(axis=1,keepdims=True)+1.e-6)
 def search(x,y):
  def test(j):
   aa=norm(x[:,54:-54]);bb=norm(y[:,54+j:len(y[0])-54+j])
   return round(float(np.mean(aa*bb,axis=1)@[.60,.22,.18]),5)
  scores=[test(i) for i in range(-51,52)]
  j=int(np.argmax(scores))
  return j-51,scores[j],scores[51]
 offset,corr,base=search(a1,b1)
 # Side +offset ticks displays the frame that corresponds to main t.
 return dict(id=k,count=[len(a)+1,len(b)+1],ticks=offset,r=corr,zero=base)
if __name__=='__main__':
 jobs=[json.loads(p.read_text()) for p in sorted((ROOT/'takes').glob('*.json'))]
 with cf.ThreadPoolExecutor(7) as pool: rows=list(pool.map(align,jobs))
 import collections
 print(len(rows),collections.Counter(r['ticks'] for r in rows),np.percentile([r['r'] for r in rows],[0,10,50,90,100]))
 (ROOT/'src'/'offsets.json').write_text(json.dumps(rows))
