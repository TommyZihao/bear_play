"""毛眉齐头壳控制。仅对原控制器发起短会话，不读取或发送熊掌目标。"""
import http.client
import json
import re
import secrets
import threading
import time

HOST = '192.168.8.61:8765'
LIMITS = dict(F=[50,140,100], W=[50,140,100], G=[30,170,100], S=[30,170,100],
              A=[30,140,90], U=[60,170,120], M=[40,160,160],
              E=[50,110,110], X=[50,110,50], D=[60,95,75], P=[50,130,90],
              I=[80,115,None], K=[70,105,None])
HOME = {k:x[2] for k,x in LIMITS.items() if x[2] is not None}
# LIMITS must match the existing X5 calibration for the connection handshake.
# The theatre uses opening angle. Camera checks show the linkage is reversed.
HOME['M']=40
def board_targets(pose):
    return {k:200-v if k=='M' else v for k,v in pose.items()}

BOUNDS = dict(F=(68,132), W=(68,132), G=(46,154), S=(46,154),
              A=(44,119), U=(89,160), M=(40,160), E=(60,110),
              X=(50,100), D=(67,84), P=(73,107))

def check(targets):
    if not isinstance(targets,dict):
        raise ValueError('无效目标')
    for c,v in targets.items():
        if c not in BOUNDS or type(v) is not int or not BOUNDS[c][0] <= v <= BOUNDS[c][1]:
            raise ValueError('通道或幅度不允许 '+str(c))

def check_smile(pose):
    if pose.get('M',40)>40 and not (pose.get('A',90)<90 and pose.get('U',120)>120):
        raise ValueError('张嘴时两侧嘴角必须上扬')

class Driver:
    def __init__(self,key):
        if not re.fullmatch(r'[0-9a-fA-F]{32}',key):
            raise ValueError('请粘贴完整的实机链接')
        self.key = key
        self.client = secrets.token_hex(6)
        self.epoch = ''
        self.seq = 0
        self.last = {}
        self.cancel = threading.Event()
        self.lock = threading.RLock()

    def call(self, op, **data):
        conn = http.client.HTTPConnection(HOST, timeout=1.8)
        try:
            body = json.dumps(dict(op=op,client=self.client,epoch=self.epoch,**data))
            conn.request('POST','/api',body,{'Content-Type':'application/json','X-Key':self.key,
                         'Origin':'http://'+HOST,'Referer':'http://'+HOST+'/'})
            r = conn.getresponse()
            j = json.loads(r.read(16384))
            if j.get('error') or r.status!=200:
                raise RuntimeError(j.get('error') or '控制器返回 '+str(r.status))
            return j
        finally:
            conn.close()

    def connect(self):
        with self.lock:
            if self.epoch or self.cancel.is_set():
                raise RuntimeError('会话无效')
            r = self.call('connect',limits=LIMITS)
            self.epoch = r['epoch']
            if not self.epoch:
                raise RuntimeError('未获取控制权')
            return r.get('msg','已连接')

    def stop(self):
        self.cancel.set()
        with self.lock:
            if self.epoch:
                self.call('ping')  # 原接口的 stop 是全局指令，先核对会话仍属于本次表演
                r = self.call('stop')
                if '!STOP' not in r.get('msg',''):
                    raise RuntimeError('停止未确认')
                self.epoch = ''
                return r['msg']
            return '未连接'

    def active(self):
        if not self.epoch or self.cancel.is_set():
            raise InterruptedError('已中止')

    def wait(self,ms):
        end = time.monotonic()+ms/1000
        while True:
            self.active()
            left = end-time.monotonic()
            if left<=0:
                return
            if self.cancel.wait(min(1.0,left)):
                raise InterruptedError('已中止')
            if left>1:
                with self.lock:
                    self.active()
                    self.call('ping')

    def move(self,targets,ms,*,lip=False,tracking=False):
        if tracking and (lip or ms!=200 or any(k not in self.last for k in targets)):
            raise ValueError('动捕快速过渡仅限回正后')
        check(targets)
        check_smile({**self.last,**targets})
        if lip and (set(targets)!={'M'} or 'M' not in self.last):
            raise ValueError('口型只允许已初始化的 S13')
        if not targets or type(ms) is not int or not (150 if lip else 200 if tracking else 350)<=ms<=2500:
            raise ValueError('过渡时间或目标错误')
        for k,v in targets.items():
            if k not in self.last:
                ms = max(ms,1800)
            elif (15*abs(v-self.last[k])>ms if lip else
                  abs(v-self.last[k])*1000 > ((20 if tracking else 12) if k in 'DP' else 60 if tracking and k in 'EX' else 55)*ms):
                raise ValueError('速度过高 '+k)
        wire=board_targets(targets)
        for _ in range(3):
            with self.lock:
                self.active()
                self.seq+=1
                r=self.call('move',targets=wire,seq=self.seq,ms=ms,hands=False)
                if not r.get('retry'):
                    expected = '!M,'+str(ms)+''.join(',%s%04d'%(c,500+10*v) for c,v in wire.items())
                    if r.get('msg')!=expected:
                        raise RuntimeError('串口回执与目标不匹配')
                    self.last.update(targets)
                    return ms,r['msg']
            self.wait(160)
        raise RuntimeError('控制器忙')


