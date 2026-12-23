from render_share import catalog,cf,out,json,sp
import numpy as np
from PIL import Image
def verify(t):
 k=t['id']
 with Image.open(out/(k+'.gif')) as im:w,h=im.size
 raw=sp.check_output(['ffmpeg','-v','error','-threads','1','-i',str(out/(k+'.gif')),'-filter_threads','1','-vf',f'crop={2*h}:{h}:{w-2*h}:0,scale=144:72:flags=area,fps=10','-threads','1','-pix_fmt','gray','-f','rawvideo','-'])
 im=np.frombuffer(raw,np.uint8).reshape(-1,72,2,72)[:,9:64,:,10:62]
 a,b=np.mean(np.maximum(0,np.abs(np.diff(im.astype(np.float32),axis=0))-5),axis=(1,3)).T
 r=[np.corrcoef(a[4:-4],b[4+i:len(a)-4+i])[0,1] for i in range(-3,4)]
 return k,int(np.argmax(r))-3,round(float(r[3]),3)
if __name__=="__main__":
 with cf.ThreadPoolExecutor(6) as pool:res=list(pool.map(verify,[t for t in catalog() if t.get('side')]))
 from collections import Counter
 print(Counter(x[1] for x in res),sorted(res,key=lambda x:x[-1])[:8])
 json.dump(res,open('src/sync-check.json','w'))
