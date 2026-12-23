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
def limit(old,target,elapsed,position=None,rapid=False):
 if set(target)!=ALLOWED:raise ValueError('head only')
 check(target);check_smile(target)
 result={}
 for key,value in target.items():
  delta=value-old[key]
  speed=(20 if rapid else 12) if key in 'DP' else 60 if rapid and key in 'EX' else 55
  if position is None:
   cap=int(speed*min(.35,max(0,elapsed)))
   result[key]=old[key]+max(-cap,min(cap,delta))
   continue
  # Each 350 ms move begins at the interpolated position, not the prior endpoint.
  # Limit from BOTH that position and the previous command. An unfinished
  # movement in one channel never consumes another channel's travel time.
  import math
  reach=speed*(.200 if rapid else .350)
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
 def plan(self,old,target,t,rapid=False):
  changes=limit(old,target,.350,self.at(t),rapid)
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
 # Never queue challenges. On a slow response consume it, then ask for a
 # new one. Late authorizations never count; stop/park always take priority.
 budget=1.8 if state=='ready' else .60
 deadline=time.monotonic()+2.8
 for _ in range(3):
  sent=time.monotonic()
  if sent>=deadline:break
  emit('POSE '+json.dumps([state,d.last]+([arms.state] if arms else []),separators=(',',':')))
  if not select.select([sys.stdin],[],[],deadline-sent)[0]:break
  line=sys.stdin.readline(1024)
  if not line:return 'stop'
  goal=json.loads(line)
  if not isinstance(goal,dict) or time.monotonic()-sent<=budget:return goal
 raise TimeoutError('启动握手超时')
class PawOutput:
 """Use the calibrated hands-only command and leave face poses unmodified."""
 # Relaxed and open positions from the individual paw tests.
 positions={'I':(98,107),'K':(88,79)}
 def __init__(self):
  self.last={};self.until={};self.retries=0
 def send(self,d,request,now,*,initialize=False):
  if not isinstance(request,dict) or any(k not in self.positions or type(v)!=bool for k,v in request.items()):
   raise ValueError('熊掌手势无效')
  if initialize and (self.last or request!={'I':False,'K':False}):return False
  changes={k:self.positions[k][v] for k,v in request.items()
           if (initialize or v or k in self.last) and self.last.get(k)!=v and now>=self.until.get(k,0)}
  if not changes:return False
  ms=1500 if any(k not in self.last for k in changes) else 200
  if any(k in self.last and 15*abs(a-self.positions[k][self.last[k]])>ms for k,a in changes.items()):
   raise ValueError('熊掌速度过高')
  from bear import LIMITS
  if not all(LIMITS[k][0]<=v<=LIMITS[k][1] for k,v in changes.items()):raise ValueError('熊掌角度越界')
  d.active();d.seq+=1
  r=d.call('move',seq=d.seq,targets=changes,ms=ms,hands=True)
  if r.get('retry'):
   self.retries+=1
   if self.retries>=3:raise RuntimeError('熊掌控制繁忙')
   return False
  self.retries=0
  expected='!M,'+str(ms)+''.join(',%s%04d'%(k,500+10*v) for k,v in changes.items())
  if r.get('msg')!=expected:raise RuntimeError('熊掌回执不符')
  for k in changes:
   self.last[k]=request[k];self.until[k]=now+ms/1000+.03
  return True

class Latest:
 """Board-owned clock. Drop delayed echoes and never replay a pose backlog."""
 def __init__(self):
  self.sent=0.;self.stamp=time.monotonic();self.buffer=b'';self.goal=None
  self.feedback_at=0.;self.recovery=None
  self.echo=self.received=self.stamp
 def receive(self,stamp,goal,now):
  if now-self.received>1.25 or now-self.stamp>1.5:return
  if not self.echo<stamp<=self.sent or now-stamp>=.55:return
  self.echo=stamp;self.received=now
  if now-stamp<.245:
   if now-self.stamp>.55 and goal!='park':
    if self.recovery is None or now-self.recovery>.20:
     self.recovery=now
     return
    if now-self.recovery<.02:return
   self.recovery=None
   self.goal=goal;self.stamp=stamp
 def current(self,now):
  if now-self.received>1.25 or now-self.stamp>1.5:
   self.reason='网络心跳中断' if now-self.received>1.25 else '姿态数据持续延迟'
   print(self.reason,round(now-self.received,3),round(now-self.stamp,3),file=sys.stderr)
   return 'stop'
  if now-self.stamp>=.245:return 'hold'
  return self.goal
 def sample(self,state,d):
  import os
  now=time.monotonic()
  frozen=now-self.stamp>=.245
  # Avoid queueing telemetry while Wi-Fi is congested. Echo timestamps
  # remain board-owned; only new poses younger than 245 ms can move joints.
  if now-self.sent>=(.060 if frozen else .033):
   self.sent=now
   arm=getattr(d,'arms',None)
   feedback=None
   if arm and now-self.feedback_at>=.10:
    feedback=arm.feedback;self.feedback_at=now
   emit('POSE '+json.dumps([state,d.last,arm.state if arm else '',now,getattr(self,'paw_ack',None),feedback,frozen],ensure_ascii=False,separators=(',',':')))
  # Wake on the next telemetry deadline, even if it falls between polls.
  timeout=min(.006,max(0.,self.sent+(.060 if frozen else .033)-time.monotonic()))
  if select.select([sys.stdin],[],[],timeout)[0]:
   chunk=os.read(0,65536)
   if not chunk:return 'stop'
   self.buffer+=chunk
   lines=self.buffer.split(b'\n');self.buffer=lines.pop()
   if len(self.buffer)>1024:return 'stop'
   for line in lines:
    stamp,goal=json.loads(line)
    if goal=='stop':return 'stop'
    self.receive(stamp,goal,time.monotonic())
  return self.current(time.monotonic())

