"""Pure mapping. Camera landmarks are unmirrored, dimensions in source pixels."""
from statistics import median
from math import hypot, degrees, atan2, exp
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from bear import HOME,BOUNDS,check,check_smile
def clip(x,a=-1,b=1):return min(b,max(a,x))
def pos(x):return clip(x,0,1)
def dist(a,b):return hypot(a[0]-b[0],a[1]-b[1])
def drive(x,scale,dead=0):
 return (1 if x>0 else -1)*pos((abs(x)-dead)/scale)
def signals(p,blend,mat):
 # 33 and 263 are the outer eye corners. Use eye-aligned distances to handle roll.
 a,b=p[33],p[263];unit=max(1,dist(a,b))
 def y(i):return ((p[i][1]-a[1])*(b[0]-a[0])-(p[i][0]-a[0])*(b[1]-a[1]))/(unit*unit)
 def heights(eye,inner,outer):return (y(eye)-y(inner),y(eye)-y(outer))
 ri,ro=heights(133,107,70);li,lo=heights(362,336,300)
 out={'ri':ri,'ro':ro,'li':li,'lo':lo,'gap':dist(p[13],p[14])/unit,'jaw':blend['jawOpen'],
      'width':dist(p[61],p[291])/unit,'pitch':degrees(atan2(mat[1,2],hypot(mat[0,2],mat[2,2]))),
      'yaw':degrees(atan2(mat[0,2],mat[2,2]))}
 for c,n in [('l','Left'),('r','Right')]:
  out[c+'up']=blend['browOuterUp'+n];out[c+'down']=blend['browDown'+n]
  out[c+'lip']=blend['mouthSmile'+n]-blend['mouthFrown'+n]*1.4
 return out
def ears_for_hand(p,eye,span,held=False):
 # Measure extension along the palm axis, independent of camera position and roll.
 if len(p)!=21 or span<=0:return None
 x,y=p[9];dx=(x-eye[0])/span
 palm=dist(p[0],p[9])
 if not max(7,.13*span)<palm<2.4*span:return None
 def curl(k):
  a,b,c=p[k],p[k+1],p[k+3]
  return dist(a,c)/max(1,dist(a,b)+dist(b,c))
 straight=min(curl(5),curl(9))
 ax,ay=(x-p[0][0])/palm,(y-p[0][1])/palm
 rise=min(((p[k][0]-x)*ax+(p[k][1]-y)*ay)/palm for k in (8,12))
 gap=dist(p[8],p[12])/palm
 folded=all(dist(p[k+3],p[0]) < 1.32*palm or curl(k)<.81 for k in [13,17])
 if not folded or rise<(.02 if held else .37) or (not held and gap<.24) or straight<(.38 if held else .77):return None
 openness=pos(min((gap-.225)/.31,(straight-.67)/.26,(rise-.17)/.52))
 return ('l' if dx>0 else 'r',openness)

class Ears:
 def __init__(self):self.memo={};self.first={};self.last={}
 def track(self,hands,center,span,now,wrists=None):
  # In arm mode associate by visible pose wrist, including crossed hands.
  # Otherwise follow a continuous hand across the midline.
  seen=set()
  for hand in hands:
   if len(hand)!=21:continue
   anchors=wrists or {}
   if anchors:
    side=min(anchors,key=lambda k:dist(hand[0],anchors[k]))
    if dist(hand[0],anchors[side])>max(1.55*span,1.35*dist(hand[0],hand[9])):
     side='l' if hand[0][0]>center[0] else 'r'
     if side in anchors:continue
   else:
    side='l' if hand[0][0]>center[0] else 'r'
    close=[k for k,(t,pt) in self.last.items() if now-t<.18 and dist(pt,hand[0])<.80*span]
    if close:side=min(close,key=lambda k:dist(hand[0],self.last[k][1]))
   if side in seen:continue
   hit=ears_for_hand(hand,center,span,side in self.memo)
   if not hit:continue
   self.last[side]=(now,hand[0]);seen.add(side)
   born=self.first.setdefault(side,now)
   if side in self.memo or hit[1]>.72 or now-born>=.024:self.memo[side]=(now,hit[1])
  self.first={k:v for k,v in self.first.items() if k in seen}
  self.memo={k:v for k,v in self.memo.items() if now-v[0]<.070}
  return {k:v[1] for k,v in self.memo.items()}
