"""RDK X5 表情剧场。原控制器继续负责标定、串口锁和失联保护。"""
import argparse
from contextlib import nullcontext
from native import NativeDriver, automatic_writers, available as board_ready
from dialogue import Listener
from cast import Cast,CUES
from edge import Edge
from q1_audio import Output, with_sound, warm_expo
import json
from pathlib import Path
import signal
import sys
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from bear import Driver, compile_scene, perform

UPPER_AVAILABLE = True
ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT/'scenes.json').read_text(encoding='utf8'))
SCENES = {s['id']: s for s in DATA}
NO_TEXT = object()
if len(SCENES)!=len(DATA):
    raise ValueError('动作编号重复')
for scene in DATA:
    if (not 1<=len(scene['line'])<=100 or type(scene['sayMs'])!=int or
            not 0<=scene['sayMs']<sum(f['ms']+f['hold'] for f in scene['frames'])):
        raise ValueError('台词或发声时间无效')
    for strength in [75,100]:
        compile_scene(scene,strength)


def speech_text(scene,text,sound,token):
    if scene.get('role') or token is not None:
        raise ValueError('自定义台词仅适用于独立表情')
    if sound is not True or scene.get('silent'):
        raise ValueError('请打开配音后再播报')
    if (not isinstance(text,str) or len(text)>100 or
            any(unicodedata.category(c) in ('Cc','Cs','Zl','Zp') for c in text) or
            not any(c.isprintable() and not c.isspace() for c in text)):
        raise ValueError('请输入 1 至 100 个字的单行台词')
    return text.strip()


