"""Supervised single return to HOME following an interrupted expression."""
from station import *
import fcntl
from align import thumb
from io import BytesIO
from PIL import ImageChops,ImageStat
def diff(a,b):
 return ImageStat.Stat(ImageChops.difference(thumb(BytesIO(a)),thumb(BytesIO(b)))).mean[0]
def restore():
 if (out/'STOP').exists() or (out/'PAUSE').exists():raise InterruptedError('stop')
 with (out/'.head.lock').open('a') as lock,Cameras() as c:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  reference={k:Path(k+'.jpg').read_bytes() for k in cam}
  def verify(static):
   c.check()
   if (out/'STOP').exists() or (out/'PAUSE').exists():raise InterruptedError('stop')
   for k,q in c.q.items():
    pic=q[-1][1]
    if rim_delta(k,pic)>58 or (static and diff(reference[k],pic)>12):raise InterruptedError('scene changed '+k)
  for i in range(6):
   verify(True);time.sleep(.25)
  common=(source/'board.py').read_text().split('plan=json.loads')[0]
  code=common+"""
ready()
d=NativeDriver()
with automatic_writers():
 try:
  guard('ready');d.connect()
  guard('home');ms,r=d.move(HOME,2450);print('RETURN',r,flush=True)
  wait(ms+600)
 finally:
  try:
   if d.epoch:print('STOP',d.stop(),flush=True)
  finally:d.close()
"""
  cmd=['sshpass','-e','ssh','-T','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=4','-o','ServerAliveInterval=2','-o','ServerAliveCountMax=2','sunrise@192.168.8.61','cd ~/doc/3-motor/bear_theatre && python3 -Bu -c '+shlex.quote(code)]
  done=False;stop=False
  p=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,text=True)
  try:
   for line in p.stdout:
    if line.startswith('CHECK'):
     verify('running' not in line);p.stdin.write('go\n');p.stdin.flush()
    else:
     print(line.strip(),flush=True)
     if 'RETURN !M' in line:done=True
     if 'STOP' in line and '!STOP' in line:stop=True
  finally:
   p.stdin.close();ret=p.wait(timeout=12)
   if ret or not done or not stop:(out/'STOP').touch()
  if ret or not done or not stop:raise RuntimeError('check controller')
  c.write();verify(False)
  for k,q in c.q.items():
   x=delta(k,q[-1][1]);print('neutral',k,x)
   if x>19:raise InterruptedError('check position')
if __name__=='__main__':restore()
