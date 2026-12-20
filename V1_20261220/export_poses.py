"""提取各段有代表性的定格，供原工作台「我的表情」导入。"""
import json
from stage import ROOT, SCENES, compile_scene
from bear import HOME,board_targets

frames={'wave':2,'ripple':3,'queen':3,'throne':3,'cannon':5,'tao':3,'court':4,
        'brow':0,'curious':2,'hello':2,'left':3,'right':3,
        'yes':1,'no':1,'giggle':2,'sleepy':2,'surprise':2}
poses={}
for name,index in frames.items():
    scene=SCENES[name]
    targets=HOME.copy()
    for t,ms,hold in compile_scene(scene)[1][:index+1]:
        targets.update(t)
    poses[scene['name']]=board_targets(targets)
if __name__=='__main__':
    (ROOT/'毛眉齐定格表情.json').write_text(json.dumps(poses,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
