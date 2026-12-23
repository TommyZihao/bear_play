import unittest,time
from exhibit import Station,select_person
from app import Studio

class Booth(unittest.TestCase):
 def test_crowd(self):
  def face(x):
   p=[None]*264;p[33]=(x-50,300);p[263]=(x+50,300);return p
  a=(.5,.5,.1)
  for order in [[0,1],[1,0]]:
   matches=select_person([(i,face([500,760][i])) for i in order],a,1000,600)
   self.assertEqual([m[0] for m in matches],[0])
  self.assertEqual(len(select_person([(1,face(505)),(2,face(550))],a,1000,600)),2)
 def test_return(self):
  st=Station();st.anchor=(.5,.5,.1)
  for t,c in enumerate([None,(.9,.5,.1),(.5,.5,.23),None]):
   self.assertFalse(st.accept(c,t))
  for i in range(4):self.assertFalse(st.accept(st.anchor,10+i*.033))
  self.assertTrue(st.accept(st.anchor,10.15))
 def test_stop(self):
  for mode in ['ears','arms']:
   s=Studio();s.mode=mode;s.open=True;s.active=True;s.tick=s.beat=time.monotonic()
   s.station.anchor=(.5,.5,.1);s.cal.base={'yaw':0}
   self.assertEqual(s.desire() if mode=='ears' else s.desire()['hold'],'hold' if mode=='ears' else 15)
   s.park=True;self.assertEqual(s.desire(),'park')
   s.stop=True;self.assertEqual(s.desire(),'stop')
