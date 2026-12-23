"""Hand landmarks in the original camera's pixel coordinates."""
from motion import dist,ears_for_hand
from exhibit import near

def thumb_up(p):
 if len(p)!=21:return False
 palm=dist(p[0],p[9])
 if palm<10:return False
 dx=p[4][0]-p[2][0];dy=p[2][1]-p[4][1]
 if dy<max(.43*palm,1.3*abs(dx)) or not p[4][1]<p[3][1]<p[2][1]:return False
 if p[4][1]+.16*palm>=min(p[k][1] for k in range(5,21)):return False
 for k in (5,9,13,17):
  a,b,c=p[k],p[k+1],p[k+3]
  if dist(c,p[0])>1.38*palm:return False
  if dist(a,c)>.8*(dist(a,b)+dist(b,c)) and dist(c,p[0])>dist(b,p[0]):return False
 return True

def is_like(p,label):
 # A confident different gesture vetoes the geometry fallback.
 name,confidence=label
 if name=='Thumb_Up' and confidence>=.50:
  return p[4][1]<min(p[2][1],p[8][1],p[12][1],p[16][1],p[20][1])-.15*dist(p[0],p[9])
 if name not in ('None','Thumb_Up','') and confidence>=.45:return False
 return thumb_up(p)

def match_wrist(p,wrists,span,size):
 ds=sorted((dist(p[0],w),k) for k,w in wrists.items())
 if not ds or ds[0][0]>max(.85*span,.82*size):return None
 if len(ds)>1 and ds[1][0]-ds[0][0]<.3*span:return None
 return ds[0][1]

def identify(hands,eye,span,wrists,upper,crowd,labels=None,linked=None,markers=None,seen=None):
 votes=set();vs=set()
 for p in hands:
  if len(p)!=21 or span<=0:continue
  size=dist(p[0],p[9])
  if not .16*span<size<2.2*span:continue
  if upper:
   side=match_wrist(p,wrists if linked is None else linked,span,size)
   if not side:continue
   if side in wrists:
    if seen is not None:seen.add(side)
    name,confidence=(labels or {}).get(id(p),('',0))
    hit=ears_for_hand(p,eye,span)
    # Model handles angled/narrow Vs. Require an associated pose wrist
    # even for confident detections, and reject clear contradictory signs.
    if name=='Victory' and confidence>=.60:vs.add(side)
    elif (hit and hit[1]>.24 and
          (name in ('','None','Victory') or confidence<.60)):vs.add(side)
  else:
   if crowd:continue
   side='l' if p[0][0]>eye[0] else 'r'
  if abs(p[9][0]-eye[0])<3.7*span and -1.9*span<p[9][1]-eye[1]<4.6*span:
   if is_like(p,(labels or {}).get(id(p),('',0))):
    votes.add(side)
    if markers is not None:markers[side]=p[4]
 return ('r' if 'r' in votes else 'l' if votes else None),vs

class ThumbHold:
 def __init__(self):
  self.reset();self.blocked=False;self.seen=-1
 def reset(self):
  self.side=None;self.ready=False;self.progress=0;self.count=0
 def cancel(self):
  self.reset();self.blocked=True
 def step(self,side,center,t,enabled):
  if not side or not center:
   if t-self.seen>.22:self.reset()
   if center and t-self.seen>.4:self.blocked=False
   return
  gap=t-self.seen;self.seen=t
  if not enabled or self.blocked:
   self.cancel();return
  if gap>.22 or self.side!=side or not near(self.center,center):
   self.reset();self.side=side;self.center=center;self.start=t
  self.count+=1
  self.progress=min(1.,(t-self.start)/.50,self.count/7)
  self.ready=self.progress>=1

class PawGestures:
 def __init__(self):
  self.start={};self.last={};self.opened=set();self.last_seen={}
 def step(self,vs,visible,t,seen=None):
  if seen is None:seen=visible
  for side in 'lr':
   if t-self.last_seen.get(side,-1)>.22:
    self.opened.discard(side);self.start.pop(side,None)
   if side not in visible:
    self.start.pop(side,None)
    continue
   self.last_seen[side]=t
   if side in vs:
    if t-self.last.get(side,-1)>.12:self.start[side]=t
    self.last[side]=t
    if t-self.start.setdefault(side,t)>=.030:self.opened.add(side)
   elif t-self.last.get(side,-1)>(.10 if side in seen else .22):
    self.opened.discard(side);self.start.pop(side,None)
  return {k:(k in self.opened) for k in visible if k in 'lr'}
