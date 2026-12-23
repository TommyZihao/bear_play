import math, time, unittest, random
from app import Studio
from arms import ZERO, sculpt, safe_body, staged, offsets, waist_target
from upper import REST, guarded
from motion import Ears, Mapper
from tracking import inward_reach
from test_arms import points
from test_motion import high

def hand(x,y,angle=0,spread=16,palm=False):
 p=[(0,0)]*21
 for i,dx in ((5,-6),(9,0),(13,6),(17,10)):
  p[i]=(dx,-20)
  p[i+1]=(dx,-28)
  p[i+3]=((-1 if i==5 else 1)*spread/2,-40) if i<13 else (dx,-40 if palm else -10)
 return [(x+a*math.cos(angle)-b*math.sin(angle),y+a*math.sin(angle)+b*math.cos(angle)) for a,b in p]

class FollowPose(unittest.TestCase):
 def test_hands(self):
  for x,y in [(500,330),(65,395),(820,250),(495,118)]:
   for angle in [0,math.pi/2,math.pi,-.85]:
    args=((480,140),48)
    e=Ears()
    self.assertFalse(e.track([hand(x,y,angle,palm=True)],*args,.9))
    a=e.track([hand(x,y,angle)],*args,1.)
    self.assertEqual(a,{'l' if x>480 else 'r':1.})
    self.assertEqual(list(e.track([hand(x,y,angle,2)],*args,1.04).values()),[0.])
    self.assertFalse(e.track([],*args,1.2))
  self.assertEqual(Ears().track([hand(640,280)],(480,140),48,1,{'r':(640,281),'l':(320,292)}),{'r':1.})
 def test_ear_at_rest(self):
  m=Mapper()
  def update(t):
   return m.target(high,high,{'r':1.},t,arm_folds={'r':0})['E']
  self.assertLess(update(1),65)
  self.assertEqual(update(1.25),110)
 def test_inward(self):
  p=points();p[13].x=.945;p[13].y=.35;p[15].y=.16
  self.assertEqual(inward_reach(p,0,(0,.62,.6)),1)
  p[15].x=.955
  self.assertEqual(inward_reach(p,0,(0,.62,.6)),0)
 def test_waist_and_sides(self):
  s=Studio();s.issue('test','mode','arms');s.issue('test','settings',dict(s.cfg,mirror=True));s.waist=s.high=True;s.cal.base=high;s.neutral=(0.,0.)
  for i in range(30):s.update_body([(0.,0.,0.),(.10,.62,.65)],(0.,.071),1+i/30,[0,1],[0,1])
  self.assertLess(s.trunk[1],-.006)
  self.assertTrue(s.cfg['mirror'])
  self.assertLess(s.arm_targets()[3],-1.18)
  self.assertLess(s.arm_targets()[2],0)
  s.issue('test','settings',dict(s.cfg,mirror=False))
  self.assertGreater(s.arm_targets()[6],0)
  self.assertLess(s.arm_targets()[7],-1.18)
  self.assertGreater(s.trunk[1],.006)
  self.assertEqual(waist_target((.01,.02),(0.,0.),True),(0.,0.))
  s.active=True
  with self.assertRaises(ValueError):s.issue('test','settings',dict(s.cfg,mirror=True))
 def test_stage(self):
  d=safe_body(ZERO[:2]+offsets([(.1,.62,.65)]*2,False,(1.,1.)))
  highpose=sculpt(d,[(1,0,0)]*2)
  last=REST
  for target in [highpose,ZERO]:
   for i in range(340):
    q=staged(target,REST,last,0,last)
    cmd=guarded(REST,q[2:])
    last=tuple(x+max(-.008,min(.008,y-x)) for x,y in zip(last,cmd))
    if last[5]-REST[5]<-.96:
     self.assertGreater(last[3]-REST[3],.90)
     self.assertLess(last[2]-REST[2],-.90)
    self.assertEqual(staged(target,REST,last,15),tuple(a-b for a,b in zip(last,REST)))
   for x,y in zip(last,guarded(REST,target[2:])):self.assertAlmostEqual(x,y)
 def test_bounds(self):
  rng=random.Random(12)
  for _ in range(1000):
   base=tuple(x+rng.uniform(-.105,.105) if i>=2 else x for i,x in enumerate(REST))
   raw=[tuple(rng.random()*j for j in (.73,.62,.65)) for _ in range(2)]
   d=safe_body(ZERO[:2]+offsets(raw,True,[rng.random(),rng.random()]))
   new=sculpt(d,[[rng.random() for _ in range(3)] for i in range(2)])
   guarded(base,new[2:])
  for a in (1.1,-.1,math.nan,True):
   with self.assertRaises(ValueError):sculpt(ZERO,[(a,0,1)]*2)
