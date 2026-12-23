"""Supervised dual-camera session. Do not start from a scheduler."""
from station import *
from link import transport
from shoot import priority
import build,fcntl,collections

def remaining():
 return [k for k in priority() if not (out/'takes'/(k+'.json')).exists()]
def queue():
 work=remaining()
 groups={c:collections.deque(k for k in work if k.startswith(c)) for c in 'BSM'}
 while any(groups.values()):
  for c in 'BSBSBSBSBMBSSBBSBSBB':
   if groups[c]:yield groups[c].popleft()
def main():
 with (out/'.session.lock').open('a') as session,transport():
  fcntl.flock(session,fcntl.LOCK_EX|fcntl.LOCK_NB)
  todo=collections.deque(queue())
  if len(todo)!=len(set(todo)) or set(todo)!=set(remaining()):raise ValueError('duplicate id')
  start=now();num=0
  while todo and not (out/'STOP').exists() and not (out/'PAUSE').exists():
   if shutil.disk_usage(out).free<8*1024**3:raise RuntimeError('check disk space')
   if now()-start>7500:raise RuntimeError('time window ended')
   num+=1
   keys=[todo.popleft() for i in range(min(10,len(todo)))]
   print('BATCH',num,dt.datetime.now(),*keys,flush=True)
   try:batch(keys)
   finally:build.build()
   if not todo:break
   rest=45 if num%6==0 else 12
   print('REST',rest,len(todo),'left',dt.datetime.now(),flush=True)
   for i in range(rest):
    if (out/'STOP').exists() or (out/'PAUSE').exists():break
    time.sleep(1)
  print('FINISH',dt.datetime.now(),len(remaining()),'left',flush=True)
if __name__=='__main__':main()
