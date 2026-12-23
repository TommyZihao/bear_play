import unittest,math,random,time
from types import SimpleNamespace as Point
from arms import estimate,torso,waist_target,waist_step,offsets,safe_body,ArmSession,ZERO
from app import Studio
from upper import REST,guarded
from test_motion import high

def points():
 p=[Point(x=.5,y=.2,z=0,visibility=1) for _ in range(33)]
 for i in range(6):
  p[11+i]=Point(x=.7 if i%2==0 else .3,y=.35+.22*(i//2),z=0,visibility=1)
 return p
class Tests(unittest.TestCase):
 def test_direction(self):
  p=points();c=(.5,.21,.12)
  self.assertEqual(offsets(estimate(p,p,c),False),ZERO[2:])
  p[13].x=.91;p[13].y=.35;p[15].x=.91;p[15].y=.13
  a=estimate(p,p,c)
  self.assertGreater(offsets(a,False)[1],.5)
  self.assertLess(offsets(a,True)[5],-.5)
  self.assertLess(offsets(a,True)[7],-.5)
  self.assertIsNone(estimate(p,p,(.1,.2,.1)))
  p[13].visibility=.1
  self.assertIsNone(estimate(p,p,c))
 def test_anatomical_right_default(self):
  from upper import NAMES
  p=points()
  p[14].x=.09;p[14].y=.35;p[16].x=.09;p[16].y=.13
  s=Studio()
  s.issue('test','mode','arms')
  s.open=s.face=True;s.tick=s.beat=s.lastface=time.monotonic();s.cal.base=high
  s.update_body(estimate(p,p,(.5,.21,.12)),(0,0),s.tick)
  def moving_sides():
   return {k.split('_')[0] for k,v in zip(NAMES,s.desire()['arms']) if abs(v)>.01}
  self.assertEqual(moving_sides(),{'right'})
  s.issue('test','settings',dict(s.cfg,mirror=True))
  self.assertEqual(moving_sides(),{'left'})
  s.issue('test','mode','ears')
  self.assertTrue(s.cfg['mirror'])
  s.issue('test','mode','arms')
  self.assertFalse(s.cfg['mirror'])
  s.open=False
  s.issue('test','settings',dict(s.cfg,mirror=True))
  self.assertFalse(s.issue('refresh','beat')['cfg']['mirror'])
 def test_turn(self):
  p=points();p[11].z=.13;p[11].y=.24
  a=torso(p,p);self.assertTrue(all(x>0 for x in a))
  self.assertEqual(waist_target(a,a,True),(0,0))
  self.assertTrue(all(x<0 for x in waist_target(a,(0,0),True)))
  for bad in ([math.nan],[math.inf]*10,[0,.1]+[0]*8,[0]*9+[.8]):
   with self.assertRaises(ValueError):safe_body(bad)
 def test_sweep(self):
  rnd=random.Random(123);w=REST[:2]
  for _ in range(2000):
   a=[[rnd.random()*x for x in [.73,.62,.65]] for side in range(2)]
   d=safe_body(waist_target([rnd.uniform(-1,1),rnd.uniform(-1,1)],(0,0),True)+offsets(a,True))
   out=waist_step(REST[:2],w,d[:2]);guarded(out+REST[2:],d[2:])
   self.assertLessEqual(max(abs(out[i]-w[i]) for i in (0,1)),.001301)
   w=out
 def test_modes(self):
  s=Studio();self.assertEqual(s.mode,'ears')
  s.issue('test','mode','arms');s.issue('test','waist',True)
  s.face=s.open=True;s.tick=s.beat=s.lastface=time.monotonic();s.cal.base=high
  self.assertFalse(s.can_start())
  s.update_body([(0,0,0)]*2,(0,0),s.tick);s.armzero=s.tick-1
  self.assertTrue(s.can_start());s.active=True
  self.assertEqual(s.desire()['arms'],ZERO)
  with self.assertRaises(ValueError):s.issue('test','mode','ears')
  s.armtime-=.3;self.assertEqual(s.desire()['hold'],3)
  s.active=False;s.issue('test','mode','ears')
  self.assertFalse(s.waist);self.assertFalse(s.can_start())
 def test_prewarm_no_takeover(self):
  events=[]
  class Driver:
   def prepare(self):events.append('prepare')
   def close(self):events.append('close')
  session=ArmSession(Driver,prewarm=True)
  try:
   self.assertTrue(session.initialized.wait(1))
   session.feed(ZERO,15)
   self.assertFalse(session.start_gate.is_set())
  finally:session.close(False)
  self.assertEqual(events,['close'])
 def test_worker(self):
  frames=[]
  class Dummy:
   topic="test"
   node=Point(get_subscriptions_info_by_topic=lambda topic:[Point(node_name="mc_ros2_node",topic_type="aimdk_msgs/msg/JointCommandArray")])
   def prepare(self):self.base=self.last=REST;self.custom=None
   def tick(self,d):
    self.last=guarded(self.base,d)
    frames.append(self.last)
   def close(self):frames.append('end')
  s=ArmSession(Dummy,prewarm=True)
  self.assertTrue(s.initialized.wait(1))
  try:
   for _ in range(5):
    s.feed((.01,.02,-.1,0,0,0,0,0,0,0))
    time.sleep(.02)
  finally:s.close(True)
  self.assertFalse(s.failed);self.assertTrue(any(row[1]>.002 for row in frames[:-1]))
  for v,r in zip(frames[-2],REST):self.assertAlmostEqual(v,r)
 def test_lift_envelope(self):
  from arms import staged
  rnd=random.Random(423)
  for _ in range(1800):
   base=tuple(v+rnd.uniform(-.105,.105) if i>=2 else v for i,v in enumerate(REST))
   pair=[[rnd.random()*x for x in (.73,.62,.65)] for _ in range(2)]
   goal=safe_body(ZERO[:2]+offsets(pair,True,[rnd.random(),rnd.random()]))
   guarded(base,goal[2:])
   self.assertEqual(staged(goal,base,base,15),ZERO)
  for bad in [(-.85,.1,0,0),(0,.2,.62,0),(-1.2,1,.62,-.9)]:
   with self.assertRaises(ValueError):safe_body((0,0)+bad+ZERO[6:])
  last=REST
  for target in (ZERO[:2]+offsets([(.6,.3,.64)]*2,False,(1.,1.)),ZERO):
   for _ in range(290):
    d=staged(target,REST,last,0,last)
    desired=guarded(REST,d[2:])
    last=tuple(x+min(.008,max(-.008,y-x)) for x,y in zip(last,desired))
    self.assertEqual(staged(target,REST,last,15),tuple(a-b for a,b in zip(last,REST)))
    if last[2]<-.74:self.assertGreater(last[3]-REST[3],.45)
   for a,b in zip(last,guarded(REST,target[2:])):self.assertAlmostEqual(a,b)
