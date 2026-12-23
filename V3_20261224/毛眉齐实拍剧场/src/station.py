from cameras import *
from align import delta,rim_delta
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import datetime as dt,shutil
app=Path(os.environ['APP'])
lib={t['id']:t for t in json.load(open(app/'src/catalog.json'))}
source=Path(__file__).resolve().parent
encore=json.loads((source/'encore.json').read_text())
if any(t['id'] in lib for t in encore):raise ValueError('表情编号冲突')
lib={**{t['id']:t for t in encore},**lib}
def fresh(k,arr,start,end):
 pts=[(t,b) for t,b in arr if start-.09<t<=end]
 if len(pts)<(end-start)*11 or max(b[0]-a[0] for a,b in zip(pts,pts[1:]))>.33:raise RuntimeError('gap '+k)
 return [b for _,b in pts]
def encode(k,frames,stamp,moves):
 t=lib[k]
 if (out/'takes'/(k+'.json')).exists():raise RuntimeError('already shot')
 for camkey,buf in frames.items():
  base=k+('-side' if camkey=='Mac' else '')
  path=out/'raw'/(base+'.mp4')
  fps=len(buf)/stamp['secs']
  sp.run(['ffmpeg','-v','error','-y','-threads','1','-f','mjpeg','-framerate',str(round(fps,4)),'-i','pipe:0','-an','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-threads','2','-preset','veryfast','-movflags','+faststart',str(path)],input=b''.join(buf),check=True)
  sp.run(['ffmpeg','-v','error','-y','-threads','1','-i',str(path),'-filter_complex','fps=12,scale=360:-2:flags=area,split[a][b];[a]palettegen=stats_mode=full[m];[b][m]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle','-loop','0',str(out/'gif'/(base+'.gif'))],check=True)
  idx=round(fps*(.26+sum((f['ms']+f['hold']+35)/1000 for f in t['frames'][:t['peak']+1])-t['frames'][t['peak']]['hold']/2000))
  (out/'still'/(base+'.jpg')).write_bytes(buf[min(idx,len(buf)-1)])
  with Image.open(out/'gif'/(base+'.gif')) as g:
   if g.n_frames<20:raise RuntimeError('invalid gif')
   for j in range(g.n_frames):g.seek(j);g.load()
 rec={key:t[key] for key in ['id','title','group','actor','origin','ref','source','kind'] if key in t}
 rec.update(stamp,side=True)
 if t.get('ref'):shutil.copyfile(app/t['ref'],out/t['ref'])
 if k=='B101':
  rec['ref']='refs/bear.jpg';shutil.copyfile(app/'photos/inspiration.jpg',out/rec['ref'])
 (out/'takes'/(k+'.log')).write_text('\n'.join(moves))
 (out/'takes'/(k+'.json')).write_text(json.dumps(rec,ensure_ascii=False))
 print('SAVED',k,flush=True)
def batch(keys):
 import fcntl
 with (out/'.head.lock').open('a') as lease:
  try:fcntl.flock(lease,fcntl.LOCK_EX | fcntl.LOCK_NB)
  except BlockingIOError:raise RuntimeError('动捕或其他实拍进程正在使用摄像头和头部')
  _capture(keys)
def _capture(keys):
 if not 1<=len(keys)<=12 or len(keys)!=len(set(keys)):raise ValueError('bad batch')
 for k in keys:
  if (out/'takes'/(k+'.json')).exists():raise ValueError('exists '+k)
 plan=[{'id':k,'frames':lib[k]['frames']} for k in keys]
 remote="cd ~/doc/3-motor/bear_theatre && python3 -Bu -c "+shlex.quote((source/'board.py').read_text())+' '+shlex.quote(json.dumps(plan,separators=(',',':')))
 cmd=(['sshpass','-e'] if os.getenv('SSHPASS') else [])+['ssh','-T','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=4','-o','ServerAliveInterval=2','-o','ServerAliveCountMax=2','sunrise@192.168.8.61',remote]
 if os.getenv('MMQ_LINK'):
  cmd=['ssh','-T','-S',os.environ['MMQ_LINK'],'-o','BatchMode=yes','-o','ConnectTimeout=4','-o','StrictHostKeyChecking=yes','sunrise@192.168.8.61',remote]
 (out/'takes').mkdir(exist_ok=True)
 jobs=[]
 with ThreadPoolExecutor(2) as pool,Cameras() as c:
  c.write()
  if (out/'STOP').exists():raise InterruptedError('stop requested')
  # Verify multiple fresh frames before contacting the driver. Continue checking
  # while it runs, since a clear frame is not a guarantee of an empty workspace.
  c.check()
  for camera,q in c.q.items():
   for _,pic in list(q)[-12::3]:
    if rim_delta(camera,pic)>72 or delta(camera,pic)>19:
     print('相机预检未通过，尚未连接驱动板',camera,flush=True)
     (out/'STOP').touch()
     raise InterruptedError('画面变化，检查 '+camera)
  p=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,text=True)
  stopped=False;authorized=False;start=None;names=[]
  try:
   for line in p.stdout:
    s=line.strip().split()
    if not s:continue
    if s[0]=='CHECK':
     if (out/'STOP').exists():raise InterruptedError('stop requested')
     c.check()
     for camera,q in c.q.items():
      if rim_delta(camera,q[-1][1])>72:
       c.write()
       raise InterruptedError('画面边缘有大幅变化，检查 '+camera)
     if s[1] in ('ready','before','between'):
      for camera,q in c.q.items():
       if delta(camera,q[-1][1])>19:raise InterruptedError('取景或回位偏差过大，检查 '+camera)
     for job in jobs:
      if job.done():job.result()
     if s[1]=='ready':authorized=True
     p.stdin.write('go\n');p.stdin.flush()
    elif s[0]=='START':
     start=now();stamp=dt.datetime.now().astimezone().isoformat();moves=[]
     print('RECORD',s[1],stamp,flush=True)
    elif s[0]=='MOVE':moves.append(line.strip())
    elif s[0]=='END':
     end=now();k=s[1]
     if k!=keys[len(names)] or not moves:raise RuntimeError('bad take')
     c.check();names.append(k)
     frames={key:fresh(key,q.copy(),start,end) for key,q in c.q.items()}
     jobs.append(pool.submit(encode,k,frames,dict(time=stamp,secs=round(end-start+.09,2)),moves))
    elif s[0]=='STOP':
     stopped='!STOP' in line;print(line.strip(),flush=True)
  finally:
   try:p.stdin.close()
   except BrokenPipeError:pass
   ret=p.wait(timeout=14)
   for msg in p.stdout:
    if msg.startswith('STOP'):
     stopped='!STOP' in msg;print(msg.strip(),flush=True)
   if ret or not stopped:
    (out/'STOP').touch()
    if not stopped:print('没有收到停止回执，请现场检查。' if authorized else '在驱动板连接前中止，未发动作。',flush=True)

  if not stopped or ret or names!=keys:raise RuntimeError('check controller STOP and receipt')
 for job in jobs:job.result()
if __name__=='__main__':batch(sys.argv[1:])
