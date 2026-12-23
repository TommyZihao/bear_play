"""No SSH, camera or actuator access."""
import io, unittest
from unittest.mock import patch, MagicMock
from types import SimpleNamespace
from gestures import ThumbHold,identify
from test_gestures import thumbs
from app import Studio,HOME
from follower import ask, follow_session

class TestStartup(unittest.TestCase):
 def challenge(self,return_times,lines):
  with patch('follower.emit',create=True) as send,patch('follower.sys.stdin',io.StringIO(lines)),patch('follower.time.monotonic',side_effect=return_times),patch('follower.select.select',return_value=([1],[],[])):
   reply=ask('starting',SimpleNamespace(last=HOME))
   return reply,send.call_count
 def test_bad_wifi(self):
  self.assertEqual(self.challenge([0,0,.81,.83,.98],'{"old":1}\n{"new":2}\n'),({'new':2},2))
 def test_discard_all_slow(self):
  with self.assertRaises(TimeoutError):
   self.challenge([0,0,.9,.91,1.65,1.66,2.56],'{}\n{}\n{}\n')
 def test_cancel_after_lag(self):
  self.assertEqual(self.challenge([0,0,.8,.81],'{}\n"stop"\n'),('stop',2))
 def test_no_drive_before_authorization(self):
  for response in ['stop','park',None]:
   d=MagicMock();d.epoch=False
   with patch('follower.ask',side_effect=[{},response]),patch('follower.automatic_writers'),patch('follower.free'):
    follow_session(d,False,None)
   d.connect.assert_not_called();d.move.assert_not_called()
 def test_backend_not_ready(self):
  d=MagicMock();warm=MagicMock();warm.initialized.wait.return_value=False
  with patch('follower.ask',return_value={'arms':[]}),self.assertRaises(RuntimeError):
   follow_session(d,False,warm)
  d.connect.assert_not_called()
 def test_reserve_once(self):
  s=Studio();s.mode='arms';s.open=s.auto_enabled=True;s.beat=20
  with patch('app.controller') as c,patch('app.CLOCK',return_value=20),patch('app.background',side_effect=lambda f:f()):
   c.return_value.poll.return_value=None
   for i in range(10):s.warm_preview()
   c.assert_called_once_with(True,standby=True)
   s.open=False;s.warm_preview()
   self.assertIsNone(s.standby)
   c.return_value.stdin.write.assert_not_called()
   c.return_value.stdin.close.assert_called_once()
 def test_not_my_hand(self):
  h=thumbs()
  for wrists in [{},{'r':(480,250)},{'r':(200,252),'l':(203,252)}]:
   self.assertIsNone(identify([h],(240,180),54,{},True,True,{id(h):('Thumb_Up',.95)},wrists)[0])
 def test_no_accidental_trigger(self):
  g=ThumbHold()
  for i in range(40):
   g.step('l' if i%2 else 'r',(.5,.35,.1),i/30,True)
   self.assertFalse(g.ready)
  for i in range(40,80):
   g.step('l',(.2 if i%2 else .7,.35,.1),i/30,True)
   self.assertFalse(g.ready)
 def test_stop_blocks_pending(self):
  s=Studio();s.gesture_cal=s.calibrating=True;s.auto_ticket='once'
  a=s.issue('a','stop')
  self.assertFalse(a['calibrating'] or a['autoPending'] or a['gestureCal'])
  with self.assertRaises(ValueError):s.issue('a','live','once')
 def test_sitting_robot_does_not_connect_or_switch(self):
  from arms import ArmSession
  from upper import REST
  for fail in ['当前模式不允许直接进入上肢控制','双臂没有处于站立自然位','关节反馈中断','行走控制器未空闲']:
   events=[]
   class Guard:
    topic='test'
    node=SimpleNamespace(get_subscriptions_info_by_topic=lambda _: [SimpleNamespace(node_name='mc_ros2_node',topic_type='aimdk_msgs/msg/JointCommandArray')])
    def prepare(self,walk_only=False):
     events.append(('precheck',walk_only));raise RuntimeError(fail)
    def switch(self,mode):events.append('unsafe switch')
    def tick(self,values):events.append('unsafe motion')
    def close(self):events.append('closed')
   warm=ArmSession(Guard,prewarm=True,check_rest=True)
   driver=MagicMock()
   with patch('follower.ask',return_value={'arms':[]}),patch('follower.automatic_writers') as writers,self.assertRaises(RuntimeError):
    follow_session(driver,False,warm)
   warm.close(False)
   writers.assert_not_called()
   driver.connect.assert_not_called();driver.move.assert_not_called()
   self.assertEqual(events,[('precheck',True),'closed'])
 def test_thumb_with_missing_frames(self):
  import random
  rng=random.Random(23)
  for hz in (10,15,20,25,30):
   for side in 'lr':
    g=ThumbHold()
    for k in range(2*hz):
     g.step(None if k%5==2 else side,(.5+rng.uniform(-.02,.02),.34,.08),k/hz,True)
     if g.ready:break
    self.assertTrue(g.ready)
    self.assertGreaterEqual(k/hz,.5)
    self.assertLessEqual(k/hz,1.)
 def test_board_status_pipe(self):
  import os
  s=Studio();s.mode='arms';s.open=s.auto_enabled=True;s.beat=100
  rd,wr=os.pipe()
  with os.fdopen(rd,'rb') as stream,patch('app.controller') as c,patch('app.CLOCK',return_value=100),patch('app.background'):
   c.return_value.poll.return_value=None;c.return_value.stdout=stream
   s.warm_preview()
   self.assertEqual(s.current()['warm'],'loading')
   os.write(wr,b'SDK_READY\n');os.close(wr)
   s.warm_preview()
   self.assertEqual(s.current()['warm'],'ready')
   c.return_value.poll.return_value=1;s.warm_preview()
   self.assertEqual(s.current()['warm'],'offline')
   c.return_value.stdin.write.assert_not_called()
 def test_preflight_then_hold(self):
  from arms import ArmSession,ZERO
  events=[]
  class Guard:
   topic='test'
   node=SimpleNamespace(get_subscriptions_info_by_topic=lambda _: [SimpleNamespace(node_name='mc_ros2_node',topic_type='aimdk_msgs/msg/JointCommandArray')])
   def prepare(self,walk_only=False):events.append(('check',walk_only))
   def tick(self,*args):events.append('motion')
   def close(self):events.append('closed')
  warm=ArmSession(Guard,prewarm=True,check_rest=True)
  try:
   self.assertTrue(warm.initialized.wait(1))
   warm.feed(ZERO,15)
   self.assertFalse(warm.start_gate.is_set())
  finally:warm.close(False)
  self.assertEqual(events,[('check',True),'closed'])
 def test_stage_startup_reuses_listener(self):
  import app,subprocess
  stub='set -e\nss(){ echo occupied; }\nflock(){ exit 77; }\n'
  subprocess.run(['bash','-c',stub+app.STAGE_BOOT+app.STAGE_WAIT],timeout=2,check=True)
 def test_missing_service_boots_only_serve(self):
  import app,subprocess,tempfile
  from pathlib import Path
  with tempfile.TemporaryDirectory() as tmp:
   stub='set -e\nss(){ :; }\nflock(){ return 0; }\npgrep(){ return 1; }\nnohup(){ echo "$*" > "$HOME/request"; }\n'
   subprocess.run(['bash','-c',stub+app.STAGE_BOOT+'\nwait'],cwd=tmp,env={'HOME':tmp,'PATH':'/bin:/usr/bin'},timeout=2,check=True)
   import time
   for _ in range(50):
    if (Path(tmp)/'request').exists():break
    time.sleep(.01)
   self.assertEqual((Path(tmp)/'request').read_text().strip(),'bash theatre.sh serve')
 def test_preview_read_only_status(self):
  from posture import posture_status
  rest=(0.,.2)
  good=('walk',100)
  for mode,sample,state in [(None,rest,'feedback'),(good,None,'feedback'),(('sit',100),rest,'mode'),
      (('walk',70),rest,'mode'),(good,(0.,float('nan')),'feedback'),(good,(0.,.38),'rest'),(good,rest,'ready')]:
   self.assertEqual(posture_status(mode,'walk',sample,rest),state)

 def test_stale_posture_recovers_without_rearming(self):
  import os
  s=Studio();s.mode='arms';s.open=s.auto_enabled=True;s.beat=100
  s.robot='上肢中止 · 当前模式不允许直接进入上肢控制'
  rd,wr=os.pipe()
  with os.fdopen(rd,'rb') as stream,os.fdopen(wr,'wb',buffering=0) as out,patch('app.controller') as c,patch('app.CLOCK',return_value=100) as clock,patch('app.background'):
   c.return_value.poll.return_value=None;c.return_value.stdout=stream
   s.warm_preview()
   out.write(b'SDK_MODE\nSDK_RE');s.warm_preview()
   self.assertEqual(s.warm_status,'mode')
   out.write(b'ST\n');s.warm_preview()
   self.assertEqual(s.warm_status,'rest')
   out.write(b'SDK_READY\n');s.warm_preview()
   self.assertEqual(s.robot,'未连接')
   self.assertFalse(s.auto_ticket or s.active)
   s.cal.base={'ok':1};s.auto_ticket='once';s.armzero=99
   out.write(b'SDK_READY\n');s.warm_preview()
   self.assertEqual(s.armzero,99)
   clock.return_value=s.beat=103;s.warm_preview()
   self.assertEqual(s.warm_status,'feedback')
   self.assertIsNone(s.auto_target())
   out.write(b'SDK_READY\n');s.warm_preview()
   self.assertEqual(s.armzero,0)
   c.return_value.stdin.write.assert_not_called()
