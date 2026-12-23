from mkjob import *
import concurrent.futures as cf, subprocess as sp
(out/'steps').mkdir(exist_ok=True)
def do(n):
 src=out/'gif'/(n+'.gif')
 jobfile=Path('jobs')/n
 ls=job(store[n],n.endswith("-arm")).splitlines()
 idx=[0]+[i for i,frame in enumerate(ls[1:]) if i and int(frame.split()[0])>13]
 # Find exact transition frame numbers even if hold is zero.
 frames=store[n]['frames']
 idx=[0]
 for step in frames:idx.append(idx[-1]+max(3,round(step['ms']/95)))
 assert idx[-1]+1==len(ls)-1
 if (out/'steps'/(n+'-'+str(len(frames))+'.jpg')).exists():return
 sp.run(['nice','-n','10','ffmpeg','-nostdin','-loglevel','error','-threads','1','-y','-i',str(src),'-vf',"select='"+'+'.join(f'eq(n,{i})' for i in idx)+"'",'-fps_mode','vfr','-start_number','0','-q:v','3','-threads','1',str(out/'steps'/(n+'-%d.jpg'))],check=True)
store={}
for file in sys.argv[1:]:
 for t in json.load(open(file)):store[t['id']+('-arm' if 'arm' in t else '')]=t
with cf.ThreadPoolExecutor(4) as pool:
 for i,_ in enumerate(pool.map(do,store)):
  if i%60==0:print(i,flush=True)
