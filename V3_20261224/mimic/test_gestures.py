import unittest,time
from unittest.mock import patch
from gestures import thumb_up,identify,ThumbHold,PawGestures
from follower import PawOutput
from test_motion import high
from test_retarget import hand
from app import Studio

def thumbs():
 p=[(200,250),(193,240),(190,230),(190,217),(191,201)]
 for j in range(4):
  y=225+6*j
  p.extend([(220,y),(230,y),(223,y+2),(213,y+2)])
 return p

class Gestures(unittest.TestCase):
 def test_thumb(self):
  h=thumbs()
  self.assertTrue(thumb_up(h))
  self.assertFalse(thumb_up(hand(200,250)))
  self.assertFalse(thumb_up(hand(200,250,palm=True)))
  self.assertFalse(thumb_up([(y,x) for x,y in h]))
  args=([h],(260,180),54)
  self.assertEqual(identify(*args,{},False,False)[0],'r')
  self.assertIsNone(identify(*args,{},False,True)[0])
  self.assertIsNone(identify(*args,{'l':(320,248)},True,False)[0])
  self.assertEqual(identify(*args,{'r':(203,248)},True,False)[0],'r')
 def test_rearm(self):
  gate=ThumbHold()
  for i in range(28):gate.step('r',(.5,.35,.08),i/30,False)
  for i in range(28,60):gate.step('r',(.5,.35,.08),i/30,True)
  self.assertFalse(gate.ready)
  gate.step(None,(.5,.35,.08),2.6,True)
  for i in range(21):gate.step('r',(.5,.35,.08),3+i/30,True)
  self.assertTrue(gate.ready)
 def test_trigger(self):
  for mode in ['arms','ears']:
   s=Studio();s.issue('a','mode',mode);s.open=s.cam=s.face=True
   self.assertEqual((s.cfg['gain'],s.cfg['expression'],s.cfg['yawGain'],s.cfg['pitchGain']),(1.45,5.,3.,3.))
   if mode=='arms':self.assertTrue(s.waist and s.high)
   s.beat=s.tick=s.lastface=t=time.monotonic()
   s.center=(.51,.37,.10);s.cal.base=high
   s.thumb=ThumbHold()
   for i in range(25):s.thumb.step('l',s.center,t-.8+i/30,True)
   a=s.issue('a','beat',auto_live=True)
   if mode=='arms':
    self.assertFalse(a['gestureCal'] or a['calibrating'] or a['autoPending'])
    continue
   self.assertTrue(a['gestureCal'] and a['calibrating'] and a['autoPending'])
   self.assertFalse(a['active'] or a['autoTicket'])
   self.assertEqual(s.station.anchor,(.51,.37,.10))
   s.issue('a','stop')
   self.assertFalse(s.issue('a','beat',auto_live=True)['autoPending'])
 def test_v(self):
  vs=identify([hand(640,280)],(480,140),48,{'r':(640,281),'l':(320,292)},True,False)[1]
  self.assertEqual(vs,{'r'})
  p=PawGestures()
  self.assertFalse(p.step(vs,'lr',1.)['r'])
  self.assertTrue(p.step(vs,'lr',1.11)['r'])
  self.assertNotIn('r',p.step(set(),'l',1.18))
  self.assertFalse(p.step(set(),'lr',1.36)['r'])
 def test_paw_mapping(self):
  s=Studio();s.issue('a','mode','arms')
  s.open=s.face=s.active=s.cue_live=True;s.cal.base=high
  s.beat=s.tick=s.lastface=t=time.monotonic()
  s.update_body([(0.,0.,0.)]*2,(0,0),t);s.paws={'r':True}
  self.assertEqual(s.desire()['paws'],{'K':True})
  s.cfg['mirror']=True
  self.assertEqual(s.desire()['paws'],{'I':True})
  s.face=False
  self.assertFalse(s.desire()['paws'])
 def test_wire(self):
  class Driver:
   seq=0
   def active(self):pass
   def call(self,op,**kw):
    self.sent=kw
    return {'msg':'!M,'+str(kw['ms'])+''.join(',%s%04d'%(k,500+10*v) for k,v in kw['targets'].items())}
  d=Driver();p=PawOutput()
  self.assertFalse(p.send(d,dict(I=False,K=False),0.))
  self.assertTrue(p.send(d,dict(I=True,K=True),1.))
  self.assertEqual(d.sent['targets'],dict(I=107,K=79))
  self.assertTrue(d.sent['hands']);self.assertEqual(d.sent['ms'],1500)
  self.assertFalse(p.send(d,dict(I=False),1.2))
  self.assertTrue(p.send(d,dict(I=False,K=False),2.6))
  self.assertEqual(d.sent['targets'],dict(I=98,K=88))
  with self.assertRaises(ValueError):p.send(d,dict(I=120),3.)
  with self.assertRaises(ValueError):p.send(d,dict(M=True),3.)
  with patch.object(d,'call',return_value={'msg':'bad'}):
   with self.assertRaises(RuntimeError):p.send(d,dict(K=True),3.2)
  with patch.object(d,'call',return_value={'retry':True}):
   for i in range(2):self.assertFalse(p.send(d,dict(K=True),3.5+i*.1))
   with self.assertRaises(RuntimeError):p.send(d,dict(K=True),3.8)
 def test_preview_to_follow(self):
  import sys,tempfile,types,numpy as np,cv2
  from pathlib import Path
  for mode in ('ears','arms'):
   s=Studio();events=[]
   class Camera:
    index=0
    def get(self,previous,timeout):
     Camera.index+=1
     a=s.issue('a','beat',auto_live=True)
     if a['gestureCal'] and not events:
      events.append('gesture' if a['thumbOK'] and a['thumbPoint'] else 'missing-feedback')
     if mode=='arms' and a['calibrated'] and not events:
      events.append('rest' if not a['autoTicket'] and a['autoPending'] and Camera.index>60 else 'unexpected')
      s.warm_status='ready'
     if a['autoTicket'] and a['ready']:
      started=s.issue('a','live',a['autoTicket'])
      events.append((started['active'],started['mode']))
      s.active=s.open=False
     if Camera.index>130:s.open=False
     return 1+Camera.index/30,np.full((50,50,3),Camera.index,np.uint8)
    def close(self):pass
   class Tracker:
    torso=(0,0)
    def configure(self,x):pass
    def close(self):pass
    def detect(self,im,ts):
     h=thumbs()
     hands=[h] if 5<=Camera.index<=28 and not 12<=Camera.index<=15 else []
     self.markers={}
     self.thumb,_=identify(hands,(260,180),54,{},mode=='arms',False,{id(h):('Thumb_Up',.82)},{'r':(201,250)},self.markers)
     self.arms=[(0.,0.,0.),(.6,0,.5) if Camera.index<=28 else (0.,0.,0.)]
     return high,{},'已跟踪',(.5,.3,.12)
   mock=types.SimpleNamespace(Tracker=Tracker,Camera=Camera,cv2=cv2)
   with tempfile.TemporaryDirectory() as temp,patch.dict(sys.modules,vision=mock),patch('app.GALLERY',Path(temp)),patch('app.CLOCK',lambda:1+Camera.index/30),patch('app.background') as bg:
    s.issue('a','mode',mode)
    s.issue('a','preview',auto_live=True)
    s.camera()
    self.assertEqual(events,['gesture' if mode=='ears' else 'rest',(True,mode)],(mode,s.state))
    self.assertEqual(bg.call_count,2)

 def test_passive(self):
  s=Studio();s.issue('a','mode','arms')
  with patch('app.background') as bg:
   a=s.issue('a','preview',auto_live=False)
   self.assertFalse(a['autoPending'])
   for i in range(60):
    t=1+i/30
    s.update_body([(0,0,0)]*2,(0,0),t)
    s.natural(high,(0,0),t)
    self.assertFalse(s.calibrating)
   self.assertFalse(s.active)
   bg.assert_called_once_with(s.camera)
 def test_classifier_veto(self):
  h=thumbs()
  for name in ['Victory','Pointing_Up','Open_Palm','Closed_Fist']:
   self.assertIsNone(identify([h],(260,180),54,{},False,False,{id(h):(name,.82)})[0])
 def test_no_drive_on_warmup(self):
  from app import IMPORT_GATE
  import subprocess,sys
  # Replace ROS only; exercise the same stdin gate and its exit branch.
  gate=IMPORT_GATE.replace('if not preview_gate()', 'if not True')
  for line in ['', 'STOP','START']:
   test=subprocess.run([sys.executable,'-c',gate+'print("released")'],input=line+'\n',capture_output=True,text=True,check=True)
   self.assertEqual(test.stdout.splitlines(),['released'] if line=='START' else [])
