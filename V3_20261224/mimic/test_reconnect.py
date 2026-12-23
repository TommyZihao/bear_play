"""Run with synthetic camera observations, a fake clock and no actuators."""
import json, unittest
from unittest.mock import MagicMock, patch
from app import Studio, HOME
from test_motion import high

DOWN=[(0.,0.,0.)]*2
FAULT='上肢中止 · 网络心跳中断'

class Reconnect(unittest.TestCase):
 def setUp(self):
  def start(name,**kw):
   p=patch('app.'+name,**kw);self.addCleanup(p.stop);return p.start()
  self.clock=start('CLOCK',return_value=100.)
  self.bg=start('background')
  self.stopfile=start('GALLERY')
  (self.stopfile/'STOP').exists.return_value=False
  s=self.s=Studio();s.issue('tab','mode','arms')
  s.open=s.cam=s.face=s.auto_enabled=True
  s.beat=s.tick=s.lastface=100.
  s.cal.base=high;s.neutral=(0.,0.);s.station.anchor=(.5,.4,.12)
  s.armbias=[.1,.05]
  s.update_body(DOWN,(0,0),100.)
  s.armzero=99.
  s.active=s.cue_live=True

 def disconnect(self,reason=FAULT,code=0,confirmed=True):
  p=MagicMock();p.returncode=code
  lines=[b'POSE '+json.dumps(['live',HOME,'上肢跟随']).encode()+b'\n']
  if confirmed:lines.append(('STOP !STOP ARM '+reason+'\n').encode())
  with patch('app.controller',return_value=p),patch('app.select.select',return_value=([1],[],[])),patch('app.os.read',side_effect=lines+[b'']):
   self.s.follow()
  self.assertFalse(self.s.active)
  self.bg.reset_mock()

 def frame(self,rows=DOWN,face=True):
  s=self.s;t=self.clock.return_value+.033;self.clock.return_value=t
  s.face=face;s.tick=s.warm_seen=t;s.warm_status='ready'
  if face:s.lastface=t
  s.update_body(rows if face else None,(0.,0.),t)
  return s.issue('tab','beat',auto_live=True)

 def test_ten_drops_no_recal(self):
  s=self.s;tickets=set()
  for i in range(10):
   self.disconnect(code=255 if i%2 else 0,confirmed=not i%2)
   self.assertIsNone(s.auto_target())
   self.assertTrue(s.current()['recovering'])
   for _ in range(24):self.assertFalse(self.frame([DOWN[0],None])['ready'])
   for _ in range(8):self.assertFalse(self.frame()['ready'])
   self.frame(face=False)
   for _ in range(10):self.assertFalse(self.frame()['ready'])
   a=self.frame();a=self.frame()
   self.assertTrue(a['ready'] and a['autoTicket'])
   self.assertNotIn(a['autoTicket'],tickets);tickets.add(a['autoTicket'])
   self.assertIs(s.cal.base,high)
   self.assertEqual(s.armbias,[.1,.05])
   self.assertEqual(s.neutral,(0.,0.))
   s.issue('tab','live',a['autoTicket'])
   self.bg.assert_called_once_with(s.follow)
   with self.assertRaises(ValueError):s.issue('tab','live',a['autoTicket'])
   s.cue_live=True

 def test_no_fault_replay(self):
  for reason in ['上肢中止 · 腰部反馈不一致','上肢退出未确认，请检查机器人模式','上肢中止 · 其他程序正在控制上肢','上肢中止 · 行走控制器未空闲','上肢中止 · 当前模式不允许直接进入上肢控制','上肢已退出']:
   self.s.active=True;self.disconnect(reason)
   self.assertIsNone(self.s.auto_ticket,reason)
  self.s.active=True;self.disconnect(code=1,confirmed=False)
  self.assertIsNone(self.s.auto_ticket)

 def test_do_not_restart(self):
  s=self.s
  for key,value in [('stop',True),('park',True),('open',False),('cam',False),('auto_enabled',False),('passive',True),('beat',90.),('mode','ears')]:
   with patch.object(s,key,value):
    s.network_recovery(FAULT);self.assertFalse(s.auto_ticket,key)
  (self.stopfile/'STOP').exists.return_value=True
  s.network_recovery(FAULT);self.assertFalse(s.auto_ticket)

 def test_cancel_during_wait(self):
  self.disconnect();s=self.s
  ticket=s.auto_ticket
  s.issue('tab','stop')
  for _ in range(40):self.assertIsNone(self.frame()['autoTicket'])
  with self.assertRaises(ValueError):s.issue('tab','live',ticket)
  self.bg.assert_not_called()

 def test_warm_spare_not_a_second_controller(self):
  s=self.s
  with patch('app.controller') as spawn,patch('app.select.select',return_value=([],[],[])):
   spawn.return_value.poll.return_value=None
   for _ in range(20):s.warm_preview()
   spawn.assert_called_once_with(True,standby=True)
   spawn.return_value.stdin.write.assert_not_called()
   s.active=s.cue_live=False
   s.network_recovery(FAULT)
   self.assertIsNotNone(s.standby)
   spawn.return_value.poll.return_value=255
   s.warm_preview()
   self.assertEqual(s.warm_status,'offline')
   self.clock.return_value=s.beat=101.01
   s.warm_preview();self.assertEqual(spawn.call_count,2)
   spawn.return_value.stdin.write.assert_not_called()
