from pathlib import Path
import json,random,math,sys,os
from bear import HOME,check,check_smile,board_targets,BOUNDS,compile_scene
out=Path(os.environ.get('APP','..'))
channels='FGWSAUMEXDP'
def vector(t):
 return [t[c] for c in channels]
def pose(*v):
 assert len(v)==11
 return dict(zip(channels,v))
def original(file):
 return [(a[0],pose(*map(int,a[1:]))) for a in [x.split() for x in Path(file).read_text().splitlines() if x.strip() and not x.startswith('#')]]
def clamp(x,a,b):return min(b,max(a,x))
def between(a,b,t):
 return {k:round(a[k]+(b[k]-a[k])*t) for k in a}
def cap(a):
 return {k:int(round(clamp(a[k],*BOUNDS[k]))) for k in a}
def flip(p):
 f,g,w,s,a,u,m,e,x,d,y=vector(p)
 return cap(pose(w,s,f,g,round(90-(u-120)*1.1),round(120+(90-a)/1.1),m,160-x,160-e,d,180-y))
def anim(t,kind,seed):
 # Each cue has its own anticipation, accent and exit.
 rng=random.Random(seed+410)
 p=HOME.copy();seq=[]
 def go(q,duration=430,hold=0):
  nonlocal p
  assert set(q)==set(HOME)
  q=cap(q)
  check(q);check_smile(q)
  mov={k:v for k,v in q.items() if p[k]!=v}
  ms=max([duration]+[math.ceil(abs(q[k]-p[k])*1000/(11.7 if k in 'DP' else 54)) for k in mov])
  if ms>2400:
   go(between(p,q,.5),460)
   go(q,duration,hold);return
  if not mov:
   if seq:seq[-1]['hold']+=hold
   return
  p=q.copy()
  seq.append(dict(ms=ms,hold=hold,targets=mov))
 sign=1 if t['P']>=90 else -1
 strength=rng.choice([.43,.53,.62,.72])
 lead=between(HOME,t,strength)
 lead['M']=40
 # set smile first and release it after closure
 if t['M']>40:
  lead['A']=t['A'];lead['U']=t['U']
 if kind in ['挑眉回眸','耳朵先动','侧目偷笑','欲言又止','摇头拒绝']:
  lead.update(D=72,P=90-5*sign)
  if kind=='耳朵先动':lead.update(E=65 if sign==1 else 100,X=57 if sign==1 else 94)
  if kind=='挑眉回眸':lead.update(W=t['W'],S=t['S'],F=98,G=103)
 elif kind in ['低头偷乐','笑出三拍','抬头亮相','点头应和','先抑后扬']:lead.update(D=rng.randint(68,72),P=89)
 elif kind in ['眉浪过桥','双眉一跳']:lead.update(F=129,W=82,G=141,S=72)
 elif kind in ['蓄力发作','慢慢泄气']:lead.update(D=82,F=120,W=120,G=106,S=106)
 elif kind=='屏息定格':lead.update(F=96,W=94,D=75,P=90)
 go(lead,rng.randint(54,86)*10,rng.choice([80,120,160,220]))
 if kind in ['挑眉回眸','欲言又止','眉浪过桥','先抑后扬','低头偷乐','蓄力发作']:
  sneak=between(lead,t,.66)
  if kind=='挑眉回眸':sneak.update(W=t['W'],S=t['S'],P=t['P'],M=40,D=72)
  if kind=='眉浪过桥':sneak.update(F=87,G=70,W=124,S=136)
  if kind=='欲言又止':sneak.update(F=t['F'],G=t['G'],M=40)
  if kind=='低头偷乐':sneak.update(D=70)
  if kind=='先抑后扬':sneak.update(D=68,G=119,S=119)
  if kind=='蓄力发作':sneak.update(D=72)
  go(sneak,520,140)
 go(t,rng.choice([430,520,600,690]),rng.choice([430,550,680,760]))
 peak=len(seq)-1
 if kind in ['笑出三拍','点头应和','双眉一跳','摇头拒绝','侧目偷笑','耳朵先动']:
  recoil=t.copy()
  if kind=='笑出三拍':
   recoil.update(M=max(40,t['M']-35),D=t['D']-5,F=t['F']-12,W=t['W']-10)
   go(recoil,510,0);go(t,480,160)
   recoil.update(M=max(40,t['M']-22),D=t['D']-4)
  if kind=='点头应和':recoil.update(D=t['D']+8 if t['D']<=75 else t['D']-9,M=max(40,t['M']-14))
  if kind=='双眉一跳':recoil.update(F=t['F']-28 if t['F']>=100 else t['F']+25,W=t['W']-28 if t['W']>=100 else t['W']+25)
  if kind=='摇头拒绝':recoil.update(P=90-sign*6,D=t['D']+2)
  if kind=='侧目偷笑':recoil.update(P=t['P']-sign*9,M=max(40,t['M']-22),D=t['D']-5)
  if kind=='耳朵先动':recoil.update(E=108 if t['E']<90 else 79,X=53 if t['X']>70 else 79)
  go(recoil,490,40);go(t,490,240)
 if p['M']>40:
  q=between(p,HOME,.52)
  q['M']=40
  if q['A']>=90:q['A']=89
  if q['U']<=120:q['U']=121
  go(q,760,70)
 elif kind in ['慢慢泄气','摇头拒绝','屏息定格']:
  q=between(p,HOME,.44);q['D']=69
  go(q,820,145)
 go(HOME,820,230)
 seq[-1]['targets']={}
 scene={'frames':seq}
 try:compile_scene(scene);compile_scene(scene,75)
 except ValueError:
  return anim(t,'抬头亮相',seed+1)
 return seq,peak
