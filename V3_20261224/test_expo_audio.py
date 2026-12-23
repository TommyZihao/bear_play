"""Exercise the actual WAVs and stage routing without a robot or audio device."""
import unittest
from unittest.mock import patch,Mock
from q1_audio import Output, warm_expo, envelope_for
from stage import SCENES, Stage, NativeDriver, ROOT
from test_stage import FakeDriver
from contextlib import nullcontext

@unittest.skipUnless((ROOT/'expo_voice').is_dir(), '另需本地展会配音，见 AUDIO.md')
class ExhibitionVoiceTest(unittest.TestCase):
    def test_preload_and_select(self):
        envelope_for.cache_clear()
        self.assertEqual(warm_expo(SCENES.values()),12)
        misses=envelope_for.cache_info().misses
        for s in SCENES.values():
            out=Output(dict(s,expo=True))
            if s.get('role') or s.get('original'):
                self.assertFalse(out.preset)
                continue
            self.assertTrue(out.preset and out.recorded)
            self.assertTrue(out.file.is_file())
            self.assertEqual(out.file.parent.name,'expo_voice')
            self.assertTrue(any(v>320 for v in out.envelope))
            self.assertFalse(Output(s).recorded)
            self.assertTrue(Output(dict(s,expo=True),False).preset)
        self.assertEqual(envelope_for.cache_info().misses,misses)

    def test_exact_text_only(self):
        s=dict(SCENES['hello'],customSpeech=True,expo=True)
        a=Output(dict(s,line=SCENES['left']['line']))
        self.assertEqual(a.file,Output(dict(SCENES['left'],expo=True)).file)
        self.assertFalse(Output(dict(s,line=s['line']+'再见')).recorded)
        with patch('q1_audio.envelope_for',side_effect=ValueError):
            self.assertFalse(Output(s).recorded)

    def test_no_duplicate_speaker(self):
        voice=Mock()
        voice.ready.return_value=True
        driver=FakeDriver()
        driver.close=Mock()
        stage=Stage('test',factory=lambda _:driver,voice=voice)
        def perform(d,scene,power,report,speak,audio,mouth):
            audio.sample=Mock()
            audio.start()
            speak(scene['line'])
        with patch('stage.automatic_writers',return_value=nullcontext()),patch('stage.NativeDriver',FakeDriver), \
             patch('stage.with_sound',side_effect=perform),patch('q1_audio.subprocess.Popen') as spawn,patch('stage.print'):
            stage.play('hello',expo=True)
            stage.worker.join(2)
            self.assertTrue(stage.current()['success'])
            voice.send.assert_not_called()
            spawn.assert_called_once()
            self.assertEqual(spawn.call_args.args[0][0],'paplay')
            self.assertIn('expo_voice',spawn.call_args.args[0][-1])
            stage.play('hello',expo=True,text='新台词不会放旧音频')
            stage.worker.join(2)
            self.assertTrue(stage.current()['success'])
            spawn.assert_called_once()
            voice.send.assert_called_once_with('新台词不会放旧音频')
