"""表情剧场离线回归测试。运行 python3 -B -m unittest -v test_stage"""
import threading
import unittest
from unittest.mock import patch

from bear import Driver, HOME, board_targets, LIMITS, compile_scene, perform
from stage import SCENES, Stage


class FakeDriver(Driver):
    """只模拟控制器回执与计时，保留 Driver 的校验、取消和会话逻辑。"""
    def __init__(self):
        super().__init__('0' * 32)
        self.calls = []
        self.replies = {}

    def call(self, op, **data):
        self.calls.append((op, data))
        if op in self.replies:
            reply = self.replies[op]
            if isinstance(reply, Exception):
                raise reply
            return reply
        if op == 'move':
            fields = [c + format(500 + a * 10, '04d') for c, a in data['targets'].items()]
            return {'msg': ','.join(['!M', str(data['ms'])] + fields)}
        return {'connect': {'epoch': 'test'}, 'ping': {},
                'stop': {'msg': '已发送 !STOP，串口已释放'}}[op]

    def wait(self, ms):
        self.active()

    def ops(self):
        return [op for op, _ in self.calls]


class OfflineTests(unittest.TestCase):
    def setUp(self):
        no_http = patch('http.client.HTTPConnection', side_effect=AssertionError('禁止联网'))
        no_http.start()
        self.addCleanup(no_http.stop)
        quiet = patch('stage.print')
        quiet.start()
        self.addCleanup(quiet.stop)
        self.driver = FakeDriver()
        self.stage = Stage('test', factory=lambda _: self.driver)

    def finish(self):
        self.stage.worker.join(2)
        status = self.stage.current()
        self.assertFalse(status['busy'])
        return status

    def test_scenes(self):
        self.assertTrue({'brow', 'curious', 'hello', 'left', 'right', 'yes', 'no',
                         'giggle', 'sleepy', 'surprise'} <= set(SCENES))
        self.assertEqual(HOME, dict(A=90, U=120, F=100, G=100, W=100, S=100,
                                    E=110, X=50, M=40, D=75, P=90))
        channels = set()
        for name, scene in SCENES.items():
            for strength in (75, 100):
                with self.subTest(name=name, strength=strength):
                    d = FakeDriver()
                    perform(d, scene, strength)
                    moves = [data for op, data in d.calls if op == 'move']
                    first = moves[0]
                    self.assertGreaterEqual(first['ms'], 1500)
                    self.assertEqual(first['targets'], board_targets({c: HOME[c] for c in d.last}))
                    self.assertEqual(board_targets(d.last), first['targets'])
                    self.assertEqual(d.ops().count('connect'), 1)
                    self.assertEqual(d.ops()[-1], 'stop')
                    self.assertFalse(d.epoch)
                    pose = board_targets(HOME)
                    for seq, m in enumerate(moves, 1):
                        self.assertIs(m['hands'], False)
                        self.assertEqual(m['seq'], seq)
                        self.assertTrue(350 <= m['ms'] <= 2500)
                        for c, a in m['targets'].items():
                            channels.add(c)
                            self.assertIn(c, HOME)
                            lo, hi, _ = LIMITS[c]
                            self.assertTrue(lo <= a <= hi)
                            speed = 12 if c in 'DP' else 55
                            self.assertLessEqual(abs(pose[c]-a)*1000, speed*m['ms'])
                        pose.update(m['targets'])
                    self.assertEqual(pose, board_targets(HOME))
        self.assertEqual(channels, set(HOME))

    def test_left_brow_only(self):
        for strength, peak in [(100, 120), (75, 115)]:
            ready, plan = compile_scene(SCENES['brow'], strength)
            self.assertEqual(ready, {'F': 100})
            self.assertEqual([t for t, _, _ in plan], [{'F': peak}, {'F': 100}])

    def test_bad_targets_refused_before_connect(self):
        for targets in [{'I': 90}, {'K': 90}, {'H': 90}, {'F': 141}, {'P': 131},
                        {'F': 120.0}, {'A': '80'}, {'S': True}, {'D': 59}, {'M': 39}]:
            scene = {'frames': [dict(ms=1500, hold=0, targets=t)
                                for t in [{'F': 105}, targets, {}]]}
            with self.subTest(targets=targets):
                with self.assertRaises(ValueError):
                    perform(self.driver, scene)
                with self.assertRaises(ValueError):
                    self.driver.move(targets, 1500)
        self.assertFalse(self.driver.calls)

    def test_unknown_scene_invalid_strength_and_preview(self):
        for name, strength in [('unknown', 100), ('hello', 101), ('brow', 75.0)]:
            with self.assertRaises(ValueError):
                self.stage.play(name, strength)
        with self.assertRaises(ValueError):
            Stage('', factory=lambda _: self.driver).play('hello')
        self.assertFalse(self.driver.calls)

    def test_invalid_plans(self):
        for frames in [[({'F': 105}, 800, 0), ({'W': 105}, 800, 0)],
                       [({'P': 99}, 350, 0), ({}, 1000, 0)],
                       [({'F': 105}, 800, -1), ({}, 1000, 0)],
                       [({'F': 105}, 800, 0), ({}, 0, 0)]]:
            with self.assertRaises(ValueError):
                perform(self.driver, {'frames': [dict(targets=t, ms=m, hold=h)
                                                  for t, m, h in frames]})
        self.assertFalse(self.driver.calls)

    def test_normal_completion(self):
        run = self.stage.play('brow')
        status = self.finish()
        self.assertTrue(status['success'])
        self.assertEqual(status['run'], run)
        self.assertEqual(self.driver.ops().count('stop'), 1)

    def test_stop_while_busy(self):
        waiting = threading.Event()
        def wait(ms):
            waiting.set()
            self.driver.cancel.wait(2)
            self.driver.active()
        self.driver.wait = wait
        self.stage.play('curious')
        self.assertTrue(waiting.wait(1))
        with self.assertRaises(ValueError):
            self.stage.play('brow')
        self.stage.stop()
        self.assertFalse(self.finish()['success'])
        self.assertEqual(self.driver.ops().count('move'), 1)
        self.assertEqual(self.driver.ops()[-1], 'stop')

    def test_occupied_controller(self):
        self.driver.replies['connect'] = RuntimeError('已占用')
        self.stage.play('brow')
        self.assertFalse(self.finish()['success'])
        self.assertEqual(self.driver.ops(), ['connect'])

    def test_lost_session_never_stops_another_owner(self):
        self.driver.replies.update(move=RuntimeError('连接失效'), ping=RuntimeError('连接失效'))
        self.stage.play('brow')
        status = self.finish()
        self.assertFalse(status['success'])
        self.assertFalse(status['ready'])
        self.assertNotIn('stop', self.driver.ops())
        self.assertEqual(self.driver.ops().count('connect'), 1)
        with self.assertRaises(ValueError):
            self.stage.play('hello')

    def test_wrong_move_receipt(self):
        self.driver.replies['move'] = {'msg': '!M,1800,W1500'}
        self.stage.play('brow')
        self.assertFalse(self.finish()['success'])
        self.assertFalse(self.driver.last)
        self.assertEqual(self.driver.ops().count('move'), 1)
        self.assertEqual(self.driver.ops()[-1], 'stop')

    def test_retry_bounded(self):
        self.driver.replies['move'] = {'retry': True}
        self.stage.play('brow')
        self.assertFalse(self.finish()['success'])
        self.assertEqual(self.driver.ops().count('move'), 3)
        self.assertEqual(self.driver.ops()[-1], 'stop')

    def test_unconfirmed_stop_prevents_restart(self):
        self.driver.replies['stop'] = {}
        self.stage.play('brow')
        status = self.finish()
        self.assertFalse(status['success'])
        self.assertFalse(status['ready'])
        with self.assertRaises(ValueError):
            self.stage.play('hello')


if __name__ == '__main__':
    unittest.main()
