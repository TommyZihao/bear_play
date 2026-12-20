"""Local Mandarin ASR. Only the cue for the current turn can trigger a reply."""
import base64
from functools import lru_cache
import json
import re
import threading
from pathlib import Path
from array import array

ROOT=Path(__file__).resolve().parent
MODEL=ROOT/'sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2025-09-09'
FAST_MODEL=ROOT/'sherpa-onnx-paraformer-zh-small-2024-03-09'
PHRASES={
    'kx_first':('这话不对','王爷说的不对','这话错了','王公不对'),
    'kx_ask':('还不住口','你懂什么','还不闭嘴','还不出口','小小年纪'),
    'kx_mercy':('慈悲心','慈悲心怀','没有慈悲','不慈悲','射杀了那么多野兽'),
    'kx_stop':('混账话','混帐话','混账画','谁教你','谁叫你','给我住口'),
    'kx_hunt':('儿臣告退','儿臣遵旨','我告退','遵旨了'),
    'kx_right':('不计其数','一百三十五只老虎','还有野猪','记不清了'),
    'kx_why':('谋生之道','谋生的道理','以狩猎为生','狩猎为生','上天教给我们'),
    'kx_hero':('第一巴图鲁','第一巴特鲁','第一巴图路','第一把陀螺','大清第一','大清的第一','巴图鲁','巴特鲁','巴图鲁啊'),
    'ma_in': ('马国成','金陵副将','传马国成','传金陵副将','马国成上堂回话','隆科多','上堂回话','顺天府尹'),
    'ma_cheer': ('别丢份','别丢脸','别丢人','可别丢份','咱别丢份','不能丢份','别掉份','刀枪里滚出来','国成小多子','小多子'),
    'ma_tom': ('精神点','精神一点','精神点儿','打起精神','对精神'),
    'ma_call': ('好样的','好好样的','看他怎么办','看他怎么说','看他咋办','怎么办'),
    'ma_end': ('好好','叫好','好啊好','好哇好','好好好')
}

def normalized(text):
    text=re.sub(r'[^一-鿿]','',text)
    for word,sub in [('精灵','金陵'),('金玲','金陵'),('马过程','马国成'),
                     ('吗过程','马国成'),('吗国成','马国成'),('上膛','上堂'),
                     ('丢分','丢份'),('份儿','份'),('分儿','份'),('船金陵','传金陵'),
                     ('船马国成','传马国成'),('附将','副将'),('还钱','环钱')]:
        text=text.replace(word,sub)
    return text.rstrip('啊呀呢吧嘛啦哎哦')

def syllables(text):
    try:
        from pypinyin import lazy_pinyin
    except ImportError:
        return tuple(text)
    return tuple(re.sub(r'(en|in)g$',r'\1',p.replace('zh','z').replace('sh','s').replace('ch','c'))
                 for p in lazy_pinyin(text))

@lru_cache(maxsize=32)
def cue_targets(key,cue):
    return tuple(syllables(normalized(p)) for p in (cue,*PHRASES[key]))

def matches(scene,text):
    key=scene['id']
    if key not in PHRASES:return False
    clean=normalized(text)
    if key=='kx_hunt' and clean in ('嗻','喳','是','遵旨','告退','是的','这','着','遮'):return True
    if key=='ma_end':
        return clean=='好' or bool(re.fullmatch(r'(?:好[啊哇呀哦 ]*){2,8}',clean))
    if key=='ma_tom' and clean in ('精神','打起精神'):return True
    if not 3<=len(clean)<=60:return False
    phones=syllables(clean)
    for target in cue_targets(key,scene['cue']):
        n=len(target)
        # Exact or homophone phrase inside a longer utterance.
        if any(phones[i:i+n]==target for i in range(len(phones)-n+1)):
            return True
        # Local edit distance: allow dropped/extra syllables, but require
        # a recognizable ending for lines sharing common openings.
        if n<4:continue
        if key not in ('ma_in','ma_cheer') and phones[-1] != target[-1]:continue
        row=[0]*(len(phones)+1)
        for i,a in enumerate(target,1):
            nxt=[i]
            for j,b in enumerate(phones,1):
                nxt.append(min(nxt[-1]+1,row[j]+1,row[j-1]+(a!=b)))
            row=nxt
        if (min(row) if key in ('ma_in','ma_cheer') else row[-1])<=n//4:return True
    return False

