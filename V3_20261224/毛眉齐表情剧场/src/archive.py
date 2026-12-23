from pathlib import Path
import subprocess as sp,os,json,concurrent.futures as cf,shutil,re
from PIL import Image
root=Path(os.environ['ROOT'])/'实拍'
out=Path(os.environ['APP'])/'archive'
out.mkdir(exist_ok=True)
names='wave ripple brow giggle yes no hello left right curious surprise sleepy queen cannon throne tao court'.split()
linked=[2,221,105,7,421,441,1,5,8,27,164,401,60,45,51,481,41]
meta={}
for chunk in (root/'实拍对照.md').read_text().split('## ')[1:]:
 t=chunk.splitlines()[0]
 m=re.search(r'\]\((\w+)\.mp4\)',chunk)
 if m:meta[m.group(1)]=t
def build(k):
 name=names[k];dest=out/(name+'.gif')
 if not dest.exists():
  sp.run(['ffmpeg','-nostdin','-loglevel','error','-i',str(root/(name+'.mp4')),'-an','-filter_complex','fps=12,scale=420:-2:flags=lanczos,split=2[x][y];[x]palettegen=stats_mode=full[pal];[y][pal]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle','-loop','0',str(dest)],check=True)
 with Image.open(dest) as im:
  assert im.is_animated
  duration=0
  for n in range(im.n_frames):
   im.seek(n);im.load();duration+=im.info['duration']
 sp.run(['ffmpeg','-nostdin','-y','-loglevel','error','-ss',str(duration*.00045),'-i',str(dest),'-frames:v','1','-q:v','2',str(out/(name+'.jpg'))],check=True)
 print(name,meta[name],duration,flush=True)
 return [name,meta[name],duration,'B%03d'%linked[k]]
with cf.ThreadPoolExecutor(3) as pool:data=list(pool.map(build,range(len(names))))
(out/'archive.js').write_text('const ARCHIVE='+json.dumps(data,ensure_ascii=False)+';')
shutil.copyfile(root/'笑容调校/十种笑容-双机位.jpg',out/'smiles.jpg')
