import unittest
from unittest.mock import Mock,patch
from contextlib import redirect_stdout
from io import StringIO
from stage import SCENES, Stage
from dialogue import matches
from native import test_paw as move_paw, PAWS
from test_stage import FakeDriver
from bear import LIMITS

class DuetTests(unittest.TestCase):
    def test_cue_is_specific(self):
        lines=[s for s in SCENES.values() if 'role' in s]
        self.assertEqual(len(lines),13)
        for s in lines:
            self.assertTrue(matches(s,s['cue']+'！'))
            self.assertFalse(matches(s,''))
            for other in lines:
                if s!=other and s['id'][:2]==other['id'][:2]:self.assertFalse(matches(s,other['cue']))
        self.assertFalse(matches(SCENES['ma_end'],'你有几条鱼'))
        self.assertFalse(matches(SCENES['ma_call'],'你到底还不还书'))
        self.assertTrue(matches(SCENES['ma_in'],'船精灵副将吗过程'))
        self.assertTrue(matches(SCENES['ma_in'],'船吗国成上膛回话'))
    def test_only_sdk_for_non_drama(self):
        voice=Mock()
        stage=Stage('test',factory=lambda key:FakeDriver(),voice=voice)
        with redirect_stdout(StringIO()):
            for k,s in SCENES.items():
                voice.reset_mock()
                stage.play(k,100,True)
                stage.worker.join(1)
                self.assertTrue(stage.current()['success'])
                if 'original' in s or s.get('silent'):voice.send.assert_not_called()
                else:voice.send.assert_called_once_with(s['line'])
    def test_single_paw_bounds(self):
        for k,limits in [('I',(80,115)),('K',(70,105))]:
            self.assertEqual(tuple(LIMITS[k][:2]),limits)
            d=FakeDriver()
            d.close=Mock()
            with redirect_stdout(StringIO()):move_paw(k,d)
            self.assertEqual(d.ops()[-1],'stop')
            self.assertTrue(all(limits[0]<=a<=limits[1] for a in PAWS[k]))
            self.assertEqual([q['targets'] for op,q in d.calls if op=='move'],[{k:a} for a in PAWS[k]])
            with patch.dict(PAWS,{k:[limits[1]+1]}):
                with self.assertRaises(ValueError):move_paw(k,d)
