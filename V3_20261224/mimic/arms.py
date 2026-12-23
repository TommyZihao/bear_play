"""MediaPipe Pose to Q1. Offsets from measured rest, radians. Optional waist. No base."""
import math
from time import monotonic
ZERO=(0.,)*10
LIMITS_BODY=(.038,.064)

def torso(points,world):
 left,right=points[11],points[12]
 roll=math.atan2(right.y-left.y,left.x-right.x)
 yaw=math.atan2(world[11].z-world[12].z,world[11].x-world[12].x)
 if not abs(roll)<.72 or not abs(yaw)<1.08:return None
 return roll,yaw

def waist_target(angles,neutral,mirror):
 if not angles or not neutral:return ZERO[:2]
 def axis(v,dead,span,bound):
  val=max(0.,min(1.,(abs(v)-dead)/span))
  return (-1 if mirror else 1)*math.copysign(val*bound,v)
 return (axis(angles[0]-neutral[0],.032,.20,LIMITS_BODY[0]),
         axis(angles[1]-neutral[1],.036,.29,LIMITS_BODY[1]))

def safe_body(values):
 if type(values) not in (list,tuple) or len(values)!=10:raise ValueError('上身目标长度错误')
 for x,limit in zip(values,LIMITS_BODY):
  if type(x) not in (int,float) or not abs(x)<=limit:raise ValueError('腰部跟随越界')
 return tuple(values[:2])+valid_offsets(values[2:])

def waist_step(base,last,delta):
 out=[]
 for a,b,d in zip(base,last,delta):
  target=max(-.08,min(.08,a+d))
  out.append(b+max(-.0013,min(.0013,target-b)))
 return tuple(out)


def valid_offsets(a):
 if type(a) not in (list,tuple) or len(a)!=8:raise ValueError('上肢数据长度不符')
 for start,sign in ((0,1),(4,-1)):
  piece=a[start:start+4]
  if not all(type(v) in (int,float) and math.isfinite(v) for v in piece):raise ValueError('无效关节数据')
  pitch,roll,yaw,elbow=piece
  r=sign*roll;h=sign*yaw/.62
  # Yaw is the blend coefficient of the high pose, not a free joint.
  if not (0<=h<=1 and .96*h-1e-8<=r<=.62+.44*h+1e-8
          and 1.06*h-1e-8<=-pitch<=.73+.46*h+1e-8
          and .82*h-1e-8<=-elbow<=.65+.30*h+1e-8):
   raise ValueError('上肢超出跟随范围')
 return tuple(a)

def estimate(points,world,center):
 """Complete-frame compatibility API for callers without tracking state."""
 from tracking import arm_observations
 pair=arm_observations(points,world,center)
 if pair and all(row and row[2] is not None for row in pair):return pair
 return None

def offsets(pair,mirror,lift=(0.,0.)):
 out=[]
 for i,sign in ((0,1),(1,-1)):
  src=1-i if mirror else i
  p,r,e=pair[src];h=lift[src]
  front=p/max(.01,p+r)
  out.extend((-(p*(1-h)+(1.06+.13*front)*h),
              sign*(r*(1-h)+(1.06-.10*front)*h),
              sign*.62*h,-(e*(1-h)+(.82+.13*min(1.,e/.65))*h)))
 return valid_offsets(out)

def sculpt(values,detail=None):
 """Refine verified offsets with bounded, per-arm gesture weights.
 All angles remain subject to staged() and Upper.guarded on the board.
 """
 if detail is None:return values
 if not isinstance(detail,(tuple,list)) or len(detail)!=2:raise ValueError('上肢动作缺失')
 d=list(values)
 for n,sign in enumerate((1,-1)):
  q=detail[n]
  if not isinstance(q,(tuple,list)) or len(q) not in (3,4) or not all(type(x) in (int,float) and 0<=x<=1 for x in q):
   raise ValueError('上肢动作权重无效')
  inward,wide,straight=q[:3]
  i=2+n*4
  h=sign*d[i+2]/.62
  # A straight arm should not automatically flex when its wrist passes the shoulder.
  d[i+3]+=h*straight*.75
  # Straight lateral extension. Preserve the measured plane during a high reach.
  for j,target in enumerate((-.24,sign*1.055,0.,-.05)):
   d[i+j]+=(target-d[i+j])*wide*(1-inward)
  # Inward diagonal, outside the head. Coupled to actual high-pose blend.
  for j,target in enumerate((-1.11,sign*1.06,-sign*.17,-1.20)):
   d[i+j]+=(target-d[i+j])*inward*h
  # Waist-level tuck has a separate, narrow working region. Reject a blend
  # from a high or extended pose. Never allow the hand behind the torso.
  if len(q)==4 and q[3] and h<.02 and -d[i]<.31 and abs(d[i+1])<.34:
   amt=q[3]*max(0.,1.-h/.02)
   for j,target in enumerate((-.018,sign*.085,-sign*.28,-.84)):
    d[i+j]+=(target-d[i+j])*amt
 return tuple(d)

