"""Mac-side 3D upper-body observations and persistent per-joint state."""
import math
from types import SimpleNamespace

REST_ARM=(0.,0.,0.)
# BGR. Anatomical left (front/side), right (front/side).
ARM_COLORS=(((255,161,36),(211,81,167)),((25,161,255),(108,66,247)))

def wrist_lift(points,k,row):
 if row is None or row[2] is None:return None
 s,w=points[11+k],points[15+k]
 width=math.hypot(points[11].x-points[12].x,points[11].y-points[12].y)
 if width<=.08 or not visible(w,.5):return None
 height=(s.y-w.y)/width
 v=clamp((height-.035)/.30)
 return v*v*(3-2*v)

def clamp(x,lo=0.,hi=1.):
 return max(lo,min(hi,x))

def visible(p,threshold):
 return p.visibility>=threshold and .003<p.x<.997 and .003<p.y<.997

def vec(a,b):
 return b.x-a.x,b.y-a.y,b.z-a.z

def dot(a,b):
 return sum(x*y for x,y in zip(a,b))

def unit(v,minimum=.085,maximum=.60):
 length=math.hypot(*v)
 if not minimum<length<maximum:return None
 return tuple(x/length for x in v)

def arm_observations(points,world,center,held=(False,False)):
 """Return measured (forward, outward, flexion) with missing axes as None.
 MediaPipe world axes point right/down/away from camera. Rotate into the
 performer's shoulder frame first so turning does not look like a lift.
 """
 if not center or len(points)!=33 or len(world)!=33:return None
 if not math.hypot(points[0].x-center[0],points[0].y-center[1])<=max(.045,center[2]*.85):return None
 if not all(visible(p,.48 if any(held) else .58) for p in points[11:13]):return None
 if points[11].x-points[12].x<(.085 if any(held) else .105):return None
 side=unit(vec(world[12],world[11]),.13,.72)
 if not side or side[0]<.46:return None
 forward=unit((side[2],0.,-side[0]),.4,1.1)
 if not forward:return None
 down=(forward[2]*side[1],forward[0]*side[2]-forward[2]*side[0],-forward[0]*side[1])
 shoulder_width=math.hypot(points[11].x-points[12].x,points[11].y-points[12].y)
 out=[]
 for n,sign in enumerate((1,-1)):
  i=11+n
  threshold=.43 if held[n] else .58
  upper=unit(vec(world[i],world[i+2]))
  if not upper or not visible(points[i+2],threshold):
   out.append(None);continue
  reach=dot(upper,forward)
  lateral=sign*dot(upper,side)
  vertical=dot(upper,down)
  # Projected arm length drops as an elbow points towards the lens.
  # Only use this cue when facing the camera, never invent forward depth
  # from a bent wrist or a shortened image segment alone.
  dx=points[i+2].x-points[i].x
  dy=points[i+2].y-points[i].y
  if abs(side[2])<.42 and abs(side[1])<.32:
   extent=math.hypot(dx,dy)/shoulder_width
   outward=sign*dx/shoulder_width
   confidence=clamp((.42-abs(side[2]))/.22)*clamp((.32-abs(side[1]))/.16)
   front=clamp((.43-extent)/.23)*clamp((reach-.23)/.32)*confidence
   wide=clamp((outward-.45)/.22)*clamp((lateral-.37)/.36)*confidence
   reach=max(reach,.82*(1-extent)*front)*(1-.72*wide)
   lateral=max(lateral,min(1.,outward)*wide)*(1-.78*front)
  # Separate the elevation angle from the plane of elevation. Small depth
  # noise near a horizontal side lift must not yield a full forward lift.
  p=max(0.,reach-.135)
  r=max(0.,lateral-.155)
  p,r=max(0.,p-.18*r),max(0.,r-.18*p)
  length=math.hypot(p,r)
  if vertical<-.35 and length<.12 and visible(points[i+4],threshold) and points[i+4].y<points[i].y:
   # Near vertical the plane is ambiguous. Prefer an outward path.
   r=length=.30;p=0.
  if vertical<.08 and length<.12:
   out.append(None);continue
  angle=min(math.pi/2,math.atan2(length,max(0.,vertical)))
  pitch=min(.73,.53*angle*p/max(1e-6,length))
  roll=min(.62,.50*angle*r/max(1e-6,length))
  fore=unit(vec(world[i+2],world[i+4]))
  flex=None
  if fore and visible(points[i+4],threshold):
   flex=min(.65,max(0.,math.acos(clamp(dot(upper,fore),-1.,1.))-.20)*.48)
  out.append((pitch,roll,flex))
 return out

