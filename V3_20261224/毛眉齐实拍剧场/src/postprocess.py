"""Process only completed takes, in parallel with the recording station."""
import fcntl,subprocess as sp,sys,os,time,datetime,json
from build import out,source
from compact import shrink
def running():
 with (out/'.session.lock').open('a') as lock:
  try:fcntl.flock(lock,fcntl.LOCK_SH|fcntl.LOCK_NB)
  except BlockingIOError:return True
  return False
def current():return {p.stem for p in (out/'takes').glob('*.json')}
def run():
 os.nice(9)
 last=set()
 while True:
  active=running()
  done=current()
  if not active or len(done-last)>=8:
   sp.run([sys.executable,'-B','audit.py'],check=True,cwd=source)
   shrink()
   last=done
   print('PROCESSED',len(done),datetime.datetime.now(),flush=True)
  if not active:break
  time.sleep(15)
 print('COMPLETE',len(last),flush=True)
if __name__=='__main__':run()
