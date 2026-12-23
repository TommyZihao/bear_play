import unittest,math
from test_motion import high
from motion import Mapper
from exhibit import select_person
from app import Studio
class Neck(unittest.TestCase):
 def test_side(self):
  for angle in (-56,0,56):
   span=100*math.cos(math.radians(angle))
   p=[None]*264;p[33]=(500-span/2,300);p[263]=(500+span/2,300)
   self.assertEqual(len(select_person([(0,p)],(.5,.5,.1),1000,600,[angle])),1)
   self.assertFalse(select_person([(0,p)],(.1,.5,.1),1000,600,[angle]))
 def test_live(self):
  s=Studio();s.tab='a';s.active=True
  for mode in ('arms','ears'):
   s.mode=mode
   for axis in ('yawGain','pitchGain'):
    s.issue('a','neckGain',dict(axis=axis,value=2))
    self.assertEqual(s.cfg[axis],2)
    with self.assertRaises(ValueError):s.issue('a','neckGain',dict(axis=axis,value=4))
 def test_range(self):
  def move(**kw):
   m=Mapper()
   for i in range(20):p=m.target(dict(high,yaw=10,pitch=7),high,{},i/30,**kw)
   return p['P'],p['D']
  old=move(yawGain=1,pitchGain=1)
  self.assertLess(move()[0],old[0]);self.assertGreater(move()[1],old[1])
  self.assertEqual(move(),(73,84))
  self.assertEqual(move(neck=False),(90,75))
