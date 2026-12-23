"""Q1 output only. Observe the speaker's digital monitor, never the microphone."""
import os, time, subprocess, wave
from pathlib import Path
from functools import lru_cache
import hashlib
from array import array

SERVER='--server=tcp:10.1.1.100:4713'
ROOT=Path(__file__).resolve().parent

def level(b):
    x=array('h',b[:len(b)//2*2])
    return (sum(v*v for v in x)/len(x))**.5

def stop_child(p):
    if p and p.poll() is None:
        p.terminate()
        try:p.wait(.4)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(1)

def expo_file(text):
    # Exact line including punctuation, independent of the expression selected.
    return ROOT/'expo_voice'/(hashlib.sha256(text.strip().encode()).hexdigest()+'.wav')

@lru_cache(maxsize=32)
def envelope_for(path,mtime_ns):
    with wave.open(str(path),'rb') as wav:
        if (wav.getnchannels(),wav.getframerate(),wav.getsampwidth())!=(1,24000,2):
            raise ValueError('声音格式不符')
        blocks=tuple(level(b) for b in iter(lambda:wav.readframes(480),b''))
        if not blocks or wav.tell()!=wav.getnframes():
            raise ValueError('声音文件不完整')
    active=sorted(x for x in blocks if x>320)
    return blocks,active[int(.78*len(active))] if active else 1

def warm_expo(scenes):
    count=0
    for s in scenes:
        if s.get('role') or s.get('silent') or s.get('original'):continue
        out=Output(dict(s,expo=True))
        if out.preset:count+=1
    return count

class Output:
    def __init__(self,scene,tts_ready=True):
        self.film='original' in scene
        self.preset=False
        self.envelope=[]
        self.reference=1
        self.footsteps=bool(scene.get('silent'))
        self.file=ROOT/('original' if self.film else 'tracks')/(scene['id']+'.wav')
        if scene.get('expo') and not (self.film or self.footsteps or scene.get('role')):
            path=expo_file(scene['line'])
            try:
                blocks,ref=envelope_for(path,path.stat().st_mtime_ns)
                if ref>320:
                    self.file,self.envelope,self.reference=path,blocks,ref
                    self.preset=True
            except (OSError,EOFError,wave.Error,ValueError):
                pass  # Fall back before issuing any playback request.
        self.recorded=self.film or self.preset or not tts_ready
        if scene.get('customSpeech') and self.recorded and not self.preset:
            raise RuntimeError('Q1 播报服务不可用')
        self.label=('Q1 展会预录' if self.preset else 'Q1 原声' if self.film else
                    'Q1 备用配音' if self.recorded else 'Q1 SDK 语音')
        self.monitor=self.player=None
        self.peak=0
        self.heard=False
        self.last_sound=None
        self.started=None

    def preload(self):
        if self.recorded and not self.envelope:
            self.envelope,self.reference=envelope_for(self.file,self.file.stat().st_mtime_ns)

    def open(self):
        self.preload()
        self.monitor=subprocess.Popen(['parec',SERVER,'--device=@DEFAULT_MONITOR@','--raw',
            '--rate=16000','--channels=1','--format=s16le','--latency-msec=40',
            '--process-time-msec=20','-n','MMQ-output-meter'],stdout=subprocess.PIPE)
        os.set_blocking(self.monitor.stdout.fileno(),False)

    def start(self):
        self.sample()
        self.peak=0
        if self.recorded:
            self.player=subprocess.Popen(['paplay',SERVER,'--latency-msec=75',
                '--volume=56000','-n','MMQ-stage',str(self.file)])
        self.started=time.monotonic()

    def sample(self):
        if self.monitor.poll() is not None:
            raise RuntimeError('无法连接 Q1 扬声器监听端')
        if self.player and self.player.poll() not in (None,0):
            raise RuntimeError('Q1 音频播放失败')
        while True:
            try:b=os.read(self.monitor.stdout.fileno(),640)
            except BlockingIOError:break
            if not b:break
            if self.started is None or len(b)<2:continue
            rms=level(b)
            self.peak=max(self.peak,rms)
            if rms> (320 if self.film else 95):
                self.heard=True
                self.last_sound=time.monotonic()

    def energy(self,now):
        if not self.recorded:
            return self.peak
        # Look ahead one jaw stroke to offset the physical travel time.
        k=int((now-self.started+.10)*50)
        # Scale to the voice in this take. Do not amplify the noise floor.
        peak=max(self.envelope[k:k+7],default=0)
        if peak<320:return 0
        return 320+1800*peak/self.reference

    def close(self):
        stop_child(self.player)
        stop_child(self.monitor)
        if self.monitor:self.monitor.stdout.close()

class Jaw:
    """Use the full calibrated stroke for accents, relaxing between vowels."""
    def __init__(self,strength):
        self.strength=strength
        self.beat=0

    def target(self,peak,recorded):
        threshold=320 if recorded else 95
        if peak<threshold:
            self.beat=0
            return 40
        self.beat+=1
        loudness=min(1,(peak-threshold)/(1800 if recorded else 1400))
        depth=70+50*loudness
        # Break sustained loud passages into articulations.
        if self.beat%9 in (7,8):depth=min(depth,48)
        return 40+round(depth*self.strength/100)

def with_sound(driver,scene,strength,report,speak,output,on_mouth,prepared=False):
    from bear import compile_scene
    ready,plan=compile_scene(scene,strength)
    smile_a=90-round(42*strength/100)
    smile_u=120+round(39*strength/100)
    ready.update(M=40 if output.footsteps else 40+round(44*strength/100),A=smile_a,U=smile_u)
    try:
        output.open()
        if not prepared:
            driver.connect()
            duration,receipt=driver.move(ready,1800)
            report(-1,receipt)
            driver.wait(duration+110)
        driver.active()
        output.sample()
        jaw=Jaw(strength)
        start=time.monotonic()
        custom=scene.get('customSpeech',False)
        last_command=start
        at=start
        due=start+.12
        say_at=start+(0 if output.recorded else scene['sayMs']/1000)
        # One serial writer for face and mouth. Reserve 100 ms on both sides
        # of a face command for the 9600 baud controller.
        def tick(until,after_face):
            nonlocal due,last_command
            while True:
                driver.active()
                now=time.monotonic()
                if now>=until:return
                if output.started is None and now>=say_at:
                    output.start()
                    speak(scene['line'])
                output.sample()
                # Short polling waits never reach Driver.wait's 1 s heartbeat.
                if custom and now-last_command>=1:
                    with driver.lock:
                        driver.active()
                        driver.call('ping')
                    last_command=time.monotonic()
                if not output.footsteps and now>=max(due,after_face+.105) and until-now>.108:
                    target=jaw.target(output.energy(now),output.recorded) if output.started else 40
                    output.peak=0
                    prev=driver.last['M']
                    if output.recorded and output.envelope and output.started is not None:
                        k=int((now-output.started)*50)
                        # Mid-word gaps need a partial close, not a full reset.
                        if target==40 and max(output.envelope[k+12:k+34],default=0)>=320:
                            target=40+round(48*strength/100)
                        # Start easing back before the last vowel ends.
                        remaining=(len(output.envelope)-k)/50
                        target=min(target,40+max(0,round((remaining+.32)*54)))
                    new=max(prev-10,min(prev+10,target))
                    if new!=prev:
                        driver.move({'M':new},150,lip=True)
                        last_command=time.monotonic()
                        on_mouth(new)
                    due=time.monotonic()+(.151 if new!=prev else .075)
                driver.wait(max(1,min(12,int((until-time.monotonic())*1000))))
        for i,(targets,ms,hold) in enumerate(plan):
            targets={k:v for k,v in targets.items() if k not in 'MAU'}
            # Begin the smile on the first beat. Hold until S13 has closed.
            if i==0 or 'A' in plan[i][0] or 'U' in plan[i][0]:
                left=plan[i][0].get('A',72)
                right=plan[i][0].get('U',138)
                step=ms*55//1000
                for k,v in [('A',min(smile_a,left)),('U',max(smile_u,right))]:
                    prev=driver.last[k]
                    if prev!=v:targets[k]=min(prev+step,max(prev-step,v))
            _,receipt=driver.move(targets,ms) if targets else (ms,'保持')
            if targets:last_command=time.monotonic()
            report(i,receipt)
            at+= (ms+hold)/1000
            tick(at,time.monotonic())
        # Allow for device latency and a delayed TTS start, bounded even when
        # the SDK returns no status. Keep reading the speaker until it quiets.
        deadline=start+60 if custom else at+(1.4 if output.recorded else 3.0)
        quiet=1.4 if custom else .35
        while time.monotonic()<deadline:
            if output.recorded:
                if output.player.poll() is not None:break
            elif output.heard and time.monotonic()-output.last_sound>quiet:break
            elif custom and not output.heard and time.monotonic()-start>=10:break
            tick(min(deadline,time.monotonic()+.24),0)
        output.sample()
        timed_out=custom and not output.recorded and output.heard and time.monotonic()-output.last_sound<=quiet
        if driver.last['M']!=40:
            driver.wait(max(0,int(1000*(due-time.monotonic()))+8))
            ms=max(150,(driver.last['M']-40)*15)
            driver.move({'M':40},ms,lip=True)
            on_mouth(40)
            driver.wait(ms+40)
        ms=max(350,19*max(90-driver.last['A'],driver.last['U']-120))
        driver.move({'A':90,'U':120},ms)
        driver.wait(ms+30)
        if not output.heard:raise RuntimeError('Q1 扬声器未检测到声音，请检查音频服务')
        if timed_out:raise RuntimeError('Q1 播报超时，请确认扬声器已安静后再继续')
        if output.recorded and (not output.player or output.player.poll()!=0):raise RuntimeError('Q1 音频播放未完成')
    finally:
        try:
            if not prepared and driver.epoch:report(len(plan),driver.stop())
        finally:
            output.close()
