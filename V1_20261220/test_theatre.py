import wave
import unittest
from unittest.mock import Mock
from stage import Stage, SCENES, ROOT
from bear import compile_scene
from test_stage import FakeDriver

class TheatreTest(unittest.TestCase):
    @unittest.skipUnless((ROOT/'original').is_dir(), '另需本地授权音频，见 AUDIO.md')
    def test_tracks(self):
        for scene in SCENES.values():
            if 'original' not in scene:continue
            with self.subTest(id=scene['id']), wave.open(str(ROOT/'original'/(scene['id']+'.wav'))) as w:
                self.assertEqual(w.getnchannels(),1)
                self.assertAlmostEqual(1000*w.getnframes()/w.getframerate(),
                                       sum(f['ms']+f['hold'] for f in scene['frames']),delta=.1)
                self.assertTrue(any(w.readframes(w.getnframes())))

    def test_mirror(self):
        for power in (75,100):
            ready,plan=compile_scene(SCENES['wave'],power)
            self.assertEqual(set(ready),set('FWGS'))
            for i,(t,ms,h) in enumerate(plan[:-1]):
                self.assertEqual(t['F'],t['W'])
                self.assertEqual(t['G'],t['S'])
                direction=1 if i%2==0 else -1
                # 眉尾标定反向，同号偏移产生反向物理运动。
                self.assertGreaterEqual(direction*(t['F']-100),18)
                self.assertGreaterEqual(direction*(t['G']-100),28)
    def test_theatre_uses_full_head(self):
        scenes=[s for s in SCENES.values() if s.get('source') and s['source']!='眉毛绝活' and not s.get('role')]
        self.assertEqual(len(scenes),5)
        for s in scenes:
            self.assertEqual(len(compile_scene(s)[0]),11)
            self.assertTrue(s['cue'] and s['line'])

    def test_tts_once_or_none(self):
        for enabled in (False,True):
            voice=Mock()
            stage=Stage('test',factory=lambda _:FakeDriver(),voice=voice)
            stage.play('hello',100,enabled)
            stage.worker.join(1)
            self.assertTrue(stage.current()['success'])
            if enabled:
                voice.send.assert_called_once_with(SCENES['hello']['line'])
            else:
                voice.send.assert_not_called()
