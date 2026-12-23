import math,time,unittest,random
from unittest.mock import patch
from app import Studio
from tracking import ArmDirection,ArmTrack,BodyLock
from test_arms import points
from test_motion import high
from arms import staged,offsets,ZERO
from upper import REST

class Stability(unittest.TestCase):
 def test_stable_boundary(self):
  d=ArmDirection()
  for _ in range(8):d.step((.61,.04,.1))
  self.assertEqual(d.mode,'front')
  for _ in range(20):d.step((.31,.31,.3))
  self.assertEqual(d.mode,'diagonal')
  rng=random.Random(123)
  for _ in range(400):
   self.assertEqual(d.step((.31+rng.uniform(-.048,.048),.31+rng.uniform(-.048,.048),0)),'diagonal')
  for _ in range(3):d.step((.03,.55,.1))
  self.assertEqual(d.mode,'side')
  for _ in range(50):self.assertEqual(d.step(None),'side')
 def test_spike(self):
  a=ArmTrack()
  for n in range(20):a.update([(0.,0.,.10)]*2,1+n/30)
  old=list(a.value)
  a.update([(.72,0.,.60),None],1.67)
  self.assertEqual(a.value,old)
  self.assertEqual(a.quality,['held','held'])
  for n in range(21,37):a.update([(.72,0.,.6),None],1+n/30)
  self.assertEqual(a.planes,['front','rest'])
 def test_shoulder_bridge(self):
  p=points();w=points();lock=BodyLock();center=(.5,.2,.12)
  self.assertFalse(lock.measure(p,w,None,1))
  self.assertTrue(all(lock.measure(p,w,center,2)))
  for i in range(1,30):
   self.assertTrue(all(lock.measure(p,w,None,2+i/30)))
   self.assertTrue(lock.body_only)
  self.assertIsNone(lock.measure(p,w,None,3.3))
  self.assertTrue(all(lock.measure(p,w,center,3.4)))
  p[11].visibility=0
  rows=lock.measure(p,w,center,3.43)
  self.assertIsNone(rows[0]);self.assertTrue(rows[1])
  self.assertTrue(lock.partial)
  self.assertFalse(lock.measure(p,w,center,4))
  p[11].visibility=1
  lock.measure(p,w,center,5)
  p[12].x+=.12
  self.assertIsNone(lock.measure(p,w,None,5.03))
 def test_no_recal(self):
  s=Studio();s.issue('a','mode','arms');s.cam=True
  with patch('app.CLOCK',return_value=100):
   for i in range(60):
    t=98+i/30;f=high if i!=19 else None
    s.update_body([(0.,0.,0.)]*2,(0.,0.),t)
    s.natural(f,(0.,0.),t)
    if s.calibrating and (not s.auto or s.auto_rest):s.calibrate(f,(0.,0.),t)
   self.assertEqual(s.cal.base,high)
   s.issue('a','close');s.reset();s.restore()
   self.assertEqual(s.cal.base,high)
   s.issue('a','waist',False);self.assertFalse(s.cal.base)
   s.issue('a','waist',True);self.assertEqual(s.cal.base,high)
   s.tab='b';s.restore();self.assertFalse(s.cal.base)
 def test_board_partial(self):
  s=Studio();s.mode='arms';s.cal.base=high;s.open=True
  s.beat=s.tick=t=time.monotonic();s.lastface=t-.5
  s.body_only=True
  s.update_body([(.13,0,None),(.15,0,.15)],None,t)
  goal=s.desire()
  self.assertEqual(goal['hold'],12+32)
  last=tuple(a+b for a,b in zip(REST,(.01,.02,0,0,0,0,0,0,0,-.42)))
  d=staged(goal['arms'],REST,last,goal['hold'])
  self.assertAlmostEqual(d[9],-.42);self.assertLess(d[6],-.06)
  self.assertEqual(d[:2],(.01,.02))
  s.high=True;self.assertEqual(s.desire()['hold'],14)
  s.body_only=False;self.assertEqual(s.desire()['hold'],15)
  s.beat-=1;self.assertEqual(s.desire(),'stop')
