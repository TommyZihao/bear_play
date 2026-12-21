"""Runs via ssh in bear_theatre. Request one new pose at a time. No command queue."""
import time,sys,select,json,urllib.request,signal
from bear import HOME,check,check_smile
from native import NativeDriver,automatic_writers
# Reserve stdout for whole wire records. ROS may print joint logs from
# other threads between a print() call and its terminating newline.
def emit(*fields):
 import os
 os.write(WIRE,(" ".join(map(str,fields))+"\n").encode())

ALLOWED=set("FGWSAUMEXDP")
def limit(old,target,elapsed,position=None):
 if set(target)!=ALLOWED:raise ValueError('head only')
 check(target);check_smile(target)
 result={}
 for key,value in target.items():
  delta=value-old[key]
  speed=12 if key in 'DP' else 55
  if position is None:
   cap=int(speed*min(.35,max(0,elapsed)))
   result[key]=old[key]+max(-cap,min(cap,delta))
   continue
  # Each 350 ms move begins at the interpolated position, not the prior endpoint.
  # Limit from BOTH that position and the previous command. An unfinished
  # movement in one channel never consumes another channel's travel time.
  import math
  reach=speed*.350
  low=math.ceil(max(position[key],old[key])-reach)
  high=math.floor(min(position[key],old[key])+reach)
  result[key]=max(low,min(value,high))
 # Corners rise before opening. Finish closing before either corner can descend.
 if result['M']>40:
  if old['M']==40 and (old['A']>90 or old['U']<120 or (position is not None and (position['A']>90 or position['U']<120)) or result['A']>=90 or result['U']<=120):result['M']=40
  else:result['A']=min(89,result['A']);result['U']=max(121,result['U'])
 if old['M']>40 or (position is not None and position['M']>40.01):
  result['A']=min(result['A'],89);result['U']=max(result['U'],121)
 check(result);check_smile(result)
 return {k:v for k,v in result.items() if old[k]!=v}
class Trajectory:
 def __init__(self):
  self.moves={k:(v,v,0,.35) for k,v in HOME.items()}
 def at(self,t):
  return {k:a+(b-a)*min(1,max(0,(t-start)/duration)) for k,(a,b,start,duration) in self.moves.items()}
 def sent(self,changes,t,ms):
  initial=self.at(t)
  for k,value in changes.items():self.moves[k]=(initial[k],value,t,ms/1000)
 def plan(self,old,target,t):
  changes=limit(old,target,.350,self.at(t))
  # Let long, same-direction ramps run. Reissuing the same ramp at
  # 10 Hz repeatedly resets the physical controller's acceleration.
  # Reversals, smaller endpoints and stop commands remain immediate.
  for key in 'MEX':
   if key not in changes:continue
   a,b,start,duration=self.moves[key]
   if (b-a)*(target[key]-b)>0 and abs(b-a)>=14 and t-start<.265:
    del changes[key]
  return changes

def free():
 with urllib.request.urlopen('http://127.0.0.1:18776/status',timeout=.45) as r:s=json.load(r)
 if not s['ready'] or s['busy'] or s['castState']!='off':raise RuntimeError('剧场正在使用')
def ask(state,d):
 arms=getattr(d,'arms',None)
 emit('POSE '+json.dumps([state,d.last]+([arms.state] if arms else []),separators=(',',':')))
 if not select.select([sys.stdin],[],[],.60)[0]:raise TimeoutError('heartbeat')
 line=sys.stdin.readline(1024)
 if not line:return 'stop'
 return json.loads(line)
class Latest:
 """Board-owned clock. Drop delayed echoes and never replay a pose backlog."""
 def __init__(self):
  self.sent=0.;self.stamp=time.monotonic();self.buffer=b'';self.goal=None
  self.stats=None
 def sample(self,state,d):
  import os
  now=time.monotonic()
  if now-self.sent>=.020:
   self.sent=now
   arm=getattr(d,'arms',None)
   emit('POSE '+json.dumps([state,d.last,arm.state if arm else '',now,self.stats,getattr(arm,'feedback',None)],separators=(',',':')))
   self.stats=None
  if select.select([sys.stdin],[],[],.006)[0]:
   chunk=os.read(0,65536)
   if not chunk:return 'stop'
   self.buffer+=chunk
   lines=self.buffer.split(b'\n');self.buffer=lines.pop()
   if len(self.buffer)>1024:return 'stop'
   for line in lines:
    stamp,goal=json.loads(line)
    if goal=='stop':return 'stop'
    if goal=='park':self.stamp=stamp;return 'park'
    if self.stamp<=stamp<=self.sent and time.monotonic()-stamp<.25:
     self.goal=goal;self.stamp=stamp
  age=time.monotonic()-self.stamp
  if age>.55:return 'stop'
  return self.goal if age<.245 else None

def run():
 import os
 global WIRE
 WIRE=os.dup(1);os.dup2(2,1);sys.stdout=sys.stderr
 if set(HOME)!=ALLOWED:raise RuntimeError('invalid calibration')
 def interrupt(*_):raise InterruptedError()
 signal.signal(signal.SIGHUP,interrupt);signal.signal(signal.SIGTERM,interrupt)
 free();d=NativeDriver()
 first=ask('ready',d)
 if not isinstance(first,dict):return
 upper='arms' in first
 arms=None;resting=False
 with automatic_writers():
  try:
   free()
   if not isinstance(ask('starting',d),dict):return
   d.connect()
   d.move(HOME,2050)
   start=time.monotonic();last=start;ping=start;lastFree=start
   resting=False;trajectory=Trajectory();stream=Latest()
   while True:
    busy=time.monotonic()-start<2.14
    req=stream.sample('home' if busy else 'returning' if resting else 'live',d)
    now=time.monotonic()
    if req=='stop':
     if arms:arms.end.set()
     break
    if req is None and not resting:continue
    if req=='park':
     resting=True
     if arms:arms.park=True
    if upper and not resting:
     if not busy:
      if arms is None:
       from upper import Upper
       arms=d.arms=ArmSession(Upper)
      arms.feed(req['arms'],req.get('hold',0),req.get('detail'))
     req=d.last if req.get('hold',0)&8 else req['head']
    if arms and arms.failed:raise RuntimeError(arms.state)
    if now-lastFree>1.1:free();lastFree=now
    if resting and d.last==HOME:
     if not busy:
      if now-last>=.37:break
    elif not busy and now-last>=.093:
     target=HOME if resting else req
     changes=trajectory.plan(d.last,target,time.monotonic())
     if changes:
      # The calibrated lip-only profile accepts shorter transitions.
      fast=(set(changes)=={'M'} and abs(changes['M']-d.last['M'])<=9
            and abs(changes['M']-trajectory.at(time.monotonic())['M'])<=9)
      ms=150 if fast else 350
      before=time.monotonic()
      d.move(changes,ms,lip=fast)
      stream.stats=[stream.stamp,before-stream.stamp,time.monotonic()-before,changes,ms]
      trajectory.sent(changes,time.monotonic(),ms)
      last=ping=time.monotonic()
    if now-ping>.8:d.call('ping');ping=now
  finally:
   if arms and not resting:arms.end.set()
   try:
    stopped=d.stop() if d.epoch else ''
   finally:
    d.close()
    if arms:
     arms.close(resting)
   if stopped:emit('STOP',stopped,'ARM '+arms.state if arms else '')
if __name__=='__main__':run()