class Stage:
    def __init__(self, key, factory=Driver, voice=None):
        self.expo_count=warm_expo(DATA) if key and factory is NativeDriver else 0
        self.cast=None
        self.listener=Edge() if key and factory is NativeDriver else Listener()
        self.voice=voice
        self.started=None
        self.beat=None
        self.key, self.factory = key, factory
        self.lock=threading.RLock()
        self.driver=None
        self.worker=None
        self.status=dict(ready=bool(key),busy=False,step=-1,run=0,id='',strength=100,
                         message='就绪',success=False,voice='静音',sentAt=None)
        self.uncertain=False
        self.pause_until=0

    def current(self):
        with self.lock:
            try:
                available=bool(self.voice and self.voice.ready())
            except Exception:
                available=False
            elapsed=round(1000*(time.monotonic()-self.started)) if self.started is not None and self.driver else None
            state=self.status.copy()
            if self.factory is NativeDriver:
                state['ready']=state['ready'] and board_ready()
            return dict(state,expoAudio=self.expo_count,voiceReady=available,customSpeech=True,asrReady=self.listener.ready,asrEngine=self.listener.engine,
                        castState=('waiting' if self.cast.waiting else 'working') if self.cast else 'off',
                        stepsAvailable=True,upperAvailable=UPPER_AVAILABLE, upper=bool(self.cast and self.cast.with_arms),elapsedMs=elapsed,
                        stepMs=round((time.monotonic()-self.beat)*1000) if elapsed is not None else None)

    def reserve(self,id,token,arms=False,steps=False):
        if type(steps)!=bool or steps and (not arms or id not in ('ma_in','ma_cheer')):raise ValueError("请先勾选上肢联动")
        if arms and not UPPER_AVAILABLE:raise ValueError("手臂尚未完成实机验证")
        if (type(arms)!=bool or id not in CUES or not isinstance(token,str) or len(token)!=32
                or self.factory is not NativeDriver or not self.key or not self.listener.ready):
            raise ValueError('RK 识别或实机尚未就绪')
        with self.lock:
            if self.uncertain or self.driver or time.monotonic()<self.pause_until:
                raise ValueError('请等待上次动作结束')
            self.cast=Cast(self,SCENES,token,id,arms,steps)
            self.driver=self.cast.driver
            self.started=None
            self.status.update(busy=False,step=-1,success=False,message='上场准备中')
            self.worker=threading.Thread(target=self.cast.run)
            self.worker.start()
            return dict(ok=True)

    def listening(self,id,token):
        # Renew only from the listening page. Ordinary status polling never
        # keeps the serial session or the optional upper-body mode alive.
        with self.lock:
            c=self.cast
            now=time.monotonic()
            if (not c or not c.waiting or c.token!=token or c.cues[c.turn]!=id
                    or now>c.listen_until or c.driver.cancel.is_set()):
                raise ValueError('候场已结束')
            c.listen_until=now+27
            return dict(ok=True)

    def release(self,token):
        with self.lock:
            if self.cast and self.cast.token==token:
                self.cast.driver.cancel.set()
        return dict(ok=True)

    def hear(self,scene,pcm,token):
        with self.lock:
            cast=self.cast
            if self.status['busy'] or (cast and (not cast.waiting or token!=cast.token or cast.cues[cast.turn]!=scene['id'])):
                raise ValueError('小熊还在表演')
            if token and not cast:raise ValueError('候场已结束，请重新开麦')
        res=self.listener.judge(scene,pcm)
        with self.lock:
            if cast and self.cast is cast and cast.waiting:cast.accepted=bool(res.get('matched'))
        return res

    def play(self, id, strength=100, sound=True,token=None,text=NO_TEXT,expo=False):
        with self.lock:
            if time.monotonic()<self.pause_until:
                raise ValueError('刚刚停止，请稍后再试')
            if not self.key:
                raise ValueError('当前仅可预览')
            if type(expo) is not bool or (expo and (self.cast or token or id in CUES)):
                raise ValueError('展会预录仅用于独立表情')
            if self.cast:
                if text is not NO_TEXT:
                    raise ValueError('请先结束接戏')
                return self.cast.trigger(id,strength,sound,token)
            if token or (self.factory is NativeDriver and id in CUES):
                raise ValueError('请开麦后接戏')
            if self.driver:
                raise ValueError('已有表演进行中')
            if self.uncertain:
                raise ValueError('上次停止未确认，请检查设备并重启剧场')
            if id not in SCENES:
                raise ValueError('未知表演')
            if type(sound)!=bool:
                raise ValueError('配音开关无效')
            scene=SCENES[id]
            if text is not NO_TEXT:
                line=speech_text(scene,text,sound,token)
                if not self.current()['voiceReady']:
                    raise ValueError('Q1 播报服务不可用')
                scene=dict(scene,line=line,sayMs=0,customSpeech=True)
                for field in ('original','subs','jaw'):
                    scene.pop(field,None)
            if expo and sound:scene=dict(scene,expo=True)
            sound=sound and not scene.get('silent')
            compile_scene(scene,strength)
            driver=self.factory(self.key)
            self.driver=driver
            self.interrupted=False
            self.started=None
            run=self.status['run']+1
            self.status.update(sentAt=None,mouth=None,mouthMoves=0,outputDetected=False,voice='待播' if sound else '静音',run=run,id=id,strength=strength,busy=True,step=-1,
                               message='准备中，正在给本段用到的部位回位',success=False)
            self.worker=threading.Thread(target=self._run,args=(driver,scene,strength,sound))
            self.worker.start()
            return run

    def _run(self, driver, scene, strength, sound):
        count=len(scene['frames'])
        audio=None
        def progress(index,receipt):
            with self.lock:
                if index==0:
                    self.started=time.monotonic()
                if 0<=index<count:
                    self.beat=time.monotonic()
                    self.status.update(step=index,message='%s · 第 %d / %d 拍'%(scene['name'],index+1,count))
            print(scene['id'],index,receipt,flush=True)
        def speak(text):
            with self.lock:
                if driver.cancel.is_set():
                    return
                try:
                    if not audio or not audio.recorded:
                        self.voice.send(text)
                    self.status.update(voice=audio.label if audio else 'Q1 SDK 语音',sentAt=time.time())
                    print(scene['id'],self.status['voice'],self.status['sentAt'],flush=True)
                except Exception:
                    self.status.update(voice='配音未发出')
                    if scene.get('customSpeech'):
                        raise RuntimeError('Q1 自定义播报请求失败') from None
                    raise
        def mouth(angle):
            with self.lock:
                self.status.update(mouth=angle,mouthMoves=self.status['mouthMoves']+1,outputDetected=audio.heard)
            print(scene['id'],'S13',angle,round(time.monotonic()-self.started,2),flush=True)
        ok=False
        try:
            native=isinstance(driver,NativeDriver)
            with automatic_writers() if native else nullcontext():
                try:
                    if native and sound:
                        audio=Output(scene,self.current()['voiceReady'])
                        with_sound(driver,scene,strength,progress,speak,audio,mouth)
                        with self.lock:
                            self.status.update(outputDetected=audio.heard)
                    else:
                        perform(driver,scene,strength,progress,speak if sound and self.voice and 'original' not in scene else None)
                finally:
                    if native:
                        driver.close()
            ok=not self.interrupted
            message='已发回位指令，串口已释放' if ok else '已停止，串口已释放'
            if ok and audio:message=audio.label+' · '+message
        except InterruptedError:
            message='演出中止，请核对实际姿态'
        except Exception as e:
            message='表演中止 · '+str(e)
        finally:
            with self.lock:
                if driver.epoch:
                    self.uncertain=True
                    self.status.update(ready=False)
                    message='停止未确认，请立即检查设备和电源'
                    ok=False
                self.driver=None
                self.status.update(busy=False,message=message,step=-1,success=ok)

    def stop(self):
        with self.lock:
            self.pause_until=time.monotonic()+1.0
            if self.driver:
                self.interrupted=True
                self.status.update(message='停止中')
                self.driver.cancel.set()
            worker=self.worker
        if worker:
            worker.join(4.2)
        with self.lock:
            if self.uncertain or self.driver:
                raise RuntimeError('停止未确认')


