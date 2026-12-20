"""The RK3576 process receives one cue at a time through an SSH pipe."""
from pathlib import Path
import json, select, subprocess, sys, threading, time

def serve():
    from dialogue import Listener
    import contextlib
    engine=Listener()
    with contextlib.redirect_stdout(sys.stderr):
        engine.load()
        for _ in range(700):
            if engine.ready:break
            time.sleep(.05)
        if not engine.ready:return
    print('READY '+engine.engine,flush=True)
    for line in sys.stdin:
        try:
            q=json.loads(line)
            started=time.monotonic()
            r=engine.judge(q['scene'],q['pcm'])
            r.update(engine='RK3576 / '+r['engine'],asrMs=round((time.monotonic()-started)*1000))
        except Exception:
            r={'error':'RK 识别未完成，请重试','matched':False}
        print(json.dumps(r,ensure_ascii=False),flush=True)

class Edge:
    def __init__(self):
        self.ready=False
        self.engine='RK3576'
        self.lock=threading.Lock()
        self.stop=threading.Event()
        self.proc=None
    def load(self):
        threading.Thread(target=self.supervise,daemon=True).start()
    def supervise(self):
        while not self.stop.is_set():
            try:
                key=next((Path.home()/'.ssh').glob('id_ed25519_*_soc0'))
                with subprocess.Popen(['ssh','-T','-i',str(key),'-o','BatchMode=yes','-o','IdentitiesOnly=yes',
                    '-o','StrictHostKeyChecking=yes','-o','ServerAliveInterval=5','-o','ServerAliveCountMax=2',
                    '-o','ConnectTimeout=4','run@10.1.1.100',
                    'cd ~/mmq_stage && PYTHONPATH=lib OPENBLAS_NUM_THREADS=1 exec nice -n 10 python3 -Bu edge.py'],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
                    self.proc=p
                    hello=p.stdout.readline().strip() if select.select([p.stdout],[],[],42)[0] else b''
                    ok=hello.startswith(b'READY ')
                    if ok:self.engine='RK3576 / '+hello[6:].decode()
                    if not ok:p.terminate()
                    self.ready=ok and p.poll() is None and not self.stop.is_set()
                    if self.stop.is_set():p.terminate()
                    p.wait()
            except (OSError,StopIteration):pass
            self.ready=False
            self.stop.wait(3)
    def close(self):
        self.stop.set()
        if self.proc and self.proc.poll() is None:self.proc.terminate()
    def judge(self,scene,pcm):
        if not self.ready:raise ValueError('RK 识别器连接中')
        if not self.lock.acquire(False):raise ValueError('正在识别上一句')
        p=self.proc
        try:
            q={'scene':{'id':scene['id'],'cue':scene['cue']},'pcm':pcm}
            p.stdin.write((json.dumps(q)+'\n').encode())
            p.stdin.flush()
            if not select.select([p.stdout],[],[],6)[0]:raise TimeoutError
            return json.loads(p.stdout.readline())
        except (OSError,ValueError):
            if p.poll() is None:p.terminate()
            raise ValueError('RK 语音连接中断，请稍后重试')
        finally:self.lock.release()

if __name__=='__main__':serve()
