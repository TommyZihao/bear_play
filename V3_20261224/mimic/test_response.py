from test_motion import high,unittest,HOME,Mapper,check,check_smile
from follower import Trajectory
import random
class Response(unittest.TestCase):
 def test_stream(self):
  old=HOME.copy();p=Trajectory();m=Mapper();now=1.;rng=random.Random(2)
  for i in range(6000):
   now+=rng.uniform(.092,.18)
   if i%6==0:
    inputs={k:v+rng.uniform(-.4,.4) for k,v in high.items()}
    inputs.update(yaw=rng.uniform(-30,30),pitch=rng.uniform(-15,15))
   goal=m.target(inputs,high,{'r':rng.random(),'l':rng.random()},now)
   changes=p.plan(old,goal,now)
   est=p.at(now)
   for k,x in changes.items():
    cap=.35*(12 if k in 'DP' else 55)
    self.assertLessEqual(abs(x-old[k]),cap)
    self.assertLessEqual(abs(x-est[k]),cap+1e-6)
   p.sent(changes,now,350);old.update(changes);check(old);check_smile(old)
  for i in range(45):
   now+=.1
   changes=p.plan(old,HOME,now)
   p.sent(changes,now,350);old.update(changes)
  self.assertEqual(old,HOME)
 def test_immediate(self):
  t=Trajectory();a=HOME.copy();m=Mapper()
  goal=m.target(dict(high,pitch=7,yaw=12,gap=.12,jaw=.3),high,{'l':1,'r':1},1)
  delta=t.plan(a,goal,1.)
  self.assertTrue(all(k in delta for k in 'DPMEX'))
  print('first send',delta,'goal',goal)
if __name__=='__main__':unittest.main()
