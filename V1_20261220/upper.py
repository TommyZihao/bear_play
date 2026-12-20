"""Q1 MC custom upper only. Joint targets are radians relative to the live rest pose."""
import sys,math,time,signal,json,select,threading,os
from pathlib import Path

NAMES=['waist_roll_joint','waist_yaw_joint']+[side+'_'+joint+'_joint' for side in ('left','right') for joint in ('shoulder_pitch','shoulder_roll','shoulder_yaw','elbow')]
REST=(0,0,.017,.225,0,1.02,.017,-.223,0,1.02)
# Shoulder pitch, roll, yaw, elbow offsets. No waist or leg motion.
ZERO=(0.,0.,0.,0.)
def r(p=0.,roll=0.,yaw=0.,el=0.):return ZERO+(p,roll,yaw,el)
def l(p=0.,roll=0.,yaw=0.,el=0.):return (p,roll,yaw,el)+ZERO
def both(p,roll,el):return (p,roll,0.,el,p,-roll,0.,el)
SCORE={
 'check':[(0,r()),(1.35,r(-.27,-.1,0.,-.14)),(1.85,r(-.27,-.1,0.,-.14)),(3.15,r()),
          (4.6,both(-.19,.02,-.19)),(5.8,both(-.13,.20,-.10)),(6.35,both(-.13,.20,-.10)),(7.7,r())],
 'probe':[(0,r()),(1.2,r(-.13,-.08,0.,-.08)),(1.7,r(-.13,-.08,0.,-.08)),(3.,r())],
}
# Offsets in the joint frame. Keep the elbow and wrist OUTSIDE the bear's
# wider head, even when the head turns. No object contact.
gather=r(-.66,-.54,-.27,-.85)
flick=r(-1.27,-1.17,-.98,-.81)
outside=r(-.63,-1.04,-.47,-.37)
point=r(-1.26,-.13,.16,.10)
point2=r(-1.33,-.13,.16,.10)
hat=l(-.79,.51,.19,-.67)
toss=l(-1.04,.96,.67,-.65)
chest=(-.57,.025,-.26,-1.23,-.57,-.025,.26,-1.23)
rip=(-.56,.91,.34,-.82,-.56,-.91,-.34,-.82)
SCORE.update({
 'ma_tom':[(0,r()),(.80,gather),(1.38,flick),(1.61,flick),(2.26,outside),(3.34,r())],
 'ma_call':[(0,r()),(1.15,point),(1.90,point),(3.34,r()),
    (7.1,r()),(8.09,r(-.77,-.43,.03,-.41)),(8.46,r(-.77,-.43,.03,-.41)),(9.62,r()),
    (11.64,r()),(12.70,r(-.53,-.21,.11,-.61)),(13.52,point2),(14.58,point2),(16.06,r()),
    (17.09,l()),(18.13,hat),(18.84,toss),(19.18,toss),(20.5,l()),
    (21.38,l()),(22.76,chest),(23.47,chest),(24.24,rip),(25.27,rip),(26.82,r())],
 'path':[(0,r()),(1.72,gather),(3.18,flick),(3.82,flick),(5.15,outside),(7.2,r()),
    (9.75,point2),(10.37,point2),(12.97,r()),(14.64,hat),(15.96,toss),(16.64,toss),(18.94,r()),
    (21.22,chest),(22.05,chest),(23.95,rip),(24.66,rip),(26.89,r())]})
# Kangxi keeps a slower, more economical gesture vocabulary.
invite=r(-.69,-.24,.16,-.40)
halt=r(-.89,-.37,.11,-.49)
open_arms=both(-.48,.35,-.35)
SCORE.update({
'kx_ask':[(0,r()),(1.38,invite),(2.15,invite),(3.85,r())],
'kx_stop':[(0,r()),(1.01,halt),(1.85,halt),(3.05,r()),(4.46,l(-.60,.17,-.16,-.25)),(5.8,r())],
'kx_hunt':[(0,r()),(3.6,r()),(5.01,invite),(6.45,invite),(8.45,r())],
'kx_right':[(0,r()),(1.3,l(-.5,.22,-.12,-.3)),(2.75,l()),(5.,open_arms),(7.48,r())],
'kx_why':[(0,r()),(1.65,open_arms),(2.73,open_arms),(4.7,r())],
'kx_hero':[(0,r()),(1.16,open_arms),(3.24,open_arms),(4.62,r()),(9.78,r()),(11.6,invite),
 (13.54,r()),(14.46,invite),(15.2,r(-.38,-.09,0.,-.16)),(15.87,invite),(17.12,r())]})
CUSTOM='BIPED_CUSTOM_UPPER'
WALK='BIPED_WALK_RUN'

def pose(key,elapsed,scale=1.):
    score=SCORE.get(key)
    if not score or elapsed<0:return r()
    for (a,x),(b,y) in zip(score,score[1:]):
        if elapsed<b:
            t=.5-.5*math.cos(math.pi*(elapsed-a)/(b-a))
            return tuple(scale*(u+t*(v-u)) for u,v in zip(x,y))
    return r()

