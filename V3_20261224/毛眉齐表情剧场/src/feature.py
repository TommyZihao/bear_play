from mkjob import *
import subprocess as sp
c=json.load(open(out/'src/catalog.json'))
scores=['B101','B007','B045','B051']
args=['ffmpeg','-nostdin','-loglevel','error','-y','-loop','1','-framerate','9','-t','8','-i','title.png']
fx=[]
for i,key in enumerate(scores,1):
 en=next(t for t in c if t['id']==key)
 seq,p=sample(en['frames'],en['peak'])
 time=sum(t[0] for t in seq[:p])*.01
 length=en['playMs']*.001;print(key,time,length)
 args+=['-ignore_loop','0','-t',str(length*2.25),'-i',str(out/'gif'/(key+'.gif'))]
 fx.append(f'[{i}:v]trim=start={time}:end={time+length},setpts=(PTS-STARTPTS)*{8/length:.6f},fps=9,scale=240:240:flags=area[v{i}]')
for i,(x,y) in enumerate([(12,10),(262,10),(12,306),(262,306)],1):
 fx.append(f'[{("0:v" if i==1 else "b"+str(i-1))}][v{i}]overlay=x={x}:y={y}:format=rgb[b{i}]')
fx.append('[b4]split=2[x][y];[x]palettegen=max_colors=256[m];[y][m]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle')
args+=['-filter_complex',';'.join(fx),'-loop','0','-t','8',str(out/'导演精选-四连演.gif')]
sp.run(args,check=True)
