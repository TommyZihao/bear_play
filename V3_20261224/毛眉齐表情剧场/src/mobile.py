from mkjob import *
import subprocess as sp,concurrent.futures as cf
from PIL import Image
ls=json.load(open(out/'src/catalog.json'))
target=Path('lite')
for folder in ['steps','gif','archive']: (target/folder).mkdir(exist_ok=True,parents=True)
def build(data):
 t,k=data
 dest=target/'gif'/(k+'.gif')
 (Path('jobs')/k).write_text(job(t,k.endswith('arm')))
 p=sp.Popen(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(out/'gif'/(k+'.gif')),'-vf','scale=160:-1:flags=area,setpts=N/TB/10','-pix_fmt','rgb24','-fps_mode','passthrough','-f','rawvideo','-'],stdout=sp.PIPE)
 sp.run(['../light','../jobs/'+k,'160'],stdin=p.stdout,cwd=target,check=True)
 p.stdout.close();assert p.wait()==0
 (target/'gif'/(k+'.ppm')).unlink()
 with Image.open(dest) as im:
  duration=0
  for i in range(im.n_frames):
   im.seek(i);im.load();duration+=im.info['duration']
  assert im.is_animated and t['playMs']==duration,(k,duration,t['playMs'])
 sp.run(['ffmpeg','-nostdin','-v','error','-y','-threads','1','-start_number','0','-i',str(out/'steps'/(k+'-%d.jpg')),'-vf','scale=180:-1:flags=area','-q:v','5','-threads','1','-start_number','0',str(target/'steps'/(k+'-%d.jpg'))],check=True)
 assert (target/'steps'/(k+'-'+str(len(t['frames']))+'.jpg')).exists()
for f in (out/'archive').glob('*.gif'):
 sp.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(f),'-filter_complex','fps=8,scale=216:-2:flags=area,split=2[a][b];[a]palettegen=max_colors=144[m];[b][m]paletteuse=dither=none:diff_mode=rectangle','-loop','0',str(target/'archive'/f.name)],check=True)
pairs=[(t,t['id']) for t in ls]+[(t,t['id']+'-arm') for t in ls if t.get('arm')]
Path('jobs').mkdir(exist_ok=True)
with cf.ThreadPoolExecutor(5) as pool:
 for j,_ in enumerate(pool.map(build,pairs)):
  if j%60==0:print(j,flush=True)