def guarded(base,offset):
    out=list(base[:2])+[a+b for a,b in zip(base[2:],offset)]
    if len(out)!=10:raise RuntimeError('上肢关节缺失')
    for i,x in enumerate(out):
        lo,hi=[(-.08,.08),(-.08,.08),(-1.43,.16),(.09,1.49),(-.40,.89),(-.35,1.30),(-1.43,.16),(-1.49,-.09),(-1.10,.40),(-.35,1.30)][i]
        if not lo<=x<=hi:raise RuntimeError('超出试演范围 '+NAMES[i])
    return out

def verify_base(base):
    guarded(base,r())
    if any(abs(a-b)>.105 for a,b in zip(base,REST)):raise RuntimeError('双臂没有处于站立自然位')
    for seq in SCORE.values():
        for _,offset in seq:guarded(base,offset)

class Upper:
    def __init__(self):
        import rclpy
        from rclpy.signals import SignalHandlerOptions
        from rclpy.qos import qos_profile_sensor_data
        from sensor_msgs.msg import JointState
        from aimdk_msgs.msg import JointCommand,JointCommandArray,JointStateArray
        from aimdk_msgs.srv import GetMcAction,SetMcAction
        rclpy.init(args=[],signal_handler_options=SignalHandlerOptions.NO)
        self.ros=rclpy
        self.node=n=rclpy.create_node('mmq_upper_'+str(os.getpid()))
        self.get=n.create_client(GetMcAction,'/aimdk_5Fmsgs/srv/GetMcAction')
        self.set=n.create_client(SetMcAction,'/aimdk_5Fmsgs/srv/SetMcAction')
        self.state=None
        def update(msg):
            j=dict(zip(msg.name,msg.position))
            if all(k in j and math.isfinite(j[k]) for k in NAMES):
                self.state=(time.monotonic(),tuple(j[k] for k in NAMES))
        n.create_subscription(JointState,'/upper_body_joint_states',update,qos_profile_sensor_data)
        self.custom=None
        def custom(msg):
            if not self.custom:
                print('MC',[(j.name,round(j.position,3)) for j in msg.joints],flush=True)
            self.custom=(time.monotonic(),{j.name:j.position for j in msg.joints})
        n.create_subscription(JointStateArray,'/aima/mc/custom/joint/state',custom,qos_profile_sensor_data)
        self.topic='/aima/mc/custom/joint/command'
        self.pub=n.create_publisher(JointCommandArray,self.topic,qos_profile_sensor_data)
        self.msg=JointCommandArray()
        self.names=NAMES[2:]+NAMES[:2]
        for name in self.names:
            j=JointCommand();j.name=name;j.stiffness=20.;j.damping=3.
            self.msg.joints.append(j)
        self.seq=0
        self.done=threading.Event()
        def spin():
            while not self.done.is_set() and rclpy.ok():rclpy.spin_once(n,timeout_sec=.05)
        self.spin=threading.Thread(target=spin,daemon=True)
        self.spin.start()
        self.changed=False
    def read(self):
        if not self.state or time.monotonic()-self.state[0]>.25:raise RuntimeError('关节反馈中断')
        return self.state[1]
    def rpc(self,mode=None):
        c=self.set if mode else self.get
        q=c.srv_type.Request()
        if mode:
            q.header.stamp=self.node.get_clock().now().to_msg()
            q.source='mmq_upper'
            q.command.action_desc=mode
        else:q.request.header.stamp=self.node.get_clock().now().to_msg()
        fut=c.call_async(q)
        event=threading.Event();fut.add_done_callback(lambda _:event.set())
        if not event.wait(1.25):raise RuntimeError('上肢模式回执超时')
        res=fut.result()
        if mode:
            if res.response.header.code!=0:raise RuntimeError('上肢模式切换失败')
            return
        if res.header.code!=0:raise RuntimeError('未读到模式')
        return res.info.action_desc,res.info.status.value
    def switch(self,mode):
        self.rpc(mode)
        for _ in range(25):
            time.sleep(.1)
            if self.rpc()==(mode,100):return
        raise RuntimeError('模式未稳定')
    def prepare(self,walk_only=False):
        import http.client
        c=http.client.HTTPConnection('127.0.0.1',8081,timeout=1)
        try:
            c.request('GET','/status')
            state=json.loads(c.getresponse().read(2048))
            if any(state.get(k) is not False for k in ('walking','transitioning','registered','estopped')) or state.get('error'):
                raise RuntimeError('行走控制器未空闲')
        finally:c.close()
        limit=time.monotonic()+12
        while not (self.state and self.pub.get_subscription_count() and self.get.service_is_ready() and self.set.service_is_ready()):
            if time.monotonic()>limit:raise RuntimeError('上肢控制接口未就绪')
            time.sleep(.1)
        subscribers=self.node.get_subscriptions_info_by_topic(self.topic)
        if not any(q.node_name=='mc_ros2_node' and q.topic_type=='aimdk_msgs/msg/JointCommandArray' for q in subscribers):
            raise RuntimeError('MC 接收端不匹配')
        if self.node.count_publishers(self.topic)!=1:raise RuntimeError('其他程序正在控制上肢')
        if self.rpc()!=(WALK,100):raise RuntimeError('当前模式不允许直接进入上肢控制')
        base=self.read();verify_base(base)
        time.sleep(.35)
        if max(abs(a-b) for a,b in zip(base,self.read()))>.035:raise RuntimeError('上肢仍在运动')
        print('BASE',base,flush=True)
        if walk_only:return
        self.changed=True
        self.switch(CUSTOM)
        time.sleep(.35)
        end=time.monotonic()+1.
        while not self.custom and time.monotonic()<end:time.sleep(.03)
        if not self.custom:raise RuntimeError('MC 未发布自定义上肢状态')
        if list(self.custom[1])!=self.names:raise RuntimeError('上肢反馈次序与命令不一致')
        self.base=self.read();verify_base(self.base)
        if max(abs(a-b) for a,b in zip(base,self.base))>.10:raise RuntimeError('进入上肢模式后姿态偏差')
        self.speed=.009
        self.last=self.base
        self.next_check=time.monotonic()+.5
    def tick(self,delta):
        if time.monotonic()>self.next_check:
            if self.node.count_publishers(self.topic)!=1:raise RuntimeError('上肢正在被其他程序控制')
            self.next_check=time.monotonic()+.5
        target=guarded(self.base,delta)
        actual=self.read()
        ts,mc=self.custom
        if time.monotonic()-ts>.22 or any(not math.isfinite(mc.get(k,math.nan)) or abs(mc[k]-actual[i])>.09 for i,k in enumerate(NAMES) if i>=2):
            raise RuntimeError('上肢双路反馈不一致')
        if max(abs(a-b) for a,b in zip(self.last,actual))>.22:raise RuntimeError('手臂跟踪偏差过大')
        # Clamp per-frame travel even after scheduling jitter.
        # Preserve the path when a motor falls behind, never build up a
        # backlog of delayed poses. Slow down before the tracking interlock.
        gap=max(abs(a-b) for a,b in zip(self.last,actual))
        step=min(self.speed,max(0.,.196-gap))
        out=[p+min(step,max(-step,q-p)) for p,q in zip(self.last,target)]
        self.msg.header.stamp=self.node.get_clock().now().to_msg()
        self.msg.header.sequence=self.seq;self.seq+=1
        for j in self.msg.joints:j.position=float(out[NAMES.index(j.name)])
        self.pub.publish(self.msg)
        self.last=out
    def close(self):
        try:
            if self.changed and self.rpc()==(CUSTOM,100):
                self.switch(WALK)
                print('RESTORED',self.rpc(),flush=True)
        finally:
            self.done.set()
            self.spin.join(1)
            self.node.destroy_node()
            self.ros.try_shutdown()