class BodyLock:
 """Associate a visible face with a shoulder pair. Never acquire on a hidden face."""
 def __init__(self):
  self.pair=None;self.axis=None;self.verified=-math.inf
  self.last=-math.inf;self.full=-math.inf;self.good=[-math.inf]*2
  self.body_only=False;self.partial=False
 def measure(self,points,world,center,t):
  self.body_only=False;self.partial=False
  if not points or not world or len(points)!=33 or len(world)!=33:return None
  p=list(points);w=list(world)
  live=self.pair is not None and 0<=t-self.last<.23
  valid=[visible(q,.47 if live else .58) for q in p[11:13]]
  if not any(valid):return None
  if not all(valid):
   # Only borrow the shoulder axis for the visible side, never its hidden arm.
   if not center or not live or t-self.full>.48:return None
   j=valid.index(True);i=1-j
   shoulder=p[11+j];anchor=self.pair[j]
   if math.hypot(shoulder.x-anchor[0],shoulder.y-anchor[1])>.055:return None
   dx,dy=[a-b for a,b in zip(self.pair[i],anchor)]
   p[11+i]=SimpleNamespace(x=shoulder.x+dx,y=shoulder.y+dy,visibility=1.)
   xyz=[getattr(w[11+j],a)+(1-2*i)*v for a,v in zip('xyz',self.axis)]
   w[11+i]=SimpleNamespace(x=xyz[0],y=xyz[1],z=xyz[2])
   self.partial=True
  pair=tuple((q.x,q.y) for q in p[11:13])
  width=math.dist(*pair)
  if center is None:
   if not live or t-self.verified>1.25 or min(q.visibility for q in p[11:13])<.72:return None
   if max(math.dist(a,b) for a,b in zip(pair,self.pair))>min(.047,.23*width):return None
   if not .82<width/math.dist(*self.pair)<1.22:return None
   axis=unit(vec(w[12],w[11]),.13,.72)
   if not axis or dot(axis,unit(self.axis,.13,.72))<.91:return None
   # Pose is uninterrupted and still aligned with the same shoulders.
   center=(p[0].x,p[0].y,.12*width)
   self.body_only=True
  elif live:
   # Wider margin for an already associated face turning in profile.
   center=(*center[:2],max(center[2],min(.095,width*.40)))
  rows=arm_observations(p,w,center,[t-v<.5 for v in self.good])
  if not rows:return None
  for k in range(2):
   if not valid[k]:rows[k]=None
   if rows[k]:self.good[k]=t
  if not any(rows):return None
  if not self.partial:
   self.pair=pair;self.axis=vec(w[12],w[11]);self.full=t
  if not self.body_only:self.verified=t
  self.last=t
  return rows

class ArmDirection:
 """One classification for both preview colour and labels. No motor delay."""
 def __init__(self):
  self.mode='rest';self.pending=None;self.count=0
 def step(self,row):
  if row is None:self.count=0;return self.mode
  p,r,e=row
  level=max(p,r)
  if level<(.075 if self.mode in ('front','side','diagonal') else .145):
   new='bend' if e>(.14 if self.mode=='bend' else .24) else 'rest'
  elif p>1.52*r:new='front'
  elif r>1.52*p:new='side'
  elif self.mode=='front' and p>1.09*r:new='front'
  elif self.mode=='side' and r>1.09*p:new='side'
  else:new='diagonal'
  self.count=self.count+1 if self.pending==new else 1
  self.pending=new
  if self.count>=(5 if new in ('rest','diagonal') else 3):self.mode=new
  return self.mode

