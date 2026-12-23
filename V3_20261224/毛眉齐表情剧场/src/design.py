from mkjob import *
from collections import Counter
r=random.Random(21436)
# Ten preferred acting positions for each family and their alternate directions
eyebrows={
 'N':(103,98,106,94),'W':(132,153,132,153),'R':(70,48,70,48),'U':(129,49,130,51),
 'B':(80,132,82,145),'M':(117,77,115,78),'D':(70,131,70,132),'T':(92,55,92,57),
 'J':(70,52,126,103),'L':(75,145,130,54),'F':(70,57,132,151),'H':(108,148,130,59),
 'S':(73,112,120,75),'P':(80,54,104,118),'G':(102,67,130,144),'I':(122,142,127,138),
 'Z':(122,109,122,110),'K':(117,58,79,50),'Y':(132,65,92,145),'A':(78,123,110,143)}
# brow, jaw, pitch, yaw, mouth character, movement
groups=[
('JFLSJPFHYJ','1526305240',(70,82),'evil','挑眉回眸 侧目偷笑 欲言又止 眉浪过桥'),
('LFHPSYJGFK','3451234054',(70,84),'evil','低头偷乐 侧目偷笑 挑眉回眸 耳朵先动'),
('ZMIGHNUIZM','1222301321',(74,84),'joy','点头应和 低头偷乐 耳朵先动'),
('WUZMGKWHMN','6665566665',(78,84),'joy','笑出三拍 低头偷乐 笑出三拍 双眉一跳'),
('KTPJYSLFNT','2210343502',(78,84),'smirk','挑眉回眸 抬头亮相 侧目偷笑 点头应和'),
('UUZYGHUWMH','6546363565',(75,84),'joy','先抑后扬 抬头亮相 双眉一跳 耳朵先动'),
('WFLWRJYUIG','1205230234',(70,82),'evil','眉浪过桥 双眉一跳 挑眉回眸'),
('JFYSLPHKAJ','0203010421',(68,83),'side','挑眉回眸 欲言又止 摇头拒绝 屏息定格'),
('UHJLWUMYNL','6505456560',(69,84),'shock','双眉一跳 屏息定格 先抑后扬'),
('RDPFAJKSRT','0400120031',(68,80),'sour','摇头拒绝 蓄力发作 侧目偷笑'),
('RRPTKFRDRP','6040655243',(67,81),'sour','蓄力发作 摇头拒绝 双眉一跳'),
('WIGWZAWHIG','0102305001',(67,76),'sour','慢慢泄气 欲言又止 耳朵先动'),
('WZIGHMUWIZ','4242541313',(72,84),'joy','点头应和 耳朵先动 先抑后扬'),
('NHFLYBPSAJ','1200340122',(67,81),'side','欲言又止 屏息定格 慢慢泄气 耳朵先动'),
('PAHSLKBGJN','0001021002',(68,81),'side','欲言又止 侧目偷笑 挑眉回眸'),
('BDBANWNABZ','1201062001',(67,78),'sour','慢慢泄气 屏息定格 双眉一跳'),
('MZUTJNWGMH','3132452013',(70,84),'joy','点头应和'),
('RLFKBPAJWY','0002010324',(70,82),'side','摇头拒绝'),
('WZUPBJKRPI','5150005453',(68,84),'side','挑眉回眸 蓄力发作 点头应和 耳朵先动'),
('RMWZJUZWPR','4514156260',(69,84),'evil','先抑后扬')]
kinds='抬头亮相 挑眉回眸 蓄力发作 双眉一跳 侧目偷笑 慢慢泄气 笑出三拍 摇头拒绝 蓄力发作 眉浪过桥'.split()
def original_set():
 base=original('basis.txt')
 for ix,(name,t) in enumerate(base):
  g='招牌 欢喜 好奇 得意 生气 委屈 惊慌 调皮 放空 入戏'.split()[ix//10]
  typ=kinds[ix%10]
  if ix//10==1:typ=['低头偷乐','侧目偷笑','抬头亮相','双眉一跳','笑出三拍'][ix%5]
  if g=='生气':typ=['蓄力发作','摇头拒绝','双眉一跳'][ix%3]
  if g=='委屈':typ=['慢慢泄气','欲言又止','耳朵先动'][ix%3]
  en=entry(f'B{ix+1:03}',name,g,t,typ,[0,1,3,0,2,5,3,1,4,0][ix//10],ix)
  en['photo']=f'photos/{ix+1:03}.jpg'
  yield en
def build_pose(j,k):
 br,m,dp,lip,motions=groups[j]
 i=k%10
 f,g,w,s=(v+r.randint(-9,9) for v in eyebrows[br[i]])
 opening=[40,59,78,98,117,136,153][int(m[i])]
 if opening>40:opening+=r.randint(-6,6)
 if k>=10 and 49<opening<150:opening+=r.choice([-13,12])
 d=r.randint(*dp);p=[91,103,76,94,86,107,81,99,74,88][i]+r.randint(-3,3)
 a,u=r.randint(46,61),r.randint(144,159)
 if lip in ('evil','smirk'):a,u=r.randint(71,86),r.randint(151,160)
 if lip=='sour' or lip=='shock':
  if opening==40:a,u=r.randint(107,119),r.randint(89,101)
  else:a,u=r.randint(69,84),r.randint(125,141)
 if lip=='side':
  if opening==40:a,u=r.randint(93,117),r.randint(127,158)
  else:a,u=r.randint(58,79),r.randint(133,154)
 e,x=[(108,51),(61,54),(75,95),(108,94),(99,71)][(k+3*j)%5]
 if j in (11,15):e,x=65,94
 if j==16 and k in (0,3,5,10,11,15,17,19):p=90;d=82
 if j==17:p=r.randint(97,102)
 if j==15 and k==5:d=84
 t=cap(pose(f,g,w,s,a,u,opening,e+r.randint(-5,5),x+r.randint(-5,5),d,p))
 if k>=10:t=flip(t)
 if j==0 and not k:t=pose(69,53,125,94,81,160,53,90,51,76,92)
 return t,motions.split()[k%len(motions.split())]
def double(en,lead):
 t=en['pose'];s1=cap(lead.copy());s1['M']=40
 if t['M']>40:s1.update(A=t['A'],U=t['U'])
 pre=between(HOME,s1,.5)
 seq=[];p=HOME
 for v,hold in [(pre,60),(s1,550),(between(s1,t,.48),80),(t,720)]:
  moves={k:a for k,a in v.items() if p[k]!=a}
  time=max([500]+[math.ceil(abs(p[k]-a)*1000/(11.7 if k in 'DP' else 54)) for k,a in moves.items()])
  seq.append(dict(ms=time,hold=hold,targets=moves));p=v
 if t['M']>40:
  q=between(t,HOME,.55);q['M']=40;q['A']=min(89,q['A']);q['U']=max(121,q['U'])
  seq.append(dict(ms=max(950,math.ceil((t['M']-40)*1000/54)),hold=60,targets=q));p=q
 time=max([860]+[math.ceil(abs(p[k]-a)*1000/(11.7 if k in 'DP' else 54)) for k,a in HOME.items()])
 seq.append(dict(ms=time,hold=240,targets={}))
 try: compile_scene({'frames':seq});compile_scene({'frames':seq},75)
 except ValueError:return
 en.update(frames=seq,peak=3,duration=sum(f['ms']+f['hold'] for f in seq),kind='反差两拍')
def design():
 entries=list(original_set())
 for j,row in enumerate(Path('cast.txt').read_text().splitlines()):
  tag,names=row.split('|')
  for k,title in enumerate(names.split()):
   t,m=build_pose(j,k)
   if j==0 and k==0:title='邪魅一笑'
   if j==19:
    ix=[40,17,54,16,36,18,6,14,7,15,53,60,49,3,51,65,34,50,19,5][k]
    ref=entries[ix];t=ref['pose'].copy()
    t['D']=clamp(t['D']+(3 if t['D']<79 else -3),67,84)
    t['P']=clamp(t['P']+(-5 if t['P']>90 else 5),73,107)
   en=entry(f'B{len(entries)+1:03}',title,tag,t,m,[0,1,4,0,2,1,3,5,3,4,2,5,1,4,3,5,1,2,0,4][j],j*20+k+271)
   if j==19:double(en,entries[[0,50,42,43,62,72,49,58,14,44,13,30,24,86,45,15,69,6,81,56][k]]['pose'])
   entries.append(en)
 assert len(entries)==500
 return entries
if __name__=='__main__':
 ls=design()
 print(len(ls),Counter(e['kind'] for e in ls), len(set(e['title'] for e in ls)),len(set(tuple(vector(e['pose'])) for e in ls)))
 print('time',sum(e['duration'] for e in ls)/1000)
 Path('bear.json').write_text(json.dumps(ls,ensure_ascii=False))
