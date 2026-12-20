"""Keep one calibrated, cancellable serial session for a five-cue play."""
from pathlib import Path
import json,time,threading,subprocess,sys,select,queue
from contextlib import nullcontext
from bear import HOME,compile_scene
from native import NativeDriver,automatic_writers
from q1_audio import Output,with_sound

MA=['ma_in','ma_cheer','ma_tom','ma_call','ma_end']
KX=['kx_first','kx_ask','kx_mercy','kx_stop','kx_hunt','kx_right','kx_why','kx_hero']
CUES=MA+KX

class Arms:
    def __init__(self,steps):
        self.child=subprocess.Popen([sys.executable,'-Bu',str(Path(__file__).with_name('upper.py')),'steps' if steps else 'pipe'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
        self.ready=False
        self.end=threading.Event()
        self.lock=threading.Lock()
        self.link=threading.Thread(target=self.heartbeat,daemon=True)
        self.link.start()
    def send(self,line):
        with self.lock:
            if self.child.poll() is not None:raise RuntimeError('上肢控制已退出')
            self.child.stdin.write(line+b'\n')
    def heartbeat(self):
        while not self.end.wait(.42):
            if not self.ready:continue
            try:self.send(b'ping')
            except (OSError,RuntimeError):return
    def wait(self,cancel):
        limit=time.monotonic()+38
        while not cancel.is_set() and time.monotonic()<limit:
            if select.select([self.child.stdout],[],[],.15)[0]:
                line=self.child.stdout.readline()
                if not line:break
                if line.strip()==b'READY':
                    self.ready=True
                    return
        raise RuntimeError('上肢模式未就绪，请检查站姿，或取消上肢选项')
    def settle(self,driver):
        limit=time.monotonic()+12
        ping=time.monotonic()+.6
        while time.monotonic()<limit:
            driver.active()
            if select.select([self.child.stdout],[],[],.08)[0]:
                line=self.child.stdout.readline()
                if not line:break
                if line.strip()==b'SETTLED':return
            if time.monotonic()>ping:
                driver.call('ping');ping=time.monotonic()+.7
        raise RuntimeError('步态未确认，请检查站姿')
    def close(self):
        self.end.set()
        self.link.join(.6)
        self.child.stdin.close()
        if not self.ready and self.child.poll() is None:self.child.terminate()
        try:code=self.child.wait(6)
        except subprocess.TimeoutExpired:
            self.child.terminate()
            code=self.child.wait(6)
        self.child.stdout.close()
        if code:raise RuntimeError('请检查上肢模式和实际站姿')

class Cast:
    def __init__(self,stage,scenes,token,sid,arms,steps=False):
        self.stage=stage
        self.scenes=scenes
        self.token=token
        self.cues=MA if sid in MA else KX
        self.turn=self.cues.index(sid)
        self.with_arms=arms
        self.steps=steps
        self.driver=NativeDriver()
        self.commands=queue.Queue(1)
        self.waiting=False
        self.listen_until=0
        self.accepted=False
        self.armed=None
    def trigger(self,sid,strength,sound,token):
        st=self.stage
        if not self.waiting or token!=self.token or self.cues[self.turn]!=sid or not self.accepted or self.driver.cancel.is_set():
            raise ValueError('请先接上当前台词')
        compile_scene(self.scenes[sid],strength)
        if type(sound)!=bool:raise ValueError('声音选项无效')
        self.waiting=self.accepted=False
        run=st.status['run']+1
        st.status.update(busy=True,id=sid,strength=strength,run=run,step=-1,voice='静音',success=False,
            mouthMoves=0,mouth=None,outputDetected=False,message='接戏中')
        self.commands.put_nowait((sid,strength,sound))
        return run
    def act(self,sid,strength,sound):
        st=self.stage
        scene=self.scenes[sid]
        d=self.driver
        audio=self.audio.get(sid) if sound else None
        def progress(idx,receipt):
            with st.lock:
                if idx==0:
                    st.started=time.monotonic()
                    if self.armed:
                        self.armed.send(json.dumps([sid,st.started,strength/100]).encode())
                st.beat=time.monotonic()
                st.status.update(step=idx,message=scene['name']+' · 第 %s 拍'%(idx+1))
            if self.armed and self.armed.child.poll() is not None:raise RuntimeError('上肢动作已中断')
        def mouth(a):
            with st.lock:st.status.update(mouth=a,mouthMoves=st.status['mouthMoves']+1,outputDetected=audio.heard)
        def sound_on(_):
            with st.lock:st.status.update(voice='Q1 人声',sentAt=time.time())
        if audio:
            with_sound(d,scene,strength,progress,sound_on,audio,mouth,prepared=True)
        else:
            _,plan=compile_scene(scene,strength)
            for i,(t,ms,hold) in enumerate(plan):
                progress(i,d.move(t,ms)[1] if t else '')
                d.wait(ms+hold)
            if self.steps and sid in ('ma_in','ma_cheer'):
                with st.lock:st.status.update(message='舞台小步 · 等待站稳')
                self.armed.settle(d)
        with st.lock:
            st.started=None
            st.status.update(step=-1,success=True,outputDetected=bool(audio and audio.heard),message='轮到你了')
    def run(self):
        st=self.stage
        d=self.driver
        ok=False
        msg='已退出接戏'
        try:
            with automatic_writers():
                try:
                    if self.with_arms:
                        self.armed=Arms(self.steps)
                        self.armed.wait(d.cancel)
                    d.connect()
                    d.move(dict(HOME),1800)
                    self.audio={k:Output(self.scenes[k]) for k in self.cues if self.scenes[k].get('original')}
                    for a in self.audio.values():a.preload()
                    d.wait(1900)
                    st.started=None
                    while self.turn<len(self.cues):
                        d.active()
                        with st.lock:
                            self.listen_until=time.monotonic()+27
                            self.waiting=True
                            st.status.update(busy=False,message='已候场')
                        ping=time.monotonic()+1
                        while True:
                            d.active()
                            try:cmd=self.commands.get(timeout=.08);break
                            except queue.Empty:pass
                            if time.monotonic()>self.listen_until:raise InterruptedError()
                            if time.monotonic()>ping:
                                d.call('ping');ping=time.monotonic()+1
                            if self.armed and self.armed.child.poll() is not None:raise RuntimeError('上肢控制已退出')
                        self.act(*cmd)
                        self.turn+=1
                    ok=True
                    msg='谢幕 · 已回位'
                finally:
                    try:
                        if d.epoch:d.stop()
                    finally:
                        if self.armed:
                            a,self.armed=self.armed,None
                            a.close()
        except InterruptedError:pass
        except Exception as exc:
            msg='接戏中止 · '+str(exc);ok=False
        finally:
            try:
                d.close()
                if self.armed:self.armed.close()
            except Exception as exc:ok=False;msg=str(exc)
            with st.lock:
                if d.epoch:
                    st.uncertain=True
                    st.status.update(ready=False)
                    ok=False;msg='停止未确认，请检查设备和电源'
                st.driver=st.cast=st.started=None
                st.status.update(busy=False,message=msg,success=ok,step=-1)
