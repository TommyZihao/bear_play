"""Short, optional Q1 stage steps. Only the MC velocity interface, no leg targets."""
import math, threading, time, os, select, sys, json

# On settled beats between arm accents. MC owns foot placement and balance.
MARKS={'ma_in':((.12,1,0),(2.28,-1,0)), 'ma_cheer':((.12,0,1),(2.28,0,-1))}
SPEED=.25
PULSE=.50

def velocity(cue,t):
    if cue in MARKS:
        for at,x,y in MARKS[cue]:
            if at<=t<at+PULSE:return SPEED*x,SPEED*y
    return 0.,0.

class Steps:
    def __init__(self,upper):
        from aimdk_msgs.srv import GetCurrentInputSource,SetMcInputSource
        from aimdk_msgs.msg import McLocomotionVelocity,McInputAction
        from nav_msgs.msg import Odometry
        from rclpy.qos import qos_profile_sensor_data
        n=self.n=upper.node
        self.upper=upper
        self.source='mmq_scene_3de6e048'
        self.get=n.create_client(GetCurrentInputSource,'/aimdk_5Fmsgs/srv/GetCurrentInputSource')
        self.set=n.create_client(SetMcInputSource,'/aimdk_5Fmsgs/srv/SetMcInputSource')
        self.pub=n.create_publisher(McLocomotionVelocity,'/aima/mc/locomotion/velocity',10)
        self.msg=McLocomotionVelocity()
        self.msg.source=self.source
        self.actions=McInputAction
        self.odom=None
        self.registered=False
        self.origin=None
        self.pending=None
        self.until=self.poll_at=0.
        self.sent=(0.,0.)
        def update(q):
            a=q.pose.pose.position;o=q.pose.pose.orientation;v=q.twist.twist.linear
            self.odom=(time.monotonic(),a.x,a.y,math.hypot(o.x,o.y),math.hypot(v.x,v.y))
        n.create_subscription(Odometry,'/odom',update,qos_profile_sensor_data)
    def read(self):
        m=self.odom
        if not m or not all(map(math.isfinite,m)) or time.monotonic()-m[0]>.16:
            raise RuntimeError('脚步位置反馈失联 %.3fs' % (time.monotonic()-m[0] if m else -1))
        if m[3]>.105 or m[4]>.47:raise RuntimeError('姿态或速度超过排练限制')
        if self.origin and math.dist(m[1:3],self.origin)>.16:raise RuntimeError('移位超出排练范围')
        return m
    def call(self,add=None,async_read=False):
        cli=self.get if add is None else self.set
        req=cli.srv_type.Request()
        req.request.header.stamp=self.n.get_clock().now().to_msg()
        if add is not None:
            req.action.value=self.actions.INPUTACTION_ADD if add else self.actions.INPUTACTION_DELETE
            req.input_source.name=self.source
            if add:
                req.input_source.priority=30
                req.input_source.timeout=350
                self.registered=True
        f=cli.call_async(req)
        if async_read:return f
        done=threading.Event()
        f.add_done_callback(lambda _:done.set())
        if not done.wait(.8):raise RuntimeError('步态服务超时')
        r=f.result()
        if r.response.header.code:raise RuntimeError('步态服务未确认')
        if add is None:self.owner(r)
    def owner(self,r):
        if self.sent!=(0.,0.) and r.input_source.name!=self.source:raise RuntimeError('未取得步态控制权')
        if r.response.header.code or r.input_source.name not in ('',self.source):
            raise RuntimeError('步态正在由另一输入源控制')
    def send(self,x=0.,y=0.):
        m=self.msg
        m.header.stamp=self.n.get_clock().now().to_msg()
        m.header.sequence+=1
        m.forward_velocity=float(x)
        m.lateral_velocity=float(y)
        self.pub.publish(m)
        self.sent=(x,y)
    def prepare(self):
        end=time.monotonic()+4
        while not (self.odom and self.get.service_is_ready() and self.set.service_is_ready() and self.pub.get_subscription_count()):
            if time.monotonic()>end:raise RuntimeError('步态或里程计未就绪')
            time.sleep(.05)
        m=self.read()
        if m[3]>.045 or m[4]>.04:raise RuntimeError('机身尚未站稳')
        self.origin=m[1:3]
        self.call()
        self.call(True)
        for _ in range(14):self.send();time.sleep(.015)
        self.call()
        print('STEPS REGISTERED',self.origin,flush=True)
    def tick(self,cue,t):
        now=time.monotonic()
        self.read()
        if self.pending:
            if self.pending.done():
                self.owner(self.pending.result())
                self.pending=None
            elif now-self.pending_since>.22:raise RuntimeError('步态仲裁反馈超时')
        if not self.pending and now>=self.poll_at:
            self.pending=self.call(async_read=True);self.pending_since=now
            self.poll_at=now+.10
        goal=velocity(cue,t)
        if goal!=self.sent or now>=self.until:
            if goal!=self.sent:
                if any(goal):
                    m=self.read()
                    if m[3]>.055 or m[4]>.045 or math.dist(m[1:3],self.origin)>.115:
                        raise RuntimeError('小熊还未站稳或偏移，请检查场地')
                print('MARK',round(t,2),goal,self.odom,file=sys.stderr,flush=True)
            self.send(*goal)
            self.until=now+.015
    def close(self):
        if not self.registered:return
        for _ in range(24):self.send();time.sleep(.015)
        self.call(False)
        self.registered=False
        print('STEPS RELEASED',self.odom,flush=True)


def entrance(u,end):
    # Q1 stops publishing leg odometry in custom upper mode. Keep the
    # entrance in walking mode, return control before changing mode.
    steps=Steps(u)
    u.prepare(walk_only=True)
    try:
        steps.prepare()
        if end.is_set():return False
        print('READY',flush=True)
        buf=b''
        cue=''
        start=beat=time.monotonic()
        previous=0.
        seen=set()
        while not end.is_set():
            now=time.monotonic()
            if select.select([sys.stdin],[],[],0)[0]:
                part=os.read(0,4096)
                if not part:return False
                buf+=part
                while b'\n' in buf:
                    line,buf=buf.split(b'\n',1)
                    beat=now
                    if line==b'ping':continue
                    if cue:raise RuntimeError('上场动作尚未结束')
                    cue,start,_=json.loads(line)
                    if cue not in MARKS or cue in seen or not -.05<now-start<.3:raise RuntimeError('上场提示无效')
                    seen.add(cue)
                    if u.rpc()!=('BIPED_WALK_RUN',100):raise RuntimeError('步态模式已变化')
            if now-beat>.95:return False
            if previous and now-previous>.12:raise RuntimeError('步态时序中断')
            previous=now
            steps.tick(cue,now-start)
            if cue and now-start>4.13:
                m=steps.read()
                if m[3]>.045 or m[4]>.045:raise RuntimeError('脚步未停稳')
                print('FINISH',cue,m,file=sys.stderr,flush=True)
                if cue=='ma_cheer':return True
                print('SETTLED',flush=True)
                cue=''
            end.wait(.009)
        return False
    finally:steps.close()
