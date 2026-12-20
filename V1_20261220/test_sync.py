"""Offline checks for the Q1 audio route, cue matching and S13 scheduling."""
import unittest
from unittest.mock import Mock,patch
from test_stage import FakeDriver
from stage import SCENES, ROOT
from q1_audio import Output,with_sound
from dialogue import matches

class SyncTests(unittest.TestCase):
    @unittest.skipUnless((ROOT/'original').is_dir() or (ROOT/'tracks').is_dir(), '另需本地授权音频，见 AUDIO.md')
    def test_file_selection(self):
        for scene in SCENES.values():
            if scene.get("silent"):continue
            sdk=Output(scene,True)
            backup=Output(scene,False)
            self.assertEqual(sdk.recorded,'original' in scene)
            self.assertEqual(backup.file.parent.name,'original' if sdk.film else 'tracks')
            self.assertTrue(backup.file.is_file())

    def test_jaw(self):
        for sid in ('court','hello','ma_tom','wave','ma_call'):
            for power in (75,100):
                audio=Output(SCENES[sid],sid=='wave')
                audio.open=Mock()
                audio.close=Mock()
                audio.player=Mock()
                audio.player.poll.return_value=0
                audio.heard=True
                driver=FakeDriver()
                clock=[0.]
                def wait(ms):
                    driver.active()
                    clock[0]+=ms/1000
                def sample():
                    audio.peak=2000 if clock[0]<4.1 else 0
                    if audio.peak:audio.last_sound=clock[0]
                def begin():audio.started=clock[0]
                audio.start=begin
                audio.sample=sample
                audio.energy=lambda t:audio.peak
                driver.wait=wait
                report=Mock()
                speak=Mock()
                with patch('q1_audio.time.monotonic',side_effect=lambda:clock[0]):
                    with_sound(driver,SCENES[sid],power,report,speak,audio,Mock())
                speak.assert_called_once()
                audio.close.assert_called_once()
                self.assertEqual(driver.ops()[-1],'stop')
                moves=[q for op,q in driver.calls if op=='move']
                angles=[q['targets']['M'] for q in moves if 'M' in q['targets']]
                self.assertEqual(angles[-1],160)
                self.assertLess(min(angles),125)
                for m in moves[1:]:
                    if 'M' in m['targets']:self.assertEqual(set(m['targets']),{'M'})
                    self.assertFalse(m['hands'])

    def test_s13_linkage_and_speed(self):
        from bear import HOME
        from q1_audio import Jaw
        self.assertEqual(HOME['M'],40)
        d=FakeDriver()
        d.connect()
        d.move(dict(M=40,A=48,U=159),1800)
        self.assertEqual(d.calls[-1][1]['targets']['M'],160)
        for angle in range(50,161,10):
            d.move(dict(M=angle),150,lip=True)
            self.assertEqual(d.calls[-1][1]['targets']['M'],200-angle)
        for a,t in [(161,150),(149,150),(150,149)]:
            with self.assertRaises(ValueError):d.move(dict(M=a),t,lip=True)
        d.move(dict(M=40),1800,lip=True)
        self.assertEqual(d.last['M'],40)
        for strength,peak in [(75,130),(100,160)]:
            jaw=Jaw(strength)
            self.assertEqual(jaw.target(4500,True),peak)
            self.assertEqual(jaw.target(0,True),40)

    def test_partial_cues(self):
        for k,cues in zip(['in','cheer','tom','call','end'],[
                ['马国成','传金陵马国成'],['别丢份','咱别丢人啊'],['精神点','对精神一点'],
                ['好样的','看他怎么办'],['好好','好！好！']]):
            scene=SCENES['ma_'+k]
            for cue in cues:self.assertTrue(matches(scene,cue),cue)
            for bad in ('嗯','你好','没听见','吃饭了吗','你到底还不还书','你有几条鱼'):
                self.assertFalse(matches(scene,bad),(k,bad))
