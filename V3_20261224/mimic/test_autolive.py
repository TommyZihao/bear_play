import json, unittest, time
from unittest.mock import patch, MagicMock, call
from app import Studio, HOME, ready_sound, tracking_sound
from test_motion import high

class AutoLive(unittest.TestCase):
 def setUp(self):
  bg=patch('app.background')
  self.bg=bg.start();self.addCleanup(bg.stop)
  gallery=patch('app.GALLERY')
  self.gallery=gallery.start();self.addCleanup(gallery.stop)
  (self.gallery/'STOP').exists.return_value=False
 def prepared(self,mode,enabled=True):
  s=Studio()
  s.issue('a','mode',mode)
  s.issue('a','start',auto_live=enabled)
  s.cam=s.face=True
  if mode=='arms':s.warm_status='ready'
  if mode=='ears':s.issue('a','cal',auto_live=enabled)
  now=time.monotonic()
  for i in range(50):
   ts=now-(49-i)/30
   if mode=='arms':
    s.update_body([(0.,0.,0.)]*2,(0,0),ts)
    s.natural(high,(0,0),ts)
   if s.calibrating:s.calibrate(high,(0,0),ts)
   s.face=True;s.lastface=s.tick=ts
  self.assertTrue(s.can_start(),(mode,s.cal.base,s.progress,s.arms,s.armzero,s.track.quality,s.calibrating,s.face))
  self.bg.reset_mock()
  return s
 def test_single_use(self):
  for mode in ['arms','ears']:
   s=self.prepared(mode)
   for _ in range(4):state=s.issue('a','beat')
   self.assertFalse(s.active)
   ticket=state['autoTicket']
   self.assertTrue(ticket)
   s.issue('a','live',ticket)
   self.assertTrue(s.active)
   s.active=False
   with self.assertRaises(ValueError):s.issue('a','live',ticket)
   s.issue('a','beat')
   self.bg.assert_called_once_with(s.follow)
 def test_cancel(self):
  for mode in ['arms','ears']:
   for reason in ['stop','close','hide','cancelAuto','preview','stale','expired','restore','marker']:
    s=self.prepared(mode,reason!='preview')
    ticket=s.auto_ticket or 'cancelled'
    if reason=='stale':s.beat-=1
    elif reason=='expired':s.issue('a','cal',auto_live=True)
    elif reason=='restore':s.remember();s.restore()
    elif reason=='marker':(self.gallery/'STOP').exists.return_value=True
    elif reason!='preview':s.issue('a',reason)
    s.issue('a','beat')
    with self.assertRaises(ValueError):s.issue('a','live',ticket)
    (self.gallery/'STOP').exists.return_value=False
    s.issue('a','beat')
    self.assertFalse(s.active,reason)
    self.bg.assert_not_called()
 def test_cue_before_motion(self):
  for mode in ['arms','ears']:
   s=self.prepared(mode)
   s.issue('a','live',s.issue('a','beat')['autoTicket'])
   self.bg.reset_mock()
   self.bg.return_value.is_alive.side_effect=[True,False]
   s.pose=dict(HOME,D=80)
   proc=MagicMock()
   phases=[('home',''),('live','上肢跟随'),('live','上肢跟随')]
   chunks=[('POSE '+json.dumps([phase,{},a])+'\n').encode() for phase,a in phases]+[b'']
   with patch('app.controller',return_value=proc),patch('app.os.read',side_effect=chunks),patch('app.select.select',return_value=([1],[],[])):
    s.follow()
   sent=[json.loads(e.args[0]) for e in proc.stdin.write.call_args_list]
   self.assertEqual([x.get('head',x)['D'] for x in sent],[HOME['D'],HOME['D'],80])
   self.assertEqual(self.bg.call_args_list,[call(ready_sound),call(tracking_sound)])
 def test_failed_connect_and_prior_alert(self):
  for mode in ['arms','ears']:
   for had_alert in [False,True]:
    s=self.prepared(mode)
    s.issue('a','live',s.issue('a','beat')['autoTicket'])
    self.bg.reset_mock()
    if had_alert:
     s.cue_live=True
     s.attention('已暂停')
    with patch('app.controller',side_effect=OSError('模拟断开')):s.follow()
    self.bg.assert_called_once_with(tracking_sound)
 def test_arms_down_no_gesture(self):
  s=Studio();s.issue('tab','mode','arms')
  s.issue('tab','preview',auto_live=True)
  self.assertTrue(s.auto_ticket)
  s.cam=True
  for n in range(60):
   t=10+n/30
   with patch('app.CLOCK',return_value=t):
    s.beat=s.tick=s.lastface=t;s.face=True
    s.update_body([(0,0,.09)]*2,(0,0),t)
    s.natural(high,(0,0),t)
    if s.calibrating:s.calibrate(high,(0,0),t)
    a=s.issue('tab','beat',auto_live=True)
    self.assertFalse(a['gestureCal'] or a['thumb'] or a['autoTicket'])
    if a['calibrated']:break
  self.assertTrue(a['calibrated'] and a['ready'])
  self.assertTrue(1.25<=t-10<=1.45)
  with patch('app.CLOCK',return_value=t):
   s.warm_status='ready'
   token=s.issue('tab','beat',auto_live=True)['autoTicket']
   self.assertTrue(token)
   s.issue('tab','stop')
   with self.assertRaises(ValueError):s.issue('tab','live',token)
   self.assertFalse(s.issue('tab','beat',auto_live=True)['autoPending'])
   self.assertFalse(s.active)
 def test_stop_during_natural(self):
  s=Studio();s.issue('tab','mode','arms');s.issue('tab','preview',auto_live=True)
  s.cam=True;s.warm_status='ready'
  for i in range(90):
   t=10+i/30
   s.update_body([(0,0,0)]*2,(0,0),t)
   s.natural(high,(0,0),t)
   if s.calibrating:s.calibrate(high,(0,0),t)
   if i==15:
    self.assertTrue(s.calibrating)
    s.issue('tab','stop')
  self.assertFalse(s.calibrating or s.auto_ticket or s.active)
