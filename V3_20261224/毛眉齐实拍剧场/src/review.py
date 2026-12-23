from pathlib import Path
import subprocess as sp
import sys,json
keys=sys.argv[1:]
for k in keys:
 t=json.load(open('../takes/'+k+'.json'))
 print(k,t['title'],t.get('actor',''),end='  ')
files=[str(Path('../still')/(k+'.jpg')) for k in keys]
cmd=['ffmpeg','-y','-v','error']
for f in files:cmd+=['-i',f]
chain=';'.join(f'[{i}:v]scale=166:-2[x{i}]' for i in range(len(keys)))+';'+''.join(f'[x{i}]' for i in range(len(keys)))+'xstack=inputs='+str(len(keys))+':layout='+'|'.join(f'{166*(i%5)}_{166*(i//5)}' for i in range(len(keys)))
sp.run(cmd+['-filter_complex',chain,'-frames:v','1','-q:v','2','review.jpg'],check=True)
