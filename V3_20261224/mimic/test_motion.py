import unittest,time,random
from motion import *
from follower import limit
from app import Studio
from bear import compile_scene
high={'li':.19,'ri':.19,'lo':.17,'ro':.17,'lup':.1,'rup':.1,'ldown':.05,'rdown':.05,
      'llip':0,'rlip':0,'jaw':0,'width':.72,'gap':0,'pitch':0,'yaw':0}
class Tests(unittest.TestCase):
 def test_cali(self):
  c=Calibrate()
  for i in range(30):c.feed(dict(high,gap=.3),i/20)
  self.assertIsNone(c.base)
  for i in range(30):c.feed(high,2+i/20)
  self.assertEqual(high,c.base)
 def test_mirror(self):
  m=Mapper()
  for i in range(25):p=m.target(dict(high,li=.29,ro=.05,yaw=28,pitch=16,llip=.9),high,{},i/24)
  self.assertTrue(p['W']>120 and p['G']>140 and p['U']>145 and p['P']<83 and p['D']>80,p)
  for i in range(25):p=m.target(dict(high,li=.29,ro=.05,yaw=28,pitch=16,llip=.9),high,{},1.1+i/24,False,1,False)
  self.assertTrue(p['F']>120 and p['S']>140 and p['A']<60 and p['P']==90 and p['D']==75,p)
 def test_independent_V(self):
  m=Mapper()
  for i in range(30):p=m.target(high,high,{'r':.05},i/24)
  self.assertTrue(p['E']<70 and p['X']==50)
  for i in range(30):p=m.target(high,high,{'l':0,'r':1},2+i/24)
  self.assertTrue(p['E']==110 and p['X']>90)
  for i in range(30):p=m.target(high,high,{},4+i/24)
  self.assertEqual(p,HOME)
 def test_bounds_and_recovery(self):
  random.seed(95);m=Mapper();old=HOME.copy()
  for i in range(4200):
   if i%11==0:
    f={k:v+random.uniform(-.32,.32) for k,v in high.items()}
    f.update(yaw=random.randint(-35,35),pitch=random.randint(-30,30))
   pose=m.target(f,high,{'l':random.random()},i/8,False,1.45)
   changes=limit(old,pose,.117)
   for k,v in changes.items():self.assertLessEqual(abs(v-old[k]),1 if k in 'DP' else 6)
   old.update(changes);check(old);check_smile(old)
  for i in range(35):old.update(limit(old,HOME,.115))
  self.assertEqual(old,HOME)
 def test_no_paws(self):
  for pose in [dict(HOME,I=85),dict(HOME,M=120),dict(HOME,P=171)]:
   with self.assertRaises(ValueError):limit(HOME,pose,.12)
 def test_loss(self):
  s=Studio();s.open=s.face=True;s.tick=s.lastface=s.beat=time.monotonic();s.cal.base=high
  self.assertEqual(s.desire(),HOME)
  s.lastface-=.42
  self.assertEqual(s.desire(),'park')
  s.beat-=2
  self.assertEqual(s.desire(),'stop')
if __name__=='__main__':unittest.main()

class ExhibitionCalibration(unittest.TestCase):
 def test_speaking_does_not_block_new_performer(self):
  s=Studio();s.issue('a','mode','arms');s.cam=True
  s.cal.base=high;s.station.anchor=(.2,.3,.15);s.armbias=[.2,.1]
  s.issue('a','cal')
  self.assertIsNone(s.station.anchor)
  self.assertEqual(s.armbias,[0.,0.])
  for i in range(34):
   f=dict(high,gap=.13+.02*(i%2),jaw=.23,pitch=5.,yaw=-2.)
   s.calibrate(f,(.04,.07),1+i/30)
   if i==12:
    self.assertEqual(s.current()['calHint'],'请轻轻闭嘴')
    self.assertGreater(s.progress,0)
   if s.cal.base:break
  self.assertEqual(s.progress,1)
  self.assertEqual(s.cal.base['pitch'],5.)
  self.assertTrue(s.cal.wait_lips)
  self.assertFalse(s.can_start())
  for i in range(4):s.cal.refine_lips(dict(high,gap=.01,jaw=.05),3+i/30)
  self.assertFalse(s.cal.wait_lips)
  self.assertEqual(s.cal.base['gap'],.01)
  self.assertEqual(s.cal.base['pitch'],5.)

 def test_automatic_speaking_and_one_hidden_arm(self):
  s=Studio();s.issue('a','mode','arms');s.cam=True
  for i in range(80):
   f=dict(high,gap=.135,jaw=.2)
   t=1+i/30
   s.update_body([(0.,0.,0.),None if i<36 else (0.,0.,0.)],(0,0),t)
   s.natural(f,(0,0),t)
   if s.calibrating and s.auto_rest:s.calibrate(f,(0,0),t)
   if i<36:self.assertFalse(s.calibrating or s.cal.base)
  self.assertEqual(s.progress,1)

 def test_close_hint_clears_without_reset(self):
  c=Calibrate()
  for i,gap in enumerate([.13,.055,.02]):
   c.feed(dict(high,gap=gap),1+i/30,upper=True)
   self.assertEqual(c.hint,'请轻轻闭嘴' if i<2 else '')
  self.assertEqual(len(c.buf),3)
  c.feed(dict(high,gap=.13),2)
  self.assertEqual(c.hint,'请轻轻闭嘴')
  self.assertFalse(c.buf)
