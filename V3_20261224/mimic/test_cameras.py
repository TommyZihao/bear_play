import unittest
from unittest.mock import patch

import app
import camera_inputs as cameras


class Devices(unittest.TestCase):
    def test_only_video_and_default_by_name(self):
        log = """[av] AVFoundation video devices:
[av] [0] USB webcam
[av] [1] FaceTime高清相机
[av] [2] OBS Virtual Camera
[av] [3] Capture screen 0
[av] AVFoundation audio devices:
[av] [0] FaceTime microphone"""
        devices = cameras.parse_inputs(log)
        self.assertEqual(len(devices), 3)
        self.assertEqual(devices[cameras.DEFAULT], (1, 'FaceTime高清相机'))
        changed = cameras.parse_inputs(log.replace('[0] USB', '[5] USB'))
        usb = next(k for k,v in devices.items() if v[1]=='USB webcam')
        self.assertEqual(changed[usb], (5, 'USB webcam'))
        with patch.object(cameras, 'inputs', return_value=changed):
            self.assertEqual(cameras.resolve(usb)[0], 5)
            del changed[usb]
            with self.assertRaises(RuntimeError):
                cameras.resolve(usb)

    def test_distinguish_duplicate_names(self):
        result = cameras.parse_inputs('AVFoundation video devices:\n[0] USB\n[1] USB')
        self.assertEqual(list(result.values()), [(0, 'USB (1)'), (1, 'USB (2)')])
        self.assertNotIn(cameras.DEFAULT, result)


class Switching(unittest.TestCase):
    def setUp(self):
        self.s = app.Studio()
        self.s.sources = {'facetime':'FaceTime HD Camera','usb':'USB'}

    def test_modes_share_choice_new_page_defaults_to_builtin(self):
        s = self.s
        self.assertEqual(s.issue('a','beat')['source'], 'facetime')
        s.issue('a','source','usb')
        for mode in ('arms', 'ears'):
            self.assertEqual(s.issue('a','mode',mode)['source'], 'usb')
        self.assertEqual(s.issue('b','beat')['source'], 'facetime')

    def test_block_unknown_or_live_switch(self):
        s = self.s
        with self.assertRaises(ValueError):
            s.issue('a','source','anything')
        s.active = True
        with self.assertRaises(ValueError):
            s.issue('a','source','usb')
        self.assertEqual(s.source, 'facetime')

    def test_camera_change_discards_old_pose_and_recovery(self):
        s = self.s
        s.issue('a','mode','arms')
        s.cam = s.open = s.recovering = True
        s.auto_ticket = 'old'
        s.cal.base = {'yaw': 1}
        s.remember()
        s.jpeg = b'old'
        s.issue('a','source','usb')
        self.assertFalse(s.profiles or s.cal.base or s.jpeg or s.cam or s.recovering or s.auto_ticket)
        self.assertEqual(s.camera_epoch, 1)
        s.issue('a','source','facetime',auto_live=True)
        self.assertTrue(s.auto_ticket)
        self.assertNotEqual(s.auto_ticket, 'old')
        s.issue('a','stop')
        s.issue('a','source','usb',auto_live=True)
        self.assertFalse(s.auto_ticket)
