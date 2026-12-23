"""在 Mac 上生成分句配音。时间均相对第一拍，单位为秒。"""
import json
import subprocess as sp
import math
import tempfile
from pathlib import Path
from array import array
import wave
import sys

ROOT=Path(__file__).resolve().parent
RATE=24000
SCORE={
 'wave':[(.18,.94,1.13,'看好喽！'),(1.95,.50,1.16,'一！'),(3.94,.52,1.22,'二！'),(5.05,1.45,1.13,'再来一次！')],
 'queen':[(1.30,.75,1.04,'皇上！'),(2.37,.62,1.02,'臣妾'),(3.01,1.37,1.1,'做不到啊！')],
 'cannon':[(1.32,.95,.84,'二营长！'),(2.78,1.69,.89,'我的意大利炮呢？'),(4.64,1.03,.82,'给我拉来！')],
 'throne':[(1.17,1.02,.83,'他们烂了！'),(2.48,.68,.85,'朕的心'),(3.20,1.04,.9,'要碎了！')],
 'tao':[(1.32,1.12,.91,'争是不争，'),(2.82,1.16,.87,'不争是争。')],
 'court':[(1.53,1.12,.87,'都是忠臣，'),(3.03,1.18,.84,'没有奸臣。')],
 'ripple':[(1.04,.85,1.14,'从这边，'),(2.49,1.25,1.17,'滑到那边！')],
 'brow':[(.42,.56,1.1,'嗯？')],
 'curious':[(1.41,.39,1.17,'咦？'),(1.97,1.18,1.11,'你叫我吗？')],
 'hello':[(1.02,.38,1.15,'嗨！'),(1.51,1.05,1.11,'见到你啦！')],
 'left':[(1.36,1.31,1.1,'这边有声音。')],
 'right':[(1.36,1.31,1.1,'那边有声音。')],
 'yes':[(.89,.39,1.14,'嗯！'),(1.79,.71,1.11,'好呀！')],
 'no':[(1.06,1.49,1.16,'我才不要呢！')],
 'giggle':[(1.62,.54,1.18,'嘿嘿！'),(2.48,.64,1.23,'哈哈！')],
 'sleepy':[(2.01,.77,.97,'啊，'),(2.92,1.36,1.03,'再睡五分钟。')],
 'surprise':[(1.60,.53,1.23,'哇！'),(2.28,.98,1.15,'给我的？')]
}
def pcm(path,filters):
    return sp.check_output(['ffmpeg','-nostdin','-loglevel','error','-i',str(path),'-af',filters,'-ar',str(RATE),'-f','s16le','-ac','1','-'])
def make(scene,path):
    key=scene['id']
    buf=array('h',[0])*int(RATE*sum(f['ms']+f['hold'] for f in scene['frames'])/1000)
    for start,seconds,pitch,words in SCORE[key]:
        sp.run(['say','-v','Tingting','-r','184','-o',str(path),words],check=True)
        trim='aresample=24000,highpass=f=95,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.04,areverse'
        rate=len(pcm(path,trim))/(2*RATE*seconds*pitch)
        assert rate>.12,words
        tempo=','.join('atempo=%.6f'%(rate**(1/4)) for _ in range(4))
        track=array('h',pcm(path,trim+f',asetrate={int(RATE*pitch)},aresample=24000,{tempo},loudnorm=I=-19:TP=-3:LRA=8,aresample=24000,apad,atrim=duration={seconds},afade=t=out:st={seconds-.035}:d=0.035'))
        off=int(start*RATE)
        assert off+len(track)<=len(buf)
        buf[off:off+len(track)]=track
    if key in ('wave','ripple'):
        for start,lo,hi in ([(.82,350,810),(2.61,760,310),(4.53,390,970),(6.83,840,325)] if key=='wave' else [(.53,350,580),(1.93,540,810),(3.94,740,1040)]):
            for j in range(int(.32*RATE)):
                t=j/RATE
                i=round(start*RATE)+j
                buf[i]+=int(2700*math.sin(2*math.pi*(lo*t+(hi-lo)*t*t/.64))*math.sin(math.pi*t/.32)**2)
    with wave.open(str(ROOT/'tracks'/(key+'.wav')),'w') as f:
        f.setparams((1,2,RATE,0,'NONE','NONE'))
        f.writeframes(buf.tobytes())
    print(key,len(buf)/RATE,flush=True)

if __name__=='__main__':
    (ROOT/'tracks').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        for s in json.loads((ROOT/'scenes.json').read_text()):
            if len(sys.argv)==1 or s['id'] in sys.argv:
                make(s,Path(d)/'voice.aiff')
