import math,unittest,time
from app import Studio
from motion import Mapper,HOME
from tracking import arm_observations,ArmTrack,arm_ears
from test_motion import high
from test_arms import points

def pose(yaw,plane):
 w=points();p=points()
 # Raise anatomical left upper arm at the requested azimuth in its local frame.
 for j in (13,15):
  w[j].x=w[11].x+.22*((j-11)/2)*math.sin(plane)
  w[j].y=w[11].y
  w[j].z=-.22*((j-11)/2)*math.cos(plane)
 for j in range(11,17):
  x,z=w[j].x-.5,w[j].z
  w[j].x=.5+math.cos(yaw)*x-math.sin(yaw)*z
  w[j].z=math.sin(yaw)*x+math.cos(yaw)*z
  p[j].x=.5+.65*(w[j].x-.5)
  p[j].y=w[j].y
 return p,w

class Follow(unittest.TestCase):
 def test_turn_sweep(self):
  for yaw in (-.65,-.35,0,.35,.65):
   for deg in (0,5,10,45,80,85,90):
    p,w=pose(yaw,math.radians(deg))
    a,b=arm_observations(p,w,(.5,.20,.1))
    self.assertEqual(b,(0,0,0))
    if deg<=10:self.assertGreater(a[0],.65);self.assertLess(a[1],.08)
    elif deg>=80:self.assertGreater(a[1],.58);self.assertLess(a[0],.08)
    else:self.assertTrue(a[0]>.34 and a[1]>.30)
 def test_partial(self):
  p,w=pose(0,0);c=(.5,.20,.1)
  p[15].visibility=0
  a,b=arm_observations(p,w,c)
  self.assertEqual(a,(.73,0,None));self.assertEqual(b,(0,0,0))
  p[13].visibility=.46
  self.assertIsNone(arm_observations(p,w,c)[0])
  self.assertIsNotNone(arm_observations(p,w,c,[True,False])[0])
  self.assertIsNone(arm_observations(p,w,(.1,.20,.1)))
 def test_wrist_hold(self):
  t=ArmTrack()
  for i in range(10):a=t.update([(.5,0,.6),(0,0,0)],1+i*.03)
  b=t.update([(.5,0,None),(0,.6,0)],1.30)
  self.assertEqual(b[0][2],a[0][2])
  for i in range(20):b=t.update([(.5,0,None),(0,.6,0)],1.33+i*.03)
  self.assertEqual(b[0],a[0]);self.assertGreater(b[0][0],.48)
  self.assertGreater(b[1][1],.59)
 def test_loss_during_calibration(self):
  s=Studio();s.mode='arms';s.waist=True;s.calibrating=True
  for i in range(36):
   if i%8==2:s.calibrate(None,None,1+i/30)
   else:s.calibrate(high,(.01,.04),1+i/30)
  self.assertFalse(s.calibrating);self.assertEqual(s.neutral,(.01,.04))
 def test_holds_until_reacquired(self):
  s=Studio();s.mode='arms';s.cal.base=high;s.face=s.open=s.active=True
  s.tick=s.beat=s.lastface=t=time.monotonic()
  s.update_body([(.6,0,.5),(0,0,0)],None,t-.08)
  initial=s.desire()
  s.update_body(None,None,t)
  self.assertEqual(initial['arms'],s.desire()['arms'])
  self.assertFalse(s.park);s.armtime-=.20
  self.assertEqual(s.desire()['hold'],7);self.assertEqual(s.cal.base,high)
 def test_ears(self):
  for mirror in [True,False]:
   m=Mapper()
   for t in range(8):
    pose=m.target(high,high,{},t*.033,mirror=mirror,arm_folds=arm_ears([(0,.62,0),(0,0,0)]))
   self.assertEqual((pose['E'],pose['X']),(110,100) if mirror else (60,50))
   for t in range(8,16):
    pose=m.target(high,high,{},t*.033,mirror=mirror,arm_folds=arm_ears([(0,0,0)]*2))
   self.assertEqual(pose,HOME)
 def test_no_random_movement(self):
  p,w=pose(0,0)
  w[13].x=math.nan
  self.assertIsNone(arm_observations(p,w,(.5,.20,.1))[0])
 def test_arm_bias(self):
  s=Studio();s.mode='arms';s.calibrating=True
  for i in range(38):
   t=1+i/30
   s.update_body([(0,0,.32),(0,0,.2)],None,t)
   if s.calibrating:s.calibrate(high,None,t)
  self.assertLess(s.arms[0][2],.15)
  self.assertLess(s.arms[1][2],.03)
  for i in range(38,68):s.update_body([(0,0,.65),(0,0,.65)],None,1+i/30)
  self.assertAlmostEqual(s.arms[0][2],.65,places=3)
 def test_face_dropout_real_loop(self):
  from unittest.mock import patch
  import sys,tempfile,types,numpy as np,cv2
  from pathlib import Path
  s=Studio();s.mode='arms';s.open=True;s.beat=time.monotonic()
  s.cal.base=high;s.worker=True
  class Camera:
   index=0
   def get(self,previous,timeout):
    self.index+=1
    return self.index/30,np.full((50,50,3),self.index,np.uint8)
   def close(self):pass
  checkpoints=[]
  class Tracker:
   arms=None;torso=None
   def configure(self,x):pass
   def close(self):pass
   def detect(self,im,ts):
    n=int(im[0,0,0])
    if n in (2,34,41):checkpoints.append((n,s.cal.base is not None,s.face))
    if n==41:s.open=False
    if 2<=n<=33:return None,{},'等待人脸',None
    return high,{},'已跟踪',(.5,.3,.12)
  mock=types.SimpleNamespace(Tracker=Tracker,Camera=Camera,cv2=cv2)
  with tempfile.TemporaryDirectory() as temp,patch.dict(sys.modules,vision=mock),patch('app.GALLERY',Path(temp)),patch('app.CLOCK',lambda:Camera.index/30):
   s.camera()
  self.assertEqual(checkpoints,[(2,True,True),(34,True,False),(41,True,True)])
 def test_partial_resume_timeout(self):
  s=Studio();s.mode='arms';s.cal.base=high;s.face=s.open=s.active=True
  s.tick=s.beat=s.lastface=t=time.monotonic()
  s.update_body([(.6,0,.5),(0,.4,0)],(.03,0),t-10)
  orig=s.arm_targets()
  s.update_body(None,None,t-.06);s.face=False
  self.assertEqual(s.desire()['hold'],15)
  self.assertEqual(s.arm_targets(),orig)
  s.face=True;s.update_body([None,(0,.6,0)],(.03,0),t-.03)
  self.assertEqual(s.desire()['hold'],2)
  self.assertEqual(s.arm_targets()[4:],orig[4:])
  s.update_body([(0.,0.,0.),(0,.6,0)],(.03,0),t)
  self.assertEqual(s.desire()['hold'],0)
  self.assertFalse(s.park)
  s.tick-=.45
  self.assertEqual(s.desire(),'stop')
 def test_high_and_v(self):
  from tracking import wrist_lift
  p=points();p[13].x=.90;p[13].y=.42;p[15].x=.88;p[15].y=.17
  raw=arm_observations(p,p,(.5,.21,.12))
  h=[wrist_lift(p,k,row) for k,row in enumerate(raw)]
  self.assertEqual(h,[1.,0.])
  t=ArmTrack();t.update(raw,1,h)
  self.assertEqual(t.lift,[0,0])
  for i in range(1,25):t.update(raw,1+i/30,h)
  self.assertGreater(t.lift[0],.98)
  for mirror in [False,True]:
   m=Mapper()
   for i in range(8):cmd=m.target(high,high,{'l':1.},i/30,mirror=mirror,arm_folds=dict(l=1.,r=1.))
   self.assertEqual((cmd['E'],cmd['X']),(60,50) if mirror else (110,100))
   for i in range(8,16):cmd=m.target(high,high,{'l':0.},i/30,mirror=mirror,arm_folds=dict(l=0.,r=0.))
   self.assertEqual((cmd['E'],cmd['X']),(110,100) if mirror else (60,50))
