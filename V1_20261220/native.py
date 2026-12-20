"""Use the installed calibrated controller in a private, short-lived child.
No HTTP listener. A closed pipe, lost heartbeat or client exit releases the board.
"""
from pathlib import Path
import sys, os, json, time, select, subprocess, signal, secrets
from contextlib import contextmanager
from bear import Driver, LIMITS, perform

ROOT=Path(__file__).resolve().parent
CONTROL=ROOT.parent/'bear'/'control.py'
PORT='/dev/ttyS1'

def available():
    return CONTROL.is_file() and os.access(PORT,os.R_OK|os.W_OK)

@contextmanager
def automatic_writers():
    # Leave manual stop and the robot's other functions available.
    restore=[]
    def system(*args):
        return subprocess.run(['sudo','-n','systemctl',*args],stdout=subprocess.DEVNULL,timeout=6).returncode
    try:
        for unit in ('mouth-talk.service','arm-look.service'):
            if system('is-active','--quiet',unit)==0:
                restore.append(unit)
                if system('stop',unit):
                    raise RuntimeError('自动表情程序未让出控制权')
        yield
    finally:
        for unit in restore:
            if system('start',unit):
                print('未恢复 '+unit,file=sys.stderr)

def controller():
    import importlib.util
    spec=importlib.util.spec_from_file_location('mmq_original',CONTROL)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if mod.limits!=LIMITS:
        raise RuntimeError('头壳标定不匹配')
    board=mod.Board(PORT)
    def terminate(*_):
        raise SystemExit
    signal.signal(signal.SIGTERM,terminate)
    signal.signal(signal.SIGHUP,terminate)
    try:
        while True:
            board.tick()
            if not select.select([sys.stdin],[],[],.15)[0]:
                continue
            line=sys.stdin.readline()
            if not line: break
            try:
                req=json.loads(line)
                if req['op']=='stop' and (req['client']!=board.owner or req['epoch']!=board.epoch):
                    raise RuntimeError('会话无效')
                result=board.handle(req)
            except Exception as exc:
                result=dict(error=str(exc))
            print(json.dumps(result),flush=True)
    finally:
        board.stop()

class NativeDriver(Driver):
    def __init__(self,key=None):
        super().__init__(secrets.token_hex(16))
        self.proc=None
    def call(self,op,**data):
        if self.proc is None:
            if op!='connect' or not available():
                raise RuntimeError('请检查板端控制文件与 ttyS1')
            self.proc=subprocess.Popen([sys.executable,'-Bu',str(ROOT/'native.py'),'controller'],
               stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        self.proc.stdin.write(json.dumps(dict(op=op,client=self.client,epoch=self.epoch,**data))+'\n')
        self.proc.stdin.flush()
        if not select.select([self.proc.stdout],[],[],1.8)[0]:
            raise RuntimeError('板端控制器未响应')
        line=self.proc.stdout.readline()
        if not line: raise RuntimeError('板端控制器退出，请核对标定')
        result=json.loads(line)
        if 'error' in result:
            raise RuntimeError(result['error'])
        return result
    def close(self):
        if self.proc:
            try:
                self.proc.stdin.close()
            finally:
                try: self.proc.wait(2)
                except subprocess.TimeoutExpired:
                    self.proc.terminate()
                    self.proc.wait(2)
                self.proc.stdout.close()

# Deliberately separate from face scenes and the browser API.
PAWS={'I':(98,107,89,98),'K':(88,79,97,88)}
def test_paw(ch,driver):
    sequence=PAWS[ch]
    lo,hi,_=LIMITS[ch]
    if any(type(a)!=int or not lo<=a<=hi for a in sequence):
        raise ValueError('手掌越界')
    try:
        driver.connect()
        for n,angle in enumerate(sequence):
            driver.active()
            ms=2400 if not n else 1750
            driver.seq+=1
            r=driver.call('move',seq=driver.seq,targets={ch:angle},ms=ms,hands=True)
            if r.get('msg')!=f'!M,{ms},{ch}{500+10*angle:04d}':
                raise RuntimeError('手掌回执不符，已中止')
            print(ch,angle,r['msg'],flush=True)
            driver.wait(ms+420)
    finally:
        try:
            if driver.epoch: print(driver.stop(),flush=True)
        finally: driver.close()

if __name__=='__main__':
    if sys.argv[1:] == ['controller']:controller()
    elif len(sys.argv)==3 and sys.argv[1]=='paw' and sys.argv[2] in PAWS:
        test_paw(sys.argv[2],NativeDriver())
