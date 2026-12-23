"""Compose contact sheets directly from the filmed takes. One loop per tile."""
from render_share import catalog,out,sp,cf,json
import numpy as np
rows=catalog()
frames=36
def tile(t):
 k=t['id'];dual=bool(t.get('side'))
 cmd=['ffmpeg','-nostdin','-v','error','-filter_complex_threads','1']
 filters=[]
 for i in range(1+dual):
  cmd+=['-threads','1','-i','raw/'+k+('-side' if i else '')+'.mp4']
  pad=f"fps=60,tpad=start_mode=clone:start={round(60*t['delay'])}," if i else ''
  filters.append(f"[{i}:v]scale=90:90:force_original_aspect_ratio=decrease:flags=area,pad=90:90:(ow-iw)/2:(oh-ih)/2:color=0x102721,setsar=1,{pad}setpts=PTS*6/{t['secs']},fps=6,tpad=stop_mode=clone:stop_duration=2,format=rgb24[v{i}]")
 filters.append(('[v0][v1]hstack,' if dual else '[v0]')+'format=rgb24')
 raw=sp.check_output(cmd+['-filter_complex',';'.join(filters),'-threads','1','-frames:v',str(frames),'-pix_fmt','rgb24','-f','rawvideo','-'])
 return np.frombuffer(raw,np.uint8).reshape((frames,90,90*(1+dual),3))
def encode(arr,key,extra='',colors=160):
 n,h,w,_=arr.shape
 cmd=['ffmpeg','-v','error','-y','-filter_complex_threads','1','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','6','-i','-','-filter_complex',extra+f'split[a][b];[a]palettegen=max_colors={colors}[p];[b][p]paletteuse=dither=none:diff_mode=rectangle','-loop','0',str(out/(key+'.gif'))]
 p=sp.Popen(cmd,stdin=sp.PIPE)
 for i in range(n):p.stdin.write(arr[(i+15)%n].tobytes())
 p.stdin.close()
 assert p.wait()==0
 print(key,(out/(key+'.gif')).stat().st_size,flush=True)
def make(cols,nrows):
 a=np.empty((frames,92*nrows,92*cols,3),dtype=np.uint8);a[:]=[16,39,33]
 return a
front,both=make(18,17),make(24,24)
def put(dest,index,v):
 y,x=divmod(index,dest.shape[2]//92)
 dest[:,y*92+1:y*92+91,x*92+1:x*92+91]=v
order=[]
with cf.ThreadPoolExecutor(6) as pool:
 for i,(t,v) in enumerate(zip(rows,pool.map(tile,rows))):
  put(front,i,v[:,:,:90])
  for j in range(v.shape[2]//90):
   put(both,len(order),v[:,:,90*j:90*j+90]);order.append(t['id']+('-side' if j else ''))
assert len(rows)==298 and len(order)==571
(out/'order.json').write_text(json.dumps(dict(front=[t['id'] for t in rows],both=order),indent=1))
encode(front,'mini','fps=2,scale=666:629:flags=area,',64)
encode(front,'wall')
encode(both,'all')

sp.run(['ffmpeg','-y','-v','error','-i','share/all.gif','-filter_complex','fps=2,scale=648:648:flags=area,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none:diff_mode=rectangle','-loop','0','share/pocket.gif'],check=True)
