"""Seven beats, both strengths, and a fail-closed mouth interlock."""
import unittest
from unittest.mock import patch, Mock
from bear import HOME,compile_scene
from cast import MA as CUES,Cast
from stage import SCENES
from test_stage import FakeDriver
from upper import REST,guarded,pose,verify_base,SCORE

class RehearsalTests(unittest.TestCase):
    def test_cue_sequence(self):
        self.assertEqual([k for k in CUES if SCENES[k].get('original')],['ma_tom','ma_call'])
        self.assertEqual([k for k in CUES if SCENES[k].get('silent')],['ma_in','ma_cheer','ma_end'])
        self.assertEqual(len(SCENES['ma_call']['subs']),11)
        st=Mock()
        with patch('cast.NativeDriver',FakeDriver):
            show=Cast(st,SCENES,'a'*32,'ma_in',False)
        show.waiting=True
        with self.assertRaises(ValueError):show.trigger('ma_in',100,True,show.token)
        show.accepted=True
        with self.assertRaises(ValueError):show.trigger('ma_in',100,True,'b'*32)
        with self.assertRaises(ValueError):show.trigger('ma_call',100,True,show.token)

    def test_smile(self):
        for scene in SCENES.values():
            for amount in [75,100]:
                face=dict(HOME)
                for target,_,_ in compile_scene(scene,amount)[1]:
                    face.update(target)
                    if face['M']>40:
                        self.assertLess(face['A'],90)
                        self.assertGreater(face['U'],120)
        d=FakeDriver()
        d.connect()
        d.move(dict(HOME),1800)
        with self.assertRaises(ValueError):d.move({'M':55},300,lip=True)
        d.move(dict(A=72,U=138),400)
        d.move(dict(M=55),300,lip=True)
        for target in [dict(A=92),dict(U=119)]:
            with self.assertRaises(ValueError):d.move(target,550)

    def test_arm_score(self):
        verify_base(REST)
        for k,score in SCORE.items():
            for t in range(0,round(score[-1][0]*100)+2):
                offset=pose(k,t/100)
                self.assertLessEqual(max(map(abs,offset)),1.34)
                self.assertEqual(guarded(REST,offset)[:2],list(REST[:2]))
            self.assertEqual(pose(k,score[-1][0]),(0.,)*8)
        self.assertLess(pose('ma_call',14)[4],-1.20)
        self.assertLess(pose('ma_tom',1.4)[6],-.9)
        self.assertLess(pose('ma_call',23)[3],-1.1)
        self.assertGreater(pose('ma_call',25)[1],.85)
        self.assertLess(pose('ma_call',25)[5],-.85)

    def test_footwork(self):
        from footwork import velocity,MARKS
        for cue in ('ma_in','ma_cheer','ma_call','ma_tom','kx_hero'):
            path=[velocity(cue,t/100) for t in range(500)]
            for x,y in path:
                self.assertFalse(x and y)
                self.assertLessEqual(max(abs(x),abs(y)),.25)
            self.assertEqual(sum(abs(x)+abs(y)>0 for x,y in path),100 if cue in MARKS else 0)
            self.assertEqual([sum(v) for v in zip(*path)],[0.,0.])

    def test_kx_lines(self):
        from cast import KX
        from dialogue import matches
        self.assertEqual(len(KX),8)
        for k in KX:
            s=SCENES[k]
            self.assertTrue(matches(s,s['short']))
            self.assertFalse(matches(s,'明天再说'))
            self.assertEqual(s['role'] in ('弘历','王爷'),True)
