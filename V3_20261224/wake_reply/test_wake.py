import struct,time,unittest
from speech import ReplyFace
from reply_source import caption,tone,status
def field(text):
 raw=text.encode()+b'\0'
 return b'\0\1\0\0'+bytes(12)+struct.pack('<I',len(raw))+raw
class Wake(unittest.TestCase):
 def test_decode(self):
  self.assertEqual(status(field('req')+bytes([2])),2)
  self.assertIsNone(status(field('req')))
  self.assertEqual(caption(field('req_id_1')),'')
  for text,kind in [('今天开心吗？','ask'),('太棒了！','joy'),('别担心','soft'),('天晴了','tell')]:
   self.assertEqual(tone(caption(field(text))),kind)
 def test_control(self):
  f=ReplyFace();f.event('level',.9,1600);self.assertEqual(f.targets(.9),(135,90,120))
  f.event('text',1,'joy',8);self.assertLess(f.targets(1.01)[0],135)
  f.event('start',1.04);f.event('level',1.08,1600)
  self.assertEqual(f.targets(1.1),(85,60,140));self.assertEqual(f.targets(1.5)[0],135)
  f.event('level',1.51,550);self.assertLess(f.targets(1.54)[0],135)
  f.event('end',1.55);self.assertEqual(f.targets(1.56),(135,90,120))
  f.event('start',1.6);self.assertTrue(f.active(1.61))
  self.assertFalse(f.active(30))
 def test_mock(self):
  try:import wake_reply as w
  except ModuleNotFoundError as e:
   if e.name=='mouth_talk':self.skipTest('Requires existing board service')
   raise
  from unittest.mock import patch
  rows=[]
  with patch.object(w.CheckedLink,'post',lambda self,*args:rows.append(args)),patch.object(w.base,'ServoLink',w.CheckedLink),patch.object(w.base,'face_scripts_running',lambda:False):
   m=w.WakeMouth();b=w.WakeBrows(m,enabled=True)
   m.start();w.threading.Thread(target=m.control_loop,daemon=True).start();b.start()
   try:
    m.event('level',1500);time.sleep(.09);self.assertFalse(rows)
    m.event('text','joy',14);time.sleep(.06);m.event('start')
    for i in range(27):
     m.event('level',1300);time.sleep(.05)
    m.event('end');time.sleep(.6)
    self.assertFalse(m.speaking);self.assertTrue(m.returned)
    self.assertEqual(m.sent,{1:90,21:120,13:135})
    self.assertGreaterEqual(len([x for x in rows if x[0]==13 and x[1]<135]),3)
    self.assertEqual(set(x[0] for x in rows),{1,21,6,7,19,23,13})
    self.assertTrue(any(x[:2]==(7,62) for x in rows))
   finally:m._stop.set();b.stop()
if __name__=='__main__':unittest.main()