def run(probe=None,steps=False):
    end=threading.Event()
    for sig in (signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(sig,lambda *_:end.set())
    u=Upper()
    try:
        if steps:
            from footwork import entrance
            if not entrance(u,end) or end.is_set():return
        u.prepare()
        if not probe:u.speed=.0175
        start=beat=next_tick=time.monotonic()
        cue,scale=(probe or ''),1.
        buf=b''
        print('SETTLED' if steps else 'READY',flush=True)
        while not end.is_set():
            now=time.monotonic()
            if probe:
                if now-start>SCORE[probe][-1][0]+.4:break
                if u.seq%80==0:print('ARMS',round(now-start,2),[round(k,3) for k in u.read()[2:]],flush=True)
            else:
                if select.select([sys.stdin],[],[],0)[0]:
                    chunk=os.read(0,4096)
                    if not chunk:break
                    buf+=chunk
                    while b'\n' in buf:
                        packet,buf=buf.split(b'\n',1)
                        beat=now
                        if packet!=b'ping':
                            cue,start,scale=json.loads(packet)
                            if cue not in ('ma_in','ma_cheer','ma_tom','ma_call','ma_end','kx_first','kx_ask','kx_mercy','kx_stop','kx_hunt','kx_right','kx_why','kx_hero') or scale not in (.75,1.) or not -.05<now-start<.4:
                                raise RuntimeError('上肢提示过期或无效')
                if now-beat>2.5:break
            u.tick(pose(cue,now-start,scale))
            next_tick=max(next_tick+.01,time.monotonic()+.001)
            end.wait(max(0,next_tick-time.monotonic()))
        # Return without snapping or continuing the interrupted score.
        u.speed=.008
        for _ in range(310):
            u.tick(r())
            if max(abs(a-b) for a,b in zip(u.last,u.base))<.001:break
            time.sleep(.01)
        time.sleep(.2)
    finally:u.close()

if __name__=='__main__':
    if sys.argv[1:] in (['probe'],['check'],['path']):run(sys.argv[1])
    elif sys.argv[1:]==['pipe']:run()
    elif sys.argv[1:]==['steps']:run(steps=True)
