from build import out
import cv2,numpy as np,json
cv2.setNumThreads(1)
def metrics(gray):
 _,_,stats,centers=cv2.connectedComponentsWithStats((gray<80).astype('uint8'))
 eyes=[(x,y) for ((u,v,w,h,a),(x,y)) in zip(stats,centers) if 110<x<435 and 190<y<320 and 20<w<59 and 19<h<55 and 390<a<1750]
 pair=[(l,r) for l in eyes for r in eyes if 89<r[0]-l[0]<127 and -5<r[1]-l[1]<21]
 if len(pair)!=1:return None
 l,r=pair[0]
 def brow(eye,dx):
  x=int(eye[0]+dx);y=int(eye[1])
  b=gray[y-138:y-16,x-4:x+5]
  rows=np.where((b<81).mean(axis=1)>.65)[0]
  return 138-float(np.median(rows)) if len(rows)>10 else np.nan
 left=brow(l,0);right=brow(r,0)
 li=brow(l,24);ri=brow(r,-24);lo=brow(l,-46);ro=brow(r,46)
 x,y=(int((a+b)/2) for a,b in zip(l,r))
 box=gray[y+114:y+172,x-48:x+48]
 gap=np.sum(np.sum(box<43,axis=1)>=47)
 return [x,y,left-right,li-lo+ri-ro,gap]
def score(k):
 cap=cv2.VideoCapture(str(out/'raw'/(k+'.mp4')))
 ms=[]
 while cap.grab():
  if int(cap.get(cv2.CAP_PROP_POS_FRAMES))%4:continue
  ok,frame=cap.retrieve()
  if ok:
   vals=metrics(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY))
   if vals:ms.append(vals)
 cap.release()
 if len(ms)<4:return {}
 p=np.nanpercentile(ms,[5,95],axis=0)
 return dict(zip(('横移','纵移','高低眉差','眉斜度','嘴缝'),map(lambda n:round(float(n),1),list((p[1]-p[0])[:2])+[np.max(np.abs(p[:,2])),p[1,3]-p[0,3],p[1,4]])))
if __name__=='__main__':
 path=out/'src'/'scores.json'
 scores=json.load(open(path)) if path.exists() else {}
 for f in sorted((out/'takes').glob('*.json')):
  if f.stem not in scores:scores[f.stem]=score(f.stem)
 path.write_text(json.dumps(scores,ensure_ascii=False))
 for metric in ('横移','纵移','高低眉差','眉斜度','嘴缝'):
  print(metric,sorted([(v[metric],k) for k,v in scores.items() if metric in v],reverse=True)[:6])
