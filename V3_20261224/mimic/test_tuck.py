import json
import math
import time
import unittest
from unittest.mock import patch, MagicMock, call
from app import Studio, ready_sound, tracking_sound
from arms import offsets, ZERO, sculpt, staged, safe_body
from upper import REST, guarded
from test_arms import points
from test_motion import high
from tracking import low_reach

class TuckTests(unittest.TestCase):
 def test_lower_pair(self):
  p=points()
  for k,sign in enumerate((1,-1)):
   p[13+k].x+=sign*.12
   p[15+k].x-=sign*.02
   self.assertGreater(low_reach(p,p,k,(0,.13,.42)),.98)
   p[15+k].y=.18
   self.assertEqual(low_reach(p,p,k,(0,.52,.55)),0)
   p[15+k].visibility=.1
   self.assertIsNone(low_reach(p,p,k,(0,.13,.44)))
  self.assertEqual(low_reach(points(),points(),0,(0,0,0)),0)

 def test_pose_sequence(self):
  goal=ZERO[:2]+offsets([(.0,.12,.39)]*2,False)
  low=sculpt(safe_body(goal),[(0,0,0,1)]*2)
  raised=sculpt(ZERO[:2]+offsets([(.15,.61,.63)]*2,False,(1,1)),[(1,0,0,0)]*2)
  self.assertLess(low[4],-.25)
  self.assertGreater(low[8],.25)
  self.assertLess(low[5],-.78)
  for weight in [math.inf,-1,0.,1.2]:
   if weight==0:self.assertEqual(sculpt(goal,[(0,0,0,weight)]*2),goal)
   else:
    with self.assertRaises(ValueError):sculpt(goal,[(0,0,0,weight)]*2)
  last=REST
  for target in [low,raised,low,ZERO]:
   for _ in range(360):
    step=staged(target,REST,last,0,last)
    cmd=guarded(REST,step[2:])
    last=tuple(x+max(-.008,min(.008,y-x)) for x,y in zip(last,cmd))
    self.assertEqual(staged(target,REST,last,15),tuple(a-b for a,b in zip(last,REST)))
   for x,y in zip(last,guarded(REST,target[2:])):self.assertAlmostEqual(x,y)

 def test_mirror_and_hold(self):
  s=Studio()
  s.issue('a','settings',dict(s.cfg,mirror=True))
  s.issue('a','mode','arms')
  self.assertFalse(s.cfg['mirror'])
  s.issue('a','settings',dict(s.cfg,mirror=False))
  self.assertFalse(s.cfg['mirror'])
  s.open=s.face=True;s.cal.base=high
  s.tick=s.beat=s.lastface=ts=time.monotonic()
  for i in range(10):
   s.update_body([(0,.1,.42)]*2,(0,0),ts-.33+.033*i,low=(1,0))
  self.assertLess(s.arm_targets()[2],-.15)
  self.assertEqual(s.arm_targets()[6],0)
  s.update_body([(0,.1,None),(0,.1,.4)],(0,0),ts)
  self.assertEqual(s.desire()['hold'],1)

class ReadySound(unittest.TestCase):
 def simulate(self,mode,phases,stopped=False):
  s=Studio();s.mode=mode;s.open=s.face=s.active=True;s.cal.base=high
  s.beat=s.lastface=s.tick=time.monotonic();s.stop=stopped
  chunks=[('POSE '+json.dumps([q,{},a])+'\n').encode() for q,a in phases]+[b'']
  with patch('app.controller',return_value=MagicMock()),patch('app.select.select',return_value=([1],[],[])),patch('app.os.read',side_effect=chunks),patch('app.background') as bg:
   s.follow()
   self.assertEqual(bg.call_args_list.count(call(tracking_sound)),1)
   self.assertEqual(bg.call_args_list[-1],call(tracking_sound))
   return bg.call_args_list.count(call(ready_sound))

 def test_only_after_live(self):
  start=[('ready',''),('starting',''),('home',''),('home','')]
  live=[('live','上肢跟随')]*3
  self.assertEqual(self.simulate('arms',start+[('live','上肢准备中')]),0)
  self.assertEqual(self.simulate('arms',start+live+[('returning','双臂回位')]),1)
  self.assertEqual(self.simulate('arms',start+live,True),0)
  self.assertEqual(self.simulate('ears',start+[('live','')]*3),1)
  self.assertEqual(self.simulate('ears',start),0)
 def test_local_player(self):
  with patch('app.sys.platform','darwin'),patch('app.sp.run') as cmd:
   ready_sound()
   self.assertEqual(cmd.call_args.args[0][0],'/usr/bin/afplay')

class LostCue(unittest.TestCase):
 def live(self,mode='arms'):
  s=Studio();s.open=s.active=s.cue_live=True;s.mode=mode
  s.beat=s.tick=time.monotonic();s.lastface=s.tick-.5;s.cal.base=high
  return s
 def test_resume_without_sound(self):
  s=self.live()
  with patch('app.background') as bg:
   self.assertEqual(s.desire()['hold'],15)
   s.face=True;s.lastface=s.tick
   s.update_body([(0.,0.,0.)]*2,(0,0),s.tick)
   self.assertEqual(s.desire()['hold'],0)
   bg.assert_not_called()
 def test_recalibration_once(self):
  from app import tracking_sound
  for mode in ['arms','ears']:
   s=self.live(mode)
   if mode=='arms':s.cal.base=None
   with patch('app.background') as bg:
    for i in range(20):self.assertEqual(s.desire(),'park')
    bg.assert_called_once_with(tracking_sound)
    self.assertTrue(s.current()['interruption'])
 def test_stop_no_alarm(self):
  for key in ['stop','park','preview','connecting']:
   s=self.live('ears')
   if key=='preview':s.active=False
   elif key=='connecting':s.cue_live=False
   else:setattr(s,key,True)
   with patch('app.background') as bg:
    s.desire()
    bg.assert_not_called()
 def test_forced_pause(self):
  from app import tracking_sound
  s=self.live()
  with patch('app.background') as bg:
   for i in range(10):s.attention('请确认入镜人员')
   bg.assert_called_once_with(tracking_sound)
  with patch('app.sys.platform','darwin'),patch('app.sp.run') as player:
   tracking_sound()
   self.assertTrue(player.call_args.args[0][-1].endswith('/Funk.aiff'))