def sample(seq,peak):
 timeline=[(35,HOME,0)]
 p=HOME.copy();elapsed=0
 for i,step in enumerate(seq):
  q={**p,**step['targets']} if step['targets'] else HOME.copy()
  count=max(3,round(step['ms']/95))
  start=elapsed
  for j in range(1,count+1):
   u=j/count;v=u*u*(3-2*u)
   v=.28*u+.72*v
   hold=step['hold'] if j==count else 0
   elapsed+=step['ms']/count+hold
   timeline.append((round((step['ms']/count+hold)/10),{k:p[k]+(q[k]-p[k])*v for k in p},(elapsed-hold)/1000))
  if i==peak:key=len(timeline)-1
  p=q
 return timeline,key
def job(entry,arms=False):
 seq=entry['frames']
 frames,key=sample(seq,entry['peak'])
 dest=entry['id']+('-arm' if arms else '')
 lines=[f"gif/{dest} 320 {entry['theme']} {int(arms)} {len(frames)} {key}"]
 for n,(delay,q,tm) in enumerate(frames):
  motion=[0]*8
  if arms:
   motion=gesture(entry,n/(len(frames)-1))
  lines.append(str(delay)+' '+' '.join(f'{x:.4f}' for x in vector(q)+motion))
 return '\n'.join(lines)+'\n'
def entry(i,title,group,t,kind,theme,seed):
 t=cap(t);check(t);check_smile(t)
 seq,k=anim(t,kind,seed)
 duration=sum(s['ms']+s['hold'] for s in seq)
 assert len(seq)<=16 and duration<=12000
 return dict(id=i,title=title,group=group,pose=t,kind=kind,peak=k,frames=seq,theme=theme,duration=duration)
if __name__=='__main__':
 a=entry('try','邪魅','坏笑',pose(68,50,129,96,71,160,72,81,51,76,96),'挑眉回眸',0,5)
 Path('test.job').write_text(job(a))
 print(a)

def gesture(item,u):
 g=item['arm']
 # Shoulder lift, outward swing, elbow abduction, elbow flexion; visual rig only.
 def ease(a,b,t):
  v=clamp((t-a)/(b-a),0,1)
  return v*v*(3-2*v)
 q=ease(.05,.48,u)*(1-ease(.68,.97,u))
 wave=math.sin((u-.26)*math.pi*7.5)*ease(.24,.4,u)*(1-ease(.7,.8,u))
 joint={
 '挥手招呼':[.18,1.50,1.12+.40*wave,.32],
 '双手欢呼':[.18,1.95,.32+.23*wave,.17],
 '叉腰不服':[.18,1.10,-2.21,.42],
 '摊手反问':[.19,.99,.92,.65],
 '请看这边':[.26,1.55,.25,.22],
 '举手抢答':[.17,1.91,1.00,.28],
 '委屈摊手':[.29,.55,1.30,.84],
 '摆手婉拒':[.51,.96,1.63+.45*wave,.36],
 '抬手致意':[.49,.82,1.72,.38],
 '轻轻鼓掌':[.97,.08,-1.33+.19*wave,.46],
 }[g]
 l=joint;r=joint
 if g in ['挥手招呼','请看这边','举手抢答','摆手婉拒','抬手致意']:
  if item['pose']['P']<90:l=[.03,.08,0,.17]
  else:r=[.03,.08,0,.17]
 return [q*f for f in l+r]
