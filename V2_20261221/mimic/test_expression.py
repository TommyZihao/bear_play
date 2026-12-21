import unittest
from test_motion import high
from motion import HOME,BOUNDS,Mapper
from follower import Trajectory

class StageFace(unittest.TestCase):
 def test_tiny_motion(self):
  for mirror in (False,True):
   m=Mapper()
   f=dict(high,li=.223,lo=.205,llip=.20)
   for i in range(15):out=m.target(f,high,{},i/30,mirror=mirror)
   self.assertEqual(out,dict(HOME,W=132,S=46,U=160) if mirror else dict(HOME,F=132,G=46,A=44))
   for i in range(15,30):out=m.target(high,high,{},i/30,mirror=mirror)
   self.assertEqual(out,HOME)
 def test_frown_and_smile(self):
  m=Mapper()
  f=dict(high,li=.15,lo=.13,ri=.15,ro=.13,llip=-.21,rlip=-.21)
  for i in range(12):out=m.target(f,high,{},i/30)
  self.assertEqual(out,dict(HOME,F=68,W=68,G=154,S=154,A=119,U=89))
  for i in range(12,60):
   out=m.target(dict(f,gap=.15),high,{},i/30)
   self.assertTrue(out['M']>40 and out['A']<90 and out['U']>120)
 def test_quiet(self):
  m=Mapper()
  for i in range(50):
   d=(-1)**i
   f=dict(high,li=.19+d*.006,ro=.17-d*.008,llip=.02*d)
   self.assertEqual(m.target(f,high,{},i/30,expression=5.),HOME)
 def test_reaches_at_rate(self):
  m=Mapper();traj=Trajectory();old=HOME.copy()
  for i in range(25):
   t=i*.1
   goal=m.target(dict(high,li=.223,lo=.205,llip=.2),high,{},t)
   diff=traj.plan(old,goal,t)
   traj.sent(diff,t,350);old.update(diff)
  self.assertEqual(old,dict(HOME,W=132,S=46,U=160))