class Listener:
    def __init__(self):
        self.fast=None
        self.ready=False
        self.engine=''
        self.lock=threading.Lock()
    def load(self):
        def init():
            try:
                import sherpa_onnx, numpy
                if not (MODEL/'model.int8.onnx').is_file() or not (MODEL/'tokens.txt').is_file():
                    raise FileNotFoundError('缺少本地模型')
                self.model=sherpa_onnx.OfflineRecognizer.from_sense_voice(
                    model=str(MODEL/'model.int8.onnx'),tokens=str(MODEL/'tokens.txt'),
                    num_threads=3,language='zh',use_itn=False)
                self.engine='SenseVoice'
            except Exception as err:
                print('SenseVoice 未就绪，尝试备用识别',str(err)[:150],flush=True)
                try:
                    import vosk
                    vosk.SetLogLevel(-1)
                    self.model=vosk.Model(str(ROOT/'vosk-model-small-cn-0.22'))
                    self.rec=vosk.KaldiRecognizer
                    self.engine='Vosk'
                except Exception as err:
                    print('本地识别未就绪',type(err).__name__,flush=True)
                    return
            if (self.engine=='SenseVoice' and (FAST_MODEL/'model.int8.onnx').is_file()
                    and (FAST_MODEL/'tokens.txt').is_file()):
                try:
                    self.fast=sherpa_onnx.OfflineRecognizer.from_paraformer(
                        paraformer=str(FAST_MODEL/'model.int8.onnx'),tokens=str(FAST_MODEL/'tokens.txt'),
                        num_threads=3)
                    self.transcribe(bytes(9600),self.fast)
                    self.engine='Paraformer Small + SenseVoice'
                except Exception:
                    self.fast=None
            syllables('马国成')
            self.ready=True
        threading.Thread(target=init,daemon=True).start()
    def transcribe(self,raw,model=None):
        if self.engine!='Vosk':
            model=self.model if model is None else model
            import numpy as np
            x=np.frombuffer(raw,dtype='<i2').astype('float32')/32768
            x-=x.mean()
            x*=min(8.,.8/max(.001,float(abs(x).max())))
            s=model.create_stream()
            s.accept_waveform(16000,np.pad(x,(1600,3200)))
            model.decode_stream(s)
            return re.sub(r'<\|.*?\|>','',s.result.text).strip()
        rec=self.rec(self.model,16000)
        rec.AcceptWaveform(raw)
        return json.loads(rec.FinalResult()).get('text','').replace(' ','')
    def judge(self,scene,pcm):
        if not self.ready: raise ValueError('请先等待 RK 中文识别就绪')
        if not isinstance(pcm,str):raise ValueError('缺少语音')
        raw=base64.b64decode(pcm,validate=True)
        if len(raw)%2 or not 6400<=len(raw)<=404000:raise ValueError('请在十二秒内说完')
        if not self.lock.acquire(False):raise ValueError('正在识别上一句')
        try:
            # The tail contains the cue. Bound inference time on long stage lines.
            if len(raw)>115200:raw=raw[-115200:]
            if self.engine=='Vosk':
                quiet=max(map(abs,array('h',raw)))<=150
            else:
                import numpy as np
                data=np.frombuffer(raw,dtype='<i2')
                quiet=data.min()>=-150 and data.max()<=150
            if quiet:return dict(text='',matched=False,engine='silence')
            if self.fast is not None:
                text=self.transcribe(raw,self.fast)
                if matches(scene,text):
                    return dict(text=text,matched=True,engine='Paraformer Small')
                # Don't spend a second decode on obvious hesitation or breathing.
                if re.fullmatch('[嗯呃额唔啊哦哎呀]+',normalized(text) or ' '):
                    return dict(text='',matched=False,engine='Paraformer Small')
            text=self.transcribe(raw)
            return dict(text=text,matched=matches(scene,text),
                        engine='SenseVoice' if self.fast is not None else self.engine)
        finally:self.lock.release()