class ArmTrack:
 """Smooth small variations, follow deliberate changes, never extrapolate."""
 def __init__(self):
  self.value=[REST_ARM,REST_ARM]
  self.seen=[-math.inf]*2
  self.wrist=[-math.inf]*2
  self.quality=['lost','lost']
  self.directions=[ArmDirection(),ArmDirection()]
  self.planes=['rest','rest'];self.raised=[False,False];self.suspect=[None,None]
  self.accepted=[None,None]
  self.last=None;self.lift=[0.,0.];self.high_count=[0,0]
 def held(self,ts):
  return tuple(ts-v<.14 for v in self.seen)
 def update(self,raw,ts,lift=(None,None)):
  dt=.033 if self.last is None else clamp(ts-self.last,.005,.10)
  self.last=ts
  for i,row in enumerate(raw or (None,None)):
   old=self.value[i]
   if row and (len(row)!=3 or any(v is not None and not math.isfinite(v) for v in row)):row=None
   # Reject isolated depth spikes. A sustained fast change passes on frame two.
   if row and ts-self.seen[i]<.22 and max(abs(v-a) for v,a in zip(row,old) if v is not None)>.34:
    # A sustained jump already confirmed by two observations must not
    # become a new spike while the rate-limited output is catching up.
    prev=self.suspect[i] or self.accepted[i]
    if prev is None or any(v is not None and (a is None or abs(v-a)>.20) for v,a in zip(row,prev)):
     self.suspect[i]=row;self.accepted[i]=None;self.quality[i]='held';continue
   self.suspect[i]=None
   self.accepted[i]=row
   if row is None:
    self.directions[i].step(None)
    self.quality[i]='held' if math.isfinite(self.seen[i]) else 'lost'
    self.high_count[i]=0
    continue
   else:
    self.seen[i]=ts
    if row[2] is not None:
     self.wrist[i]=ts;self.quality[i]='full';target=row
    else:
     self.quality[i]='elbow'
     self.high_count[i]=0;target=row[:2]+(old[2],)
   def blend(a,b):
    # Use a continuous, speed-adaptive low-pass with a bounded first step.
    if abs(a-b)<.012 and .012<b<.60:return a
    gap=abs(a-b)
    tau=.024+.105*math.exp(-gap/.079) if gap<.045 else .016+.064*math.exp(-(gap-.045)/.036)
    return a+clamp((1-math.exp(-dt/tau))*(b-a),-6.*dt,6.*dt)
   self.value[i]=tuple(blend(a,b) for a,b in zip(old,target))
   self.planes[i]=self.directions[i].step(self.value[i])
   v=lift[i] if row[2] is not None else None
   self.high_count[i]=self.high_count[i]+1 if v else 0
   if v is not None and (v<=self.lift[i] or self.high_count[i]>=2):
    self.lift[i]=blend(self.lift[i],v)
   self.raised[i]=self.lift[i]>(.23 if self.raised[i] else .47)
  if not any(map(math.isfinite,self.seen)):return None
  return list(self.value)

def arm_ears(pair):
 """Fold the matching ear more on a side lift than on a forward lift."""
 if not pair:return {}
 out={}
 for k,(p,r,e) in zip(('l','r'),pair):
  amount=math.hypot(.75*p/.73,r/.62)+.27*e/.65
  out[k]=clamp((amount-.105)/.86)
 return out

def inward_reach(points,k,row):
 """Continuous inward forearm component in shoulder-width units."""
 if not row or row[2] is None:return None
 shoulder,elbow,wrist=(points[i+k] for i in (11,13,15))
 width=points[11].x-points[12].x
 if width<.08 or not visible(wrist,.5):return None
 sign=1-2*k
 inward=sign*(elbow.x-wrist.x)/width
 outside=sign*(elbow.x-shoulder.x)/width
 height=(shoulder.y-wrist.y)/width
 # A raised open palm or two fingers near a temple is not by itself a salute.
 return (clamp((inward-.08)/.26)*clamp((outside-.18)/.22)*
         clamp((height-.02)/.24)*clamp((row[2]-.29)/.23))

def low_reach(points,world,k,row):
 """Low elbow-out, wrist-in motion in the torso frame. Ignore fists alone."""
 if not row or row[2] is None:return None
 i=11+k
 s,e,w=points[i],points[i+2],points[i+4]
 if not all(visible(q,.50) for q in (s,e,w)):return None
 axis=vec(world[12],world[11])
 side=unit(axis,.13,.72)
 width=math.hypot(points[11].x-points[12].x,points[11].y-points[12].y)
 if not side or width<.08:return None
 sign=1-2*k
 size=math.hypot(*axis)
 upper=vec(world[i],world[i+2]);fore=vec(world[i+2],world[i+4])
 # Trust 3D more when the shoulders turn. Projection alone hides the far elbow.
 lateral=-sign*dot(fore,side)/size
 projected=sign*(e.x-w.x)/width
 weight=.42*clamp(1-abs(side[2])/.45)
 inward=lateral+weight*(projected-lateral)
 outward=sign*dot(upper,side)/size
 below=(world[i+4].y-world[i].y)/size
 if not all(math.isfinite(v) for v in (inward,outward,below)):return None
 return (clamp((inward-.055)/.12)*clamp((outward-.055)/.12)*
         clamp((below-.38)/.32)*clamp((1.52-below)/.27)*
         clamp((row[2]-.13)/.18)*clamp((.40-row[0])/.16)*
         clamp((.425-row[1])/.18))
