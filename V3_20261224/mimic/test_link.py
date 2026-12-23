import unittest
from follower import Latest
class Link(unittest.TestCase):
 def test_jitter(self):
  s=Latest();t=s.sent=s.stamp
  for i in range(1,10):
   now=t+i*.1;s.sent=now
   s.receive(now-.31,'stale',now)
  self.assertEqual(s.current(now),'hold')
  s.sent=now+.1;s.receive(now,'new',now+.1)
  self.assertEqual(s.current(now+.1),'hold')
  s.sent=now+.14;s.receive(now+.12,'new',now+.14)
  self.assertEqual(s.current(now+.14),'new')
  self.assertEqual(s.current(now+.4),'hold')
  self.assertEqual(s.current(now+.7),'hold')
  self.assertEqual(s.current(now+1.41),'stop')
 def test_replay(self):
  s=Latest();t=s.stamp;s.sent=t+.8
  s.receive(t+.01,'new',t+.02)
  s.receive(t+.01,'old',t+.5)
  self.assertEqual(s.current(t+.6),'hold')
  self.assertEqual(s.current(t+1.28),'stop')
 def test_sustained_lag(self):
  s=Latest();t=s.stamp;s.sent=t+2
  for i in range(5,17):s.receive(t+i*.1-.32,'late',t+i*.1)
  self.assertEqual(s.current(t+1.61),'stop')