def staged(values,base,last,hold,actual=None):
 """Freeze the last commanded joints. Spread first, lower before closing."""
 d=list(values)
 prev=[x-b for x,b in zip(last,base)]
 if hold&4:d[:2]=prev[:2]
 for i,sign,bit in ((2,1,1),(6,-1,2)):
  if hold&bit:
   d[i:i+4]=prev[i:i+4]
   continue
  if hold&(16*bit):d[i+3]=prev[i+3]
  spread=sign*prev[i+1]
  if actual is not None:spread=min(spread,sign*(actual[i+1]-base[i+1]))
  # Inward low rotation only after measured AND commanded shoulders are down.
  # Until then release high flexion through the normal lowering sequence.
  low=(sign*d[i+2]<0 and -.31<=d[i]<=0 and abs(d[i+1])<=.34 and -.84<=d[i+3]<=0)
  if low and all(abs(frame[i]-base[i])<.36 and abs(frame[i+1]-base[i+1])<.39
                 for frame in (last,actual) if frame is not None):
   d[i+2]=sign*max(-.28,sign*d[i+2])
   continue
  if low:
   d[i+2]=0.;d[i+3]=max(-.65,d[i+3])
  # Do not start the high part until the arm has moved outboard.
  h=max(0.,min(1.,(spread-.46)/.44))
  d[i]=max(d[i],-.73-.46*h)
  d[i+2]=sign*max(-.17*h,min(sign*d[i+2],.62*h))
  # Require lateral clearance and forward pitch before the final inward curl.
  # Keep the arm spread when reversing, even if the new target is rest.
  clearance=spread
  for frame in (last,actual):
   if frame is None:continue
   a,_,y,e=[frame[j]-base[j] for j in range(i,i+4)]
   clearance=min(clearance,-a,.99-sign*y)
   if e<-.96:
    d[i]=min(d[i],max(-1.01,prev[i]))
    d[i+1]=sign*max(sign*d[i+1],min(1.,sign*prev[i+1]))
    d[i+2]=sign*min(sign*d[i+2],max(0.,sign*prev[i+2]))
  curl=min(1.,max(0.,(clearance-.81)/.15))
  d[i+3]=max(d[i+3],-.65-.30*h-.25*curl)
  for frame in (last,actual):
   if frame is None:continue
   a,_,y,e=[frame[j]-base[j] for j in range(i,i+4)]
   if a<-.735 or e<-.655 or abs(y)>.01:
    d[i+1]=sign*max(sign*d[i+1],min(.91,sign*prev[i+1]))
 return tuple(d)