def compile_scene(scene, strength=100):
    """预先校验完整序列，展开继承值。空字典表示回到本段用过的通道的自然位。"""
    if type(strength) is not int or strength not in (75,100):
        raise ValueError('幅度必须为 75 或 100')
    frames = scene['frames']
    if not 2 <= len(frames) <= (36 if scene.get('id')=='ma_call' else 16) or frames[-1]['targets'] != {}:
        raise ValueError('动作应以归位结束')
    pose, used, plan = HOME.copy(),set(),[]
    for f in frames:
        ms,hold,t=f['ms'],f['hold'],f['targets']
        check(t)
        if (type(ms) is not int or not 350<=ms<=2500 or
            type(hold) is not int or not 0<=hold<=1800):
            raise ValueError('过渡或停留时间无效')
        new=pose.copy() if t else HOME.copy()
        for c,v in t.items():
            delta=(v-HOME[c])*strength
            new[c]=HOME[c]+(1 if delta>=0 else -1)*((abs(delta)+50)//100)
        check_smile(new)
        send={c:v for c,v in new.items() if pose[c]!=v}
        for c,v in send.items():
            if abs(v-pose[c])*1000 > (12 if c in 'DP' else 55)*ms:
                raise ValueError('目标变化过快 '+c)
        used.update(send)
        plan.append((send,ms,hold))
        pose=new
    if not used or sum(t+h for _,t,h in plan)>(30000 if scene.get('id')=='ma_call' else 18000 if scene.get('id')=='kx_hero' else 12000):
        raise ValueError('动作为空或过长')
    return {c:v for c,v in HOME.items() if c in used},plan


def perform(driver, scene, strength=100, report=lambda *args:None, speak=None):
    ready,plan=compile_scene(scene,strength)
    try:
        driver.connect()
        duration,receipt=driver.move(ready,1800)
        report(-1,receipt)
        driver.wait(duration+110)
        until=scene.get("sayMs") if speak else None
        for i,(targets,ms,hold) in enumerate(plan):
            duration,receipt=driver.move(targets,ms) if targets else (ms,'保持')
            report(i,receipt)
            left=duration+hold
            if until is not None:
                if until<left:
                    driver.wait(until)
                    left-=until
                    if not driver.cancel.is_set():
                        speak(scene['line'])
                    until=None
                else:
                    until-=left
            driver.wait(left)
        driver.wait(120)
    finally:
        if driver.epoch:
            try:
                result=driver.stop()
                if '!STOP' not in result:
                    raise RuntimeError(result)
            except Exception as err:
                raise RuntimeError('未确认停止，请检查驱动板和电源') from err
            report(len(plan),result)
