from render_share import catalog,cf,out,json
from PIL import Image,ImageChops
import statistics as stats
def check(t):
 k=t['id']
 with Image.open(out/(k+'.gif')) as img:
  w,h=img.size
  assert img.info['loop']==0
  dur=0;prev=None;diff=[0,0]
  for j in range(img.n_frames):
   img.seek(j);dur+=img.info['duration']
   if j%4==0:
    frame=img.convert('RGB')
    if prev is not None:
     a=ImageChops.difference(frame,prev)
     for m in range(1+int(bool(t.get('side')))):
      diff[m]+=int(bool(a.crop((w-(m+1)*h,0,w-m*h,h)).getbbox()))
    prev=frame
  assert diff[0] and (not t.get('side') or diff[1]),(k,diff)
  return [k,img.n_frames,dur,round(dur/1000-t['secs'],3),w,h]
with cf.ThreadPoolExecutor(5) as pool:
 records=list(pool.map(check,catalog()))
print(len(records),sorted(records,key=lambda x:abs(x[3]),reverse=True)[:5])
for k in ('all','mini','wall','pocket'):
 with Image.open(out/(k+'.gif')) as im:
  print(k,im.size,im.n_frames);im.seek(im.n_frames-1);im.load()
json.dump(records,open('src/verification.json','w'))
