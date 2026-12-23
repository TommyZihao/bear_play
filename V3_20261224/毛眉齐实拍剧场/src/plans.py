from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parent))
from bear import HOME,compile_scene
head=set('FGWSAUMEXDP')
history='wave ripple brow giggle yes no hello left right curious surprise sleepy queen cannon throne tao court ma_tom ma_call ma_call ma_call kx_ask kx_stop kx_right kx_hero'.split()
def plans():
 ids={p.stem for p in (ROOT/'takes').glob('*.json')}
 p={t['id']:{'id':t['id'],'frames':t['frames']} for t in json.loads((ROOT/'分镜.json').read_text()) if t['id'] in ids}
 assert set(p)==ids
 old={s['id']:s for s in json.loads((ROOT.parent/'scenes.json').read_text())}
 for num,key in enumerate(history,1):
  frames=old[key]['frames']
  if num in (19,20,21,25):
   start,end={19:(0,4),20:(10,17),21:(19,23),25:(6,12)}[num]
   pose=HOME.copy()
   for f in frames[:start+1]:
    if not f['targets']:pose=HOME.copy()
    pose.update(f['targets'])
   frames=[dict(ms=1800,hold=frames[start]['hold'],targets=pose),*frames[start+1:end],dict(ms=1800,hold=180,targets={})]
  k='R%03d'%num
  p[k]=dict(id=k,frames=frames)
 p['B101X']=json.loads((ROOT/'src'/'smirk.json').read_text())
 from freeze import static_plans
 p.update(static_plans())
 for k,t in p.items():
  try:
   used,seq=compile_scene(t)
   if not set(used)<=head:raise ValueError('only head allowed')
   state=HOME.copy()
   for delta,_,_ in seq:state.update(delta)
   if state!=HOME:raise ValueError('not home')
  except Exception as exc:raise ValueError(k) from exc
 return p
if __name__=='__main__':print(len(plans()),'validated')
