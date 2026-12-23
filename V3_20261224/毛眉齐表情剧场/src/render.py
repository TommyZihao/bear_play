import concurrent.futures as cf, subprocess as sp
from mkjob import *
def render(ls,arms=False):
 jobs=[]
 for a in ls:
  n=a['id']+('-arm' if arms else '')
  if (out/'gif'/(n+'.gif')).exists() and (out/'still'/(n+'.jpg')).exists():continue
  jobs.append((n,job(a,arms)))
 print('jobs',len(jobs),flush=True)
 def do(i):
  name,j=jobs[i];script=Path('jobs')/name
  script.write_text(j)
  sp.run(['nice','-n','9',str(Path('rig').resolve()),str(script.resolve())],cwd=out,stdout=sp.DEVNULL,check=True)
  p=out/'gif'/(name+'.ppm')
  sp.run(['ffmpeg','-nostdin','-loglevel','error','-y','-i',str(p),'-q:v','2',str(out/'still'/(name+'.jpg'))],check=True)
  p.unlink()
  if i%10==0:print(i,name,flush=True)
 Path('jobs').mkdir(exist_ok=True)
 with cf.ThreadPoolExecutor(6) as pool:list(pool.map(do,range(len(jobs))))
if __name__=='__main__':
 ls=json.load(open(sys.argv[1]));render(ls,'arm' in sys.argv)