class Panel(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def respond(self,obj,status=200,mime='application/json'):
        body=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime if mime.startswith('audio/') else mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def allowed(self,post=False):
        host='127.0.0.1:%d'%self.server.server_port
        if self.headers.get_all('Host')!=[host]:
            return False
        if not post:
            return True
        if (self.headers.get_all('X-Bear')!=['1'] or
                self.headers.get_content_type()!='application/json'):
            return False
        site=self.headers.get_all('Sec-Fetch-Site')
        if site is not None and site!=['same-origin']:
            return False
        origin=self.headers.get_all('Origin')
        expected='http://'+host
        if origin==[expected]:
            return True
        # 本机 Chrome 的 Origin 可能丢掉端口。仅接受来自剧场首页的同源请求。
        return (origin==['http://127.0.0.1'] and site==['same-origin'] and
                self.headers.get_all('Referer')==[expected+'/'])

    def do_GET(self):
        if not self.allowed():
            return self.respond({},403)
        if self.path=='/status':
            return self.respond(self.server.stage.current())
        if self.path=='/scenes.json':
            return self.respond(DATA)
        if self.path in ('/','/face.js','/dialogue.js'):
            file,mime=('index.html','text/html') if self.path=='/' else (self.path[1:],'application/javascript')
            return self.respond((ROOT/file).read_bytes(),mime=mime)
        self.respond({},404)

    def do_POST(self):
        if not self.allowed(True):
            return self.respond({'ok':False,'error':'请求来源不符'},403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if self.path=='/recognize':
                if not 2<=n<=560000: raise ValueError('音频过长')
                self.connection.settimeout(6)
                payload=json.loads(self.rfile.read(n))
                sid=payload.get('id') if isinstance(payload,dict) else None
                if not isinstance(sid,str) or sid not in SCENES or not SCENES[sid].get('role'):
                    raise ValueError('无效的接戏提示')
                return self.respond(self.server.stage.hear(SCENES[sid],payload.get('pcm'),payload.get('token')))
            # The proxy may escape a supplementary Unicode character as 12 bytes.
            if not 2<=n<=(2048 if self.path=='/play' else 256):
                raise ValueError('请求长度无效')
            q=json.loads(self.rfile.read(n))
            if n>256 and not (isinstance(q,dict) and 'text' in q):
                raise ValueError('请求长度无效')
            if self.path=='/listening' and isinstance(q,dict) and set(q)=={'id','token'}:
                return self.respond(self.server.stage.listening(**q))
            if self.path=='/release' and isinstance(q,dict) and set(q)=={'token'}:
                return self.respond(self.server.stage.release(**q))
            if self.path=='/reserve' and isinstance(q,dict) and set(q) in ({'id','token','arms'},{'id','token','arms','steps'}):
                return self.respond(self.server.stage.reserve(**q))
            if self.path=='/stop' and q=={}:
                self.server.stage.stop()
                return self.respond({'ok':True})
            if (self.path=='/play' and type(q)==dict and
                    ('expo' not in q or type(q['expo']) is bool) and
                    set(q)-{'text','expo'} in ({'id','strength'},{'id','strength','sound'},{'id','strength','sound','token'})
                    and type(q['id'])==str):
                run=self.server.stage.play(**q)
                return self.respond(dict(ok=True,run=run))
            raise ValueError('请求无效')
        except (ValueError,RuntimeError) as e:
            self.respond({'ok':False,'error':str(e)},400)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',nargs='?',default='list',choices=['list','serve','preview']+list(SCENES))
    p.add_argument('--strength',default=100,type=int,choices=[75,100])
    args=p.parse_args()
    if args.action=='list':
        for scene in DATA:
            print('%-11s'%scene['id'],scene['name'],scene['description'])
        return
    key=args.action!='preview'
    if key and not board_ready():
        raise SystemExit('未找到板端 bear/control.py 或 ttyS1 不可用')
    voice=None
    if key:
        try:
            from speak import Speaker
            voice=Speaker()
        except Exception as e:
            print('配音不可用，请用 bash theatre.sh 启动',e,flush=True)
    stage=Stage(key,factory=NativeDriver,voice=voice)
    if args.action in ('serve','preview'):stage.listener.load()
    def interrupt(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,interrupt)
    if hasattr(signal,'SIGHUP'):
        signal.signal(signal.SIGHUP,interrupt)
    try:
        if args.action in ('serve','preview'):
            with ThreadingHTTPServer(('127.0.0.1',18776),Panel) as http:
                http.stage=stage
                print('毛眉齐 · http://127.0.0.1:18776/  退出按 Ctrl+C',flush=True)
                http.serve_forever(.2)
        else:
            if voice and not SCENES[args.action].get("original"):
                deadline=time.monotonic()+7
                while not voice.ready() and time.monotonic()<deadline:
                    time.sleep(.2)
            stage.play(args.action,args.strength)
            while stage.current()['busy']:
                stage.worker.join(.2)
            if not stage.current()['success']:
                raise SystemExit(stage.current()['message'])
    except KeyboardInterrupt:
        print('准备停止')
    finally:
        if isinstance(stage.listener,Edge):stage.listener.close()
        stage.stop()
        if voice:
            voice.close()

if __name__=='__main__':
    main()
