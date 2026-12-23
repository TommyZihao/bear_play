"""No devices. Use real gesture, tracking and follower code with a mock serial port."""
import unittest
from unittest.mock import patch, MagicMock
from gestures import identify, PawGestures
from tracking import ArmTrack
from test_retarget import hand
from follower import follow_session
from motion import HOME

class PawLatency(unittest.TestCase):
 def test_classifier_and_geometry(self):
  p=hand(540,250,spread=5)
  def check(p,label,wrist=(540,250)):
   return identify([p],(480,200),48,{'l':wrist},True,True,{id(p):label})[1]
  self.assertFalse(check(p,('None',0)))
  self.assertEqual(check(p,('Victory',.91)),{'l'})
  self.assertFalse(check(p,('Victory',.91),(290,220)))
  self.assertFalse(check(hand(540,250),('Open_Palm',.85)))
  self.assertEqual(check(hand(540,250),('None',0)),{'l'})

 def test_hand_dropout_and_release(self):
  g=PawGestures()
  self.assertFalse(g.step('r','lr',1.,'r')['r'])
  self.assertTrue(g.step('r','lr',1.034,'r')['r'])
  self.assertTrue(g.step('','lr',1.18,'')['r'])
  self.assertFalse(g.step('','lr',1.19,'r')['r'])
  self.assertFalse(g.step('r','r',2.,'r')['r'])
  self.assertTrue(g.step('r','r',2.04,'r')['r'])
  self.assertNotIn('r',g.step('r','l',2.06,'r'))
  self.assertFalse(g.step('r','r',3.,'r')['r'])

 def test_fast_reach(self):
  tr=ArmTrack()
  for i in range(10):tr.update([(0.,0.,0.),None],1+i/30)
  prev=0.
  for i in range(6):
   x=tr.update([(.72,0.,0.),None],1+(10+i)/30)[0][0]
   self.assertEqual(tr.quality[0],'held' if i==0 else 'full')
   self.assertLessEqual(abs(x-prev),.200001)
   prev=x
  self.assertGreater(x,.65)

 def simulate(self,mask=0,live=True):
  d=MagicMock();d.last=HOME.copy();d.seq=0;d.epoch=True;d.stop.return_value=""
  clock=[0.];sent=[]
  def serial(op,**q):
   if op=='ping':return {}
   sent.append((clock[0],q['ms'],q['targets']))
   self.assertTrue(q['hands'])
   return {'msg':('!M,'+str(q['ms'])+''.join(',%s%04d'%(k,500+10*v) for k,v in q['targets'].items()))}
  d.call.side_effect=serial
  warm=MagicMock();warm.failed=False;warm.ready=True;warm.initialized.wait.return_value=True
  req={'head':HOME,'arms':(0.,)*10,'hold':mask}
  def sample(phase,d):
   clock[0]=round(clock[0]+.02,2)
   if clock[0]>3.4 or (not live and clock[0]>.30):return 'stop'
   return dict(req,paws={'I':2.22<clock[0]<2.51,'K':2.22<clock[0]<2.51})
  with patch('follower.time.monotonic',side_effect=lambda:clock[0]),patch('follower.ask',return_value=req),patch('follower.free'),patch('follower.automatic_writers'),patch('follower.Latest') as ls:
   ls.return_value.sample.side_effect=sample
   follow_session(d,True,warm)
  return sent
 def test_prime_only_during_authorized_home(self):
  self.assertEqual(self.simulate(),[(.10,1500,{'I':98,'K':88}),(2.24,200,{'I':107,'K':79}),(2.52,200,{'I':98,'K':88})])
  self.assertEqual(self.simulate(mask=15),[])
  self.assertEqual(self.simulate(mask=1,live=False),[])