class ArmSession:
 """Board side. Never queue targets. A new pose is required after MC startup."""
 def __init__(self,driver,prewarm=False,check_rest=False):
  import threading
  self.initialized=threading.Event();self.start_gate=threading.Event()
  if not prewarm:self.start_gate.set()
  self.driver=driver;self.check_rest=check_rest
  self.end=threading.Event();self.sample=(monotonic(),ZERO,0)
  self.feedback=None;self.state='上肢准备中';self.failed=False;self.park=False;self.ready=False
  self.thread=threading.Thread(target=self.run)
  self.thread.start()
 def feed(self,values,hold=0,detail=None):
  if type(hold)!=int or not 0<=hold<=63:raise ValueError("保持标记无效")
  if self.failed:raise RuntimeError(self.state)
  self.sample=(monotonic(),sculpt(safe_body(values),detail),hold)
  if hold!=15:self.start_gate.set()
 def expired(self):return self.end.is_set() or monotonic()-self.sample[0]>.30
 def run(self):
  session=self
  class SafeUpper(self.driver):
   def tick(self,values,hold=0):
    base=self.base
    actual=None
    if self.custom:
     actual=self.read()
     session.feedback=tuple(round(x-b,5) for x,b in zip(actual,base))
     for i,k in enumerate(('waist_roll_joint','waist_yaw_joint')):
      if not abs(self.custom[1].get(k,math.nan)-actual[i])<=.055 or abs(self.last[i]-actual[i])>.068:
       raise RuntimeError('腰部反馈不一致')
    values=staged(values,base,self.last,hold,actual)
    w=waist_step(base[:2],self.last[:2],values[:2])
    # Upper.tick uses base[:2] as its fixed waist command. Keep its
    # guarded() checks, dual feedback and per-joint rate limiting intact.
    try:
     self.base=w+tuple(base[2:])
     super().tick(values[2:])
    finally:self.base=base
   def switch(self,mode):
    if mode=='BIPED_CUSTOM_UPPER' and (session.expired() or session.park):
     raise RuntimeError('上肢启动已取消')
    super().switch(mode)
  u=None
  try:
   u=SafeUpper()
   if self.check_rest:
    # Read the controller mode and measured rest pose BEFORE any head
    # servo connection. The SDK's walk_only path returns before switching.
    self.state='检查小熊站姿'
    deadline=monotonic()+5
    while not self.end.is_set():
     subs=u.node.get_subscriptions_info_by_topic(u.topic)
     if any(q.node_name=='mc_ros2_node' and q.topic_type=='aimdk_msgs/msg/JointCommandArray' for q in subs):break
     if monotonic()>=deadline:raise RuntimeError('MC 接收端未就绪')
     self.end.wait(.08)
    if self.end.is_set():return
    u.prepare(walk_only=True)
    self.state='上肢准备中'
   self.initialized.set()
   until=monotonic()+12
   while not self.start_gate.wait(.04):
    if self.end.is_set() or self.park:return
    if monotonic()>until:raise RuntimeError('等待有效姿态超时')
   if self.expired() or self.park:return
   # ROS may report a subscription count before discovery fills in
   # endpoint names. Wait for the verified MC, then run all SDK guards.
   deadline=monotonic()+6
   while monotonic()<deadline:
    if self.expired() or self.park:return
    subs=u.node.get_subscriptions_info_by_topic(u.topic)
    if any(q.node_name=='mc_ros2_node' and q.topic_type=='aimdk_msgs/msg/JointCommandArray' for q in subs):break
    self.end.wait(.10)
   else:raise RuntimeError('MC 接收端未就绪')
   # Allow a brief settling interval before engaging the controller.
   # Every attempt repeats all board checks. Never retry a mode switch.
   until=monotonic()+1.4
   while True:
    if self.expired() or self.park:return
    try:
     u.prepare()
     break
    except RuntimeError as exc:
     if (str(exc) not in ('双臂没有处于站立自然位','上肢仍在运动') or
         getattr(u,'changed',True) or monotonic()>=until):raise
     self.state='等待小熊双臂回稳'
     self.end.wait(.18)
   u.speed=.008
   self.state='上肢跟随';self.ready=True
   start=monotonic()
   while not self.expired():
    stamp,target,hold=self.sample
    if self.park:break
    u.tick(target if stamp>start else ZERO,hold)
    self.end.wait(.010)
   if not self.end.is_set():
    self.state='双臂回位'
    for _ in range(290):
     if self.end.is_set():break
     u.tick(ZERO)
     if max(abs(a-b) for a,b in zip(u.last,u.base))<.001:break
     self.end.wait(.010)
    self.end.wait(.16)
   if not self.park and not self.end.is_set():raise RuntimeError('上肢数据中断')
  except Exception as e:
   self.state='上肢中止 · '+str(e)[:60];self.failed=True
  finally:
   try:
    if u:u.close()
   except Exception:
    self.state='上肢退出未确认，请检查机器人模式';self.failed=True
   self.ready=False
   if not self.failed and not self.end.is_set() and not self.park:
    self.failed=True;self.state='上肢中止 · 等待新数据超时'
   if not self.failed:self.state='上肢已退出'
   self.initialized.set()
   print('ARM RESULT',self.state,flush=True)
 def close(self,park):
  self.park=park
  if not park:self.end.set()
  self.thread.join()
