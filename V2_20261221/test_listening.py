import unittest
from unittest.mock import patch,Mock
from stage import Stage,SCENES
from cast import Cast
from test_stage import FakeDriver
from dialogue import Listener
import base64

class ListeningTests(unittest.TestCase):
    def test_renew_only_active_turn(self):
        st=Stage('test')
        with patch('cast.NativeDriver',FakeDriver):
            c=st.cast=Cast(st,SCENES,'a'*32,'ma_in',False)
        c.waiting=True
        c.listen_until=27
        with patch('stage.time.monotonic',return_value=20):
            for name,token in [('ma_in','b'*32),('ma_call',c.token)]:
                with self.assertRaises(ValueError):st.listening(name,token)
            self.assertEqual(c.listen_until,27)
            self.assertTrue(st.listening('ma_in',c.token)['ok'])
            self.assertEqual(c.listen_until,47)
            self.assertFalse(c.accepted)
            self.assertFalse(c.driver.calls)
            c.waiting=False
            with self.assertRaises(ValueError):st.listening('ma_in',c.token)
        c.waiting=True
        with patch('stage.time.monotonic',return_value=48):
            with self.assertRaises(ValueError):st.listening('ma_in',c.token)
    def test_second_pass(self):
        l=Listener()
        l.fast=object()
        l.ready=True
        l.engine='Paraformer Small + SenseVoice'
        data=base64.b64encode(b'\x10\x05'*6000).decode()
        for results,passes,matched in [(['上堂回话'],1,True),(['嗯'],1,False),
                (['无关','上堂回话'],2,True),(['其他','我想吃饭'],2,False)]:
            l.transcribe=Mock(side_effect=results)
            self.assertEqual(l.judge(SCENES['ma_in'],data)['matched'],matched)
            self.assertEqual(l.transcribe.call_count,passes)
