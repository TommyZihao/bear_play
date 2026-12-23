"""展会自定义台词的离线测试。用模拟串口、语音服务与扬声器时钟。"""
from copy import deepcopy
from io import BytesIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch

from console import Console
from q1_audio import Output,with_sound
from stage import Panel,SCENES,Stage
from test_stage import FakeDriver


class CustomSpeechTest(unittest.TestCase):
    def setUp(self):
        quiet=patch('stage.print')
        self.log=quiet.start()
        self.addCleanup(quiet.stop)
        self.voice=Mock()
        self.voice.ready.return_value=True
        self.stage=Stage('test',factory=lambda _:FakeDriver(),voice=self.voice)

    def test_replaces_original_for_one_run_only(self):
        before=deepcopy(SCENES)
        self.assertTrue(self.stage.current()['customSpeech'])
        for sid,scene in SCENES.items():
            if scene.get('role'):continue
            with self.subTest(sid=sid):
                self.voice.send.reset_mock()
                self.stage.play(sid,text='  欢迎光临展台！  ')
                self.stage.worker.join(1)
                self.assertTrue(self.stage.current()['success'])
                self.voice.send.assert_called_once_with('欢迎光临展台！')
                self.assertNotIn('欢迎光临展台',str(self.stage.current()))
        self.assertEqual(SCENES,before)
        self.assertNotIn('欢迎光临展台',str(self.log.call_args_list))
        self.voice.send.reset_mock()
        self.stage.play('queen')
        self.stage.worker.join(1)
        self.voice.send.assert_not_called()

    def test_reject_before_start(self):
        for text in (None,1,False,[],{},'','  ','\u200b','熊'*101,'你好\n','\x00熊','熊\u2028熊','\ud800'):
            with self.subTest(text=repr(text)), self.assertRaises(ValueError):
                self.stage.play('wave',text=text)
        for sid,extra in [('ma_tom',{}),('ma_in',{}),('wave',dict(token='')),('wave',dict(sound=False))]:
            with self.assertRaises(ValueError):
                self.stage.play(sid,text='早上好',**extra)
        self.stage.cast=Mock()
        with self.assertRaises(ValueError):self.stage.play('wave',text='早上好')
        self.stage.cast.trigger.assert_not_called()
        self.stage.cast=None
        self.stage.driver=FakeDriver()
        with self.assertRaises(ValueError):self.stage.play('wave',text='早上好')
        self.stage.driver=None
        self.voice.ready.return_value=False
        with self.assertRaises(ValueError):self.stage.play('wave',text='早上好')
        self.assertIsNone(self.stage.worker)
        self.voice.send.assert_not_called()

    def test_no_fallback_or_echo_on_sdk_error(self):
        with self.assertRaises(RuntimeError):Output(dict(SCENES['wave'],customSpeech=True),False)
        with self.assertRaises(RuntimeError):Output(dict(SCENES['queen'],customSpeech=True),True)
        self.voice.send.side_effect=RuntimeError('私有台词')
        self.stage.play('queen',text='私有台词')
        self.stage.worker.join(1)
        self.voice.send.assert_called_once()
        self.assertFalse(self.stage.current()['success'])
        self.assertNotIn('私有台词',str(self.stage.current()))
        self.assertNotIn('私有台词',str(self.log.call_args_list))

    def test_http_proxy(self):
        console=Console()
        console.request=Mock(return_value={'run':3})
        def post(body,path='/play'):
            panel=Panel.__new__(Panel)
            panel.server=SimpleNamespace(stage=console)
            panel.allowed=Mock(return_value=True)
            panel.path=path
            panel.headers={'Content-Length':str(len(body))}
            panel.rfile=BytesIO(body)
            panel.respond=Mock()
            panel.do_POST()
            return panel.respond.call_args[0][0]
        payload=dict(id='hello',strength=75,sound=True,token=None)
        self.assertTrue(post(json.dumps(payload).encode())['ok'])
        console.request.assert_called_once_with('/play',payload)
        payload['text']='🐻'*100
        for escape in (True,False):
            console.request.reset_mock()
            self.assertEqual(post(json.dumps(payload,ensure_ascii=escape).encode()),dict(ok=True,run=3))
            console.request.assert_called_once_with('/play',payload)
        console.request.reset_mock()
        for changes in (dict(text=None),dict(token='x'),dict(sound=False),dict(other=42),dict(text='🐻'*101)):
            self.assertFalse(post(json.dumps(dict(payload,**changes)).encode())['ok'])
        self.assertFalse(post(b' '*256+b'{"id":"hello","strength":75}')['ok'])
        self.assertFalse(post(b' '*256+b'{}','/stop')['ok'])
        self.assertFalse(post(b' '*2048+json.dumps(payload).encode())['ok'])
        console.request.assert_not_called()


class CustomMonitorTest(unittest.TestCase):
    def simulate(self,signal,interrupt=False):
        scene=dict(SCENES['brow'],line='欢迎大家',customSpeech=True,sayMs=0)
        output=Output(scene)
        output.open=Mock()
        output.close=Mock()
        driver=FakeDriver()
        clock=[0.]
        def wait(ms):
            clock[0]+=ms/1000
            if interrupt and clock[0]>9:driver.cancel.set()
            driver.active()
        def sample():
            if output.started is not None and signal(clock[0]-output.started):
                output.heard=True
                output.peak=1800
                output.last_sound=clock[0]
        output.sample=sample
        driver.wait=wait
        speak=Mock()
        self.moves=[]
        with patch('q1_audio.time.monotonic',new=lambda:clock[0]):
            try:
                with_sound(driver,scene,100,Mock(),speak,output,
                           lambda angle:self.moves.append((clock[0]-output.started,angle)))
            finally:
                speak.assert_called_once_with('欢迎大家')
                output.close.assert_called_once()
                self.assertEqual(driver.ops()[-1],'stop')
                self.elapsed=clock[0]-output.started

    def test_speech_outlasts_expression_and_mid_sentence_pause(self):
        self.simulate(lambda t:0.4<t<7 or 7.9<t<15)
        self.assertTrue(any(t>12 and angle>40 for t,angle in self.moves))
        self.assertEqual(self.moves[-1][1],40)
        self.assertTrue(16.3<self.elapsed<21)

    def test_no_sound_timeout_and_stop(self):
        with self.assertRaisesRegex(RuntimeError,'未检测到声音'):
            self.simulate(lambda t:False)
        self.assertTrue(10<=self.elapsed<14)
        with self.assertRaisesRegex(RuntimeError,'超时'):
            self.simulate(lambda t:True)
        self.assertTrue(60<=self.elapsed<65)
        with self.assertRaises(InterruptedError):
            self.simulate(lambda t:True,interrupt=True)
        self.assertLess(self.elapsed,9)


if __name__=='__main__':
    unittest.main()