class Calibrate:
 def __init__(self):
  self.buf=[];self.base=None;self.hint='';self.wait_lips=False;self.closed=[];self.mouth_open=False
 def refine_lips(self,f,t):
  if not self.wait_lips or not self.base:return
  if f is None or f['gap']>.045 or f['jaw']>.14 or abs(f['yaw'])>16 or abs(f['pitch'])>20:
   self.closed=[];return
  self.closed=[v for v in self.closed if t-v[0]<.30]+[(t,f)]
  if len(self.closed)>=4:
   for k in ('gap','jaw'):self.base[k]=median(v[k] for _,v in self.closed)
   self.wait_lips=False;self.closed=[]
 def feed(self,f,t,upper=False):
  self.hint=''
  if f is None or abs(f['yaw'])>16 or abs(f['pitch'])>20 or (not upper and f['gap']>.075):
   self.hint='请正对镜头' if f is None or abs(f['yaw'])>16 else '请平视镜头' if abs(f['pitch'])>20 else '请轻轻闭嘴'
   self.buf=[];return 0
  self.buf.append((t,f))
  self.buf=[v for v in self.buf if t-v[0]<1.8]
  for k,tol in [('yaw',6),('pitch',6),('li',.05),('ri',.05)]:
   a=[v[k] for _,v in self.buf]
   if upper and len(a)>=8:a=sorted(a)[1:-1]
   if max(a)-min(a)>tol:
    self.hint='头部保持不动' if k in ('yaw','pitch') else '请放松眉毛'
    self.buf=[(t,f)];return 0
  done=min((t-self.buf[0][0])/1.05,len(self.buf)/10,1)
  if upper and done<1:
   self.mouth_open=f['gap']>(.045 if self.mouth_open else .065)
   if self.mouth_open:self.hint='请轻轻闭嘴'
  if done>=1:
   self.base={k:median(v[k] for _,v in self.buf) for k in f}
   if upper:
    # Speech is independent of the arm/torso neutral. Never store an
    # open vowel as the closed-mouth reference.
    quiet=[v for _,v in self.buf if v['gap']<=.045 and v['jaw']<=.14]
    self.wait_lips=len(quiet)<4
    for k,default in [('gap',.015),('jaw',.03)]:
     self.base[k]=default if self.wait_lips else median(v[k] for v in quiet)
  return done
def expressive(value,dead,span,sensitivity,gain):
 # Fixed neutral band, short travel to saturation. Smooth first steps near zero.
 u=drive(value,span,dead)*sensitivity*gain
 v=min(1.,abs(u))
 return (-1 if u<0 else 1)*v*v*(3.-2.*v)

def endpoint(channel,amount):
 center=HOME[channel]
 return center+abs(amount)*(BOUNDS[channel][int(amount>0)]-center)

class Mapper:
 def __init__(self):self.last=dict(HOME);self.held={};self.t=None
 def target(self,f,base,hands,t,mirror=True,gain=1,neck=True,arm_folds=None,expression=3.5,yawGain=1.8,pitchGain=1.6):
  dt=.05 if self.t==None else clip(t-self.t,.005,.15)
  self.t=t
  d={k:f[k]-base[k] for k in base}
  p=dict(HOME)
  opening=drive(.68*d['gap']+.32*d['jaw']*.50,.155,.012)
  p['M']=40+120*pos(opening*gain)**.83
  for side,inner,outer,mouth,ear in [('l','F','G','A','E'),('r','W','S','U','X')]:
   src=({'l':'r','r':'l'}[side] if mirror else side)
   up=d[src+'up'];down=d[src+'down']
   bi=expressive(d[src+'i']-.035*down,.008,.081,expression,gain)
   bo=expressive(d[src+'o']+.045*up-.022*down,.009,.088,expression,gain)
   p[inner]=endpoint(inner,bi)
   p[outer]=endpoint(outer,-bo)
   smile=expressive(.85*d[src+'lip']+.65*d['width'],.026,.47,expression,gain)
   if p['M']>40:smile=max(smile,.34+.55*opening)
   p[mouth]=endpoint(mouth,(-1 if side=='l' else 1)*smile)
   # Just before a V the ear briefly folds, then springs upright. At rest the
   # real ears are already fully up, so this onset makes a straight V visible.
   if arm_folds is not None:
    # Per-hand V takes priority over the arm-driven fallback.
    fold=1-hands[src] if src in hands else arm_folds.get(src,0.)
    if src in hands:
     # A V at rest should be visible even if the ear is upright already.
     born=self.held.setdefault(src,t)
     fold=max(fold,pos((.16-(t-born))/.06))
    else:self.held.pop(src,None)
    p[ear]=HOME[ear]+(-1 if side=='l' else 1)*50*pos(fold)
   elif src in hands:
    self.held.setdefault(src,t)
    folded=max(pos(1-hands[src]),pos((.18-(t-self.held[src]))/.06))
    p[ear]=HOME[ear]+(-1 if side=='l' else 1)*50*folded
   else:self.held.pop(src,None)
  if neck:
   p['P']=90+(1 if not mirror else -1)*17*clip(gain*drive(d['yaw'],15/yawGain,1.4))
   p['D']=75+(9 if d['pitch']>0 else 8)*clip(gain*drive(d['pitch'],9/pitchGain,1.0))
  for k,v in p.items():
   tau=.020 if k in 'DP' else .016 if k in 'MEX' else .031
   self.last[k]+=(1-exp(-dt/tau))*(v-self.last[k])
  cmd={k:round(clip(v,*BOUNDS[k])) for k,v in self.last.items()}
  if cmd['M']<43:cmd['M']=40
  if cmd['M']>40:cmd['A']=min(cmd['A'],82);cmd['U']=max(cmd['U'],128)
  check(cmd);check_smile(cmd)
  return cmd
