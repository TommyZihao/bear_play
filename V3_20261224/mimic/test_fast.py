from test_motion import high
from motion import Mapper,HOME
from follower import Trajectory
from bear import Driver
import unittest,random
class Fast(unittest.TestCase):
 def test_bounds(self):
  rng=random.Random(73);m=Mapper();p=Trajectory();old=HOME.copy();t=1
  for i in range(2500):
   t+=rng.uniform(.093,.18)
   goal=m.target(dict(high,pitch=rng.uniform(-24,24),yaw=rng.uniform(-45,45),gap=rng.random()*.2),high,{'l':rng.random(),'r':rng.random()},t)
   diff=p.plan(old,goal,t,rapid=True)
   for k,v in diff.items():
    cap=4 if k in 'DP' else 12 if k in 'EX' else 11
    for ref in (p.at(t),old):self.assertLessEqual(abs(ref[k]-v),cap+1e-6)
   p.sent(diff,t,200);old.update(diff)
 def test_guard(self):
  d=Driver('a'*32);d.last=HOME.copy()
  for channel,extra in [('P',5),('D',5),('X',13),('E',-13)]:
   with self.assertRaises(ValueError):d.move({channel:HOME[channel]+extra},200,tracking=True)
  with self.assertRaises(ValueError):d.move({'D':76},200)
 def test_step(self):
  for rapid in [False,True]:
   for k,end in [('P',107),('D',84),('X',100)]:
    p=Trajectory();old=HOME.copy()
    for i in range(40):
     t=i*.1;diff=p.plan(old,dict(HOME,**{k:end}),t,rapid=rapid)
     p.sent(diff,t,200 if rapid else 350);old.update(diff)
     if abs(p.at(t)[k]-end)<.1:break
    print(rapid,k,t)
    self.assertLessEqual(t,1.2 if rapid else 2.1)
