"""Catalog overrides for static picture references. Original motion takes stay intact."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
# Source of the actual photographed peak. Each row covers ten consecutive IDs.
SELECTION="""
S001 B007 B021 B464 S005 B005 B406 B063 S009 B007
S011 B055 B305 S014 B225 S016 B055 S018 S019 S020
S021 S022 B073 B223 B033 B303 S027 B364 S029 S030
S031 S032 B001 S034 B464 S036 S037 S038 S039 S040
B033 S042 S043 S044 S045 S046 S047 S048 S049 S050
S051 S052 S053 S054 S055 S056 B021 S058 S059 S060
S061 S062
""".split()
MEME='B482 B021 B007 B086 M005 B205 M007 B345 B048 M010 B056 B406 B051 B281'.split()
TITLES={'M001':'尼克杨问号','M002':'Doge · 偷笑','M003':'王境泽 · 真香','M006':'我是谁？','S003':'憨豆式挑眉','S006':'你说什么？','S007':'姚明笑','S015':'嘿！','S016':'来打我呀','S017':'娘娘我错了','S029':'一开始我是拒绝的','S033':'Duang','S058':'我就静静地笑了'}
NOTES={'M001':'一边眉头抬得更高，嘴角微微打开，像在反问。','M003':'仰头、抬眉、张嘴，停在最开心的一刻。','S001':'压住眉心，嘴半张，停在难以置信的那一刻。','S003':'眉毛拉开高低差，嘴巴紧闭。','S006':'眉头一高一低，嘴巴微张，保留错愕。','S015':'眉头朝中间狠压，两边眉尾翘起。','S016':'眉心压低，嘴巴张大。','B501':'眉毛微压，嘴角上提。','B503':'脸往上抬，笑意比上一版更明显。'}
def freezes():
 assert len(SELECTION)==62 and len(MEME)==14
 choices={**{f'S{i:03}':s for i,s in enumerate(SELECTION,1)},**{f'M{i:03}':s for i,s in enumerate(MEME,1)},'B501':'B501','B503':'B503'}
 result={k:dict(id=k,poseId=v,note=NOTES.get(k,'')) for k,v in choices.items()}
 for k,v in TITLES.items():result[k]['title']=v
 result['M001'].update(actor='尼克杨',ref='refs/refNick.jpg',origin='https://knowyourmeme.com/memes/confused-nick-young-swaggy-p')
 for t in json.loads((ROOT/'src/classics.json').read_text()):
  result[t['id']]=t
 return result
def merge(data):
 chosen=freezes()
 for item in data:
  k=item['id']
  if k in chosen:item.update(chosen[k])
  if k in ('B502',) or (k[0]=='R' and int(k[1:])>=13):item['videoRef']=True
 for item in chosen.values():
  if item.get('classic'):data.append(dict(item,joined=True,secs=0))
 for item in data:
  if item.get('poseId'):
   item.update(freeze=True,joined=True)
 return data

def static_plans():
 from bear import HOME,compile_scene
 from math import ceil
 poses={r['id']:r for r in json.loads((ROOT/'分镜.json').read_text())}
 plans={}
 for k,item in freezes().items():
  shot=item['poseId']
  row=poses[shot]
  if not (ROOT/'takes'/f'{shot}.json').is_file() or not (ROOT/'still'/f'{shot}.jpg').is_file():
   raise ValueError('missing take '+shot)
  peak=HOME.copy()
  for f in row['frames'][:row['peak']+1]:peak.update(f['targets'] or HOME)
  if peak!=row['pose'] or set(peak)!=set(HOME):raise ValueError('mismatched position '+shot)
  speed=max([850]+[ceil(abs(peak[c]-HOME[c])*1000/(12 if c in 'DP' else 55)) for c in peak])
  # Two dwell intervals. The second is an unchanged target so the driver sends no motion.
  plan=dict(id=k,frames=[dict(targets=peak,ms=speed,hold=1750),
       dict(targets={'M':peak['M']},ms=1500,hold=750),dict(targets={},ms=speed,hold=120)])
  _,steps=compile_scene(plan)
  if steps[1][0] or {**HOME,**steps[0][0]}!=peak:raise ValueError('not a single pose '+k)
  plans[k]=plan
 return plans
