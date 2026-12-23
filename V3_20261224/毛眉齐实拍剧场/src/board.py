import sys,os,signal,time,json,select,urllib.request
from native import NativeDriver,automatic_writers
from bear import HOME,compile_scene
def ready():
 with urllib.request.urlopen('http://127.0.0.1:18776/status',timeout=.6) as f:s=json.load(f)
 if not s['ready'] or s['busy'] or s['castState']!='off':raise RuntimeError('stage busy')
def guard(mark):
 print('CHECK',mark,flush=True)
 if not select.select([sys.stdin],[],[],1.15)[0] or sys.stdin.readline().strip()!='go':raise InterruptedError('camera session ended')
def cancel(*a): raise InterruptedError('interrupted')
def wait(ms):
 start=time.monotonic()
 while True:
  rem=ms/1000-(time.monotonic()-start)
  if rem<=0:break
  time.sleep(min(rem,.36))
  if rem>.39:guard('running')
for sig in [signal.SIGTERM,signal.SIGHUP]:signal.signal(sig,cancel)
plan=json.loads(sys.argv[1])
if not 1<=len(plan)<=12:raise ValueError('bad batch size')
steps=[]
for t in plan:
 initial,seq=compile_scene(t)
 if not set(initial)<=set('FGWSAUMEXDP'):raise ValueError('only head')
 steps.append((t['id'],seq))
ready()
d=NativeDriver()
with automatic_writers():
 try:
  guard('ready');d.connect()
  guard('home')
  wait(d.move(HOME,2100)[0]+150)
  for name,seq in steps:
   ready()
   guard('before')
   print('START',name,flush=True)
   wait(190)
   for targets,ms,hold in seq:
    guard('next')
    ms,receipt=d.move(targets,ms) if targets else (ms,'hold')
    print('MOVE',name,receipt,flush=True)
    wait(ms+hold+35)
   if d.last!=HOME:raise ValueError('not home')
   wait(510);print('END',name,flush=True)
   guard('between')
 finally:
  try:
   if d.epoch:print('STOP',d.stop(),flush=True)
  finally:d.close()
