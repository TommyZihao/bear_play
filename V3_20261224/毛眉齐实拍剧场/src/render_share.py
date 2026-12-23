from pathlib import Path
import os,json,subprocess as sp,concurrent.futures as cf,sys
base=Path(__file__).resolve().parents[1]
os.chdir(base)
out=Path('share');out.mkdir(exist_ok=True)
offsets={a['id']:a for a in json.load(open('src/offsets.json'))}
priority='B101 B045 B051 B221 B502 B501 B224 B007 S001 S002 S003 S004 S005 S006 B503 B121 R018 R021 R025'.split()
def catalog():
 a=[json.load(open(p)) for p in sorted(Path('takes').glob('*.json'))]+json.load(open('archive.json'))
 for t in a:
  k=t['id']
  if k in ['B501','B502','B503']:t['ref']='refs/brow.jpg' if k=='B502' else 'refs/squint.png'
  if Path('refs/'+k+'.jpg').is_file():t['ref']='refs/'+k+'.jpg'
  if k in offsets:t['delay']=round(-offsets[k]['ticks']/60,3)
  t['joined']=Path('share/'+k+'.gif').is_file()
 return sorted(a,key=lambda t:priority.index(t['id']) if t['id'] in priority else 100)
def render(t):
 k=t['id'];dest=out/(k+'.gif')
 if dest.exists() and '--force' not in sys.argv:return
 tmp=out/(k+'.part.gif')
 for size,fps in ([(208,10),(184,10)] if k=="S008" else [(242,10),(208,9),(184,8)]):
  files=[];filters=[];pieces=[]
  def add(path,w,h,name,pre='',post=''):
   filters.append(f'[{len(files)}:v]{pre}scale={w}:{h}:force_original_aspect_ratio=decrease:flags=area,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x102721,setsar=1,{post}format=rgb24[{name}]')
   files.append(path);pieces.append('['+name+']')
  dual=t.get('side');w=size if dual else round(size*1.32) if t.get('ref') else round(size*1.52)
  if t.get('ref'):add(t['ref'],size,size,'ref',pre='crop=1280:1280:0:770,' if k=='B101' else '')
  add('raw/'+k+'.mp4',w,size,'front',f'fps={fps},')
  if dual:add('raw/'+k+'-side.mp4',w,size,'side',post=f"fps=60,tpad=start_mode=clone:start={-offsets[k]['ticks']},fps={fps},")
  stack=''.join(pieces)+(f'hstack=inputs={len(files)},' if len(files)>1 else '')
  filters.append(stack+f"trim=duration={t['secs']},split[a][b];[a]palettegen=max_colors=128[pal];[b][pal]paletteuse=dither=none:diff_mode=rectangle")
  cmd=['ffmpeg','-nostdin','-v','error','-y','-filter_complex_threads','1']
  for path in files:cmd+=['-threads','1','-i',path]
  sp.run(cmd+['-filter_complex',';'.join(filters),'-loop','0','-threads','1',str(tmp)],check=True)
  if tmp.stat().st_size<2000000:break
 tmp.replace(dest)
 print(k,dest.stat().st_size,flush=True)
if __name__=='__main__':
 with cf.ThreadPoolExecutor(6) as pool:
  list(pool.map(render,[t for t in catalog() if len(sys.argv)==1 or t['id'] in sys.argv or ('dual' in sys.argv and t.get('side')) or ('old' in sys.argv and not t.get('side'))]))