def run():
 import os
 global WIRE
 WIRE=os.dup(1);os.dup2(2,1);sys.stdout=sys.stderr
 if set(HOME)!=ALLOWED:raise RuntimeError('invalid calibration')
 def interrupt(*_):raise InterruptedError()
 signal.signal(signal.SIGHUP,interrupt);signal.signal(signal.SIGTERM,interrupt)
 try:free()
 except Exception:
  if 'ArmSession' in globals():emit('STOP','ARM 上肢中止 · 请检查剧场是否空闲且已就绪')
  raise
 d=NativeDriver()
 import inspect
 rapid='tracking' in inspect.signature(d.move).parameters
 warm=None
 try:
  if 'ArmSession' in globals():
   from upper import Upper
   warm=ArmSession(Upper,prewarm=True,check_rest=True)
  follow_session(d,rapid,warm)
 except Exception as exc:
  if warm and not getattr(d,'arms',None):
   emit('STOP','ARM 上肢中止 · '+str(exc)[:55])
  raise
 finally:
  if warm and warm.thread.is_alive():warm.close(False)

def follow_session(d,rapid,warm):
 first=ask('ready',d)
 if not isinstance(first,dict):return
 upper='arms' in first
 if upper!=(warm is not None):raise RuntimeError('跟随模式不一致')
 # ROS discovery overlaps the first permission check, never motor output.
 if warm and (not warm.initialized.wait(8) or warm.failed):raise RuntimeError(warm.state)
 arms=None;resting=False
 with automatic_writers():
  try:
   free()
   if not isinstance(ask('starting',d),dict):return
   d.connect()
   d.move(HOME,2050)
   start=time.monotonic();last=start;ping=start;lastFree=start
   resting=False;trajectory=Trajectory();stream=Latest();paws=PawOutput()
   if upper:stream.paw_ack=paws.last
   while True:
    busy=time.monotonic()-start<2.14
    req=stream.sample('home' if busy else 'returning' if resting else 'live',d)
    now=time.monotonic()
    if req=='stop':
     if arms:arms.end.set()
     break
    if req is None and not resting:continue
    if req=='hold' and not resting:
     if arms:
      if arms.failed:raise RuntimeError(arms.state)
      arms.feed(ZERO,15)
     if now-lastFree>1.1:free();lastFree=now
     if now-ping>.8:d.call('ping');ping=now
     continue
    if req=='park':
     resting=True
     if arms:arms.park=True
    paw_request={}
    if upper and not resting:
     # The board reserves the first 1500 ms on each new channel. Use the
     # already authorized home interval, never preview or a held pose.
     if (busy and not paws.last and .10<=now-start<=.50 and req.get('hold')==0
         and not warm.failed and now-last>=.093):
      paws.send(d,{'I':False,'K':False},now,initialize=True)
      last=ping=time.monotonic()
      continue
     if not busy:
      if arms is None:
       arms=d.arms=warm
      mask=req.get('hold',0)
      arms.feed(req['arms'],mask,req.get('detail'))
      if arms.ready and not mask&8:
       paw_request={k:v for k,v in req.get('paws',{}).items() if k in 'IK' and not mask&(17<<'IK'.index(k))}
     req=d.last if req.get('hold',0)&8 else req['head']
    if arms and arms.failed:raise RuntimeError(arms.state)
    if now-lastFree>1.1:free();lastFree=now
    if resting:paw_request={k:False for k in paws.last}
    if paw_request and now-last>=.093 and paws.send(d,paw_request,now):
     last=ping=time.monotonic()
     continue
    if resting and d.last==HOME:
     if not busy:
      if now-last>=.37 and not any(paws.last.values()):break
    elif not busy and now-last>=.093:
     target=HOME if resting else req
     changes=trajectory.plan(d.last,target,time.monotonic(),rapid=rapid)
     if changes:
      # The calibrated lip-only profile accepts shorter transitions.
      fast=(set(changes)=={'M'} and abs(changes['M']-d.last['M'])<=9
            and abs(changes['M']-trajectory.at(time.monotonic())['M'])<=9)
      ms=150 if fast else 200 if rapid else 350
      d.move(changes,ms,lip=fast,**({"tracking":True} if rapid and not fast else {}))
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
   failure=sys.exc_info()[1]
   status=arms.state if arms else ''
   if (not arms or not arms.failed) and not resting and 'stream' in locals():
    if upper and failure:status='上肢中止 · '+str(failure)[:55]
    elif getattr(stream,'reason',''):status=('上肢中止 · ' if upper else '跟随中止 · ')+stream.reason
   if stopped:emit('STOP',stopped,'ARM '+status if status else '')
if __name__=='__main__':run()
