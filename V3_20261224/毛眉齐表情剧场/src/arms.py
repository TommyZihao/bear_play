from mkjob import *
armby=[
 ('挥手招呼',[1,13,17,143,166,486]),
 ('双手欢呼',[19,37,99,161,164,201,207]),
 ('摊手反问',[8,22,27,105,241,247]),
 ('请看这边',[5,29,40,102,133,253]),
 ('举手抢答',[4,23,74,410,429,471]),
 ('委屈摊手',[51,53,56,59,326,344]),
 ('摆手婉拒',[39,46,80,441,446,451]),
 ('抬手致意',[31,36,38,94,185,190]),
 ('轻轻鼓掌',[7,15,100,435,470,497]),
 ('叉腰不服',[3,42,45,49,50,91,286,310])
]
d=json.load(open('bear.json'))
selected=[]
for g,ns in armby:
 for n in ns:
  t=d[n-1]
  assert 'arm' not in t
  t['arm']=g
  selected.append(t)
Path('arm.json').write_text(json.dumps(selected,ensure_ascii=False))
with open('arms.test','w') as f:
 for i,(g,ns) in enumerate(armby):
  a=d[ns[0]-1]
  v=vector(a['pose'])+gesture(a,.53)
  f.write(f'arm{i} 320 1 1 1 0\n10 '+' '.join(map(str,v))+'\n')
