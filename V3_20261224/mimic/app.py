from exhibit import Station
import camera_inputs
from gestures import ThumbHold
import os,sys,time,json,secrets,threading,subprocess as sp,shlex,fcntl,signal,webbrowser,select
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from arms import offsets,ZERO,waist_target,sculpt
from statistics import median
from tracking import ArmTrack,arm_ears,clamp
from motion import Mapper,Calibrate,HOME,dist
SECRET=os.environ.pop('SSHPASS','')
HERE=Path(__file__).resolve().parent
GALLERY=HERE.parent/'毛眉齐实拍剧场'
TOKEN=secrets.token_hex(24)
CLOCK=time.monotonic
def background(f):
 thread=threading.Thread(target=f,daemon=True);thread.start();return thread

def ready_sound():
 play_cue('Tink')

def tracking_sound():
 play_cue('Funk')

def play_cue(name):
 # Run on the Mac only. Playback failure must never slow or end the control loop.
 if sys.platform!='darwin':return
 try:
  sp.run(['/usr/bin/afplay','-v','0.55',f'/System/Library/Sounds/{name}.aiff'],
         stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL,timeout=3,check=True)
 except (OSError,sp.SubprocessError):
  print('Mac 提示音播放失败',name,flush=True)

# The preview process can import SDK modules, but cannot even construct
# a controller until the normal calibrated green-button action releases it.
IMPORT_GATE=(HERE/'posture.py').read_text()+"""
import sys
if not preview_gate() or sys.stdin.readline(32) != "START\\n":
 raise SystemExit(0)
"""
# Reuse the existing loopback service. Never replace a live or busy theatre.
STAGE_BOOT=r"""
if ! ss -H -ltn 'sport = :18776' | grep -q .; then
 (
  umask 077
  exec 9>"$HOME/.mmq-stage-start.lock"
  if flock -n 9; then
   if ! ss -H -ltn 'sport = :18776' | grep -q . && ! pgrep -f '^python[^ ]* .*stage[.]py serve' >/dev/null; then
    nohup bash theatre.sh serve </dev/null >"$HOME/.mmq-stage-start.log" 2>&1 9>&- &
   fi
  fi
 )
fi
"""
STAGE_WAIT=r"""
for i in $(seq 1 60); do
 if ss -H -ltn 'sport = :18776' | grep -q .; then break; fi
 sleep .2
done
"""
def controller(upper=False,standby=False):
 script=(HERE/'follower.py').read_text()
 cmd='bash -c '+shlex.quote('set -e; cd ~/doc/3-motor/bear_theatre; '+STAGE_BOOT+STAGE_WAIT+'exec python3 -Bu -c '+shlex.quote(script))
 if upper:
  # Use the same ROS environment as the deployed theatre. No persistent daemon.
  script='import rclpy,aimdk_msgs.msg,aimdk_msgs.srv,sensor_msgs.msg,upper,native,inspect,urllib.request\n'+(IMPORT_GATE if standby else '')+(HERE/'arms.py').read_text()+'\n'+script
  # The installed colcon chain already sources Humble. Avoid running the
  # entire ROS setup twice, keeping a fallback for unchained SDK installs.
  shell=('set -e; cd ~/doc/3-motor/bear_theatre; '+STAGE_BOOT+
         'sdk=~/doc/4-robot/q1-sdk-v1.1.8.0/install/setup.bash; '
         'grep -q \'^COLCON_CURRENT_PREFIX="/opt/ros/humble"$\' "$sdk" || source /opt/ros/humble/setup.bash; '
         'source "$sdk"; '
         'export RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_LOCALHOST_ONLY=0; '
         +STAGE_WAIT+'exec python3 -Bu -c '+shlex.quote(script))
  cmd='bash -c '+shlex.quote(shell)
 env=os.environ.copy()
 if SECRET:env['SSHPASS']=SECRET
 else:env['SSH_ASKPASS_REQUIRE']='never'
 host=os.getenv('BEAR_SSH_HOST','sunrise@192.168.8.61')
 if not host or host.startswith('-') or any(c.isspace() for c in host):raise ValueError('板端 SSH 地址不合法')
 return sp.Popen((['sshpass','-e'] if SECRET else [])+['ssh','-T','-C','-o','IPQoS=lowdelay','-o','BatchMode='+('no' if SECRET else 'yes'),'-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10' if standby else 'ConnectTimeout=5','-o','ServerAliveInterval=2','-o','ServerAliveCountMax=2',host,cmd],stdin=sp.PIPE,stdout=sp.PIPE,text=True,env=env)

class Studio:
 def __init__(self):
  self.lock=threading.RLock()
  self.standby=None;self.warm_status='';self.warm_at=-100;self.auto_enabled=False
  self.warm_buf=b'';self.warm_seen=0.
  self.retry_at=0.;self.retry_delay=1.
  self.passive=False;self.tab='';self.beat=0;self.open=False;self.cam=False;self.worker=False;self.state='相机未启动'
  self.jpeg=None;self.tick=0;self.lastface=0;self.fps=0;self.latency=0;self.frame=0
  self.active=False;self.robot='未连接';self.ack={};self.stop=False;self.park=False
  self.profiles={}
  self.cue_live=False;self.alert_sent=False;self.interruption=''
  self.view="wide";self.high=False;self.newframe=threading.Condition();self.seq=0
  self.source=camera_inputs.DEFAULT;self.sources={};self.refreshing=False;self.camera_epoch=0
  self.mode="ears";self.armstate="";self.waist=False
  self.last_wire=0;self.ear_mirror=True;self.thumb=ThumbHold()
  self.cfg=dict(mirror=True,neck=True,gain=1.45,expression=5.,yawGain=3.,pitchGain=3.)
  self.reset()
 def reset(self):
  self.recovering=False;self.paw_ack={}
  self.marker=None;self.success_until=0.;self.auto_ticket=None;self.paws={};self.gesture_cal=False;self.link_hold=False
  self.station=Station()
  self.cal=Calibrate();self.mapper=Mapper();self.calibrating=False;self.progress=0;self.cal_hint=''
  self.trunk=ZERO[:2];self.neutral=None;self.samples=[]
  self.inside=[0.,0.];self.low=[0.,0.];self.turn=None;self.torso_samples=[];self.feedback=None;self.feedback_time=0
  self.arms=None;self.armtime=0;self.armzero=0;self.track=ArmTrack();self.armbias=[0.,0.];self.rest_samples=[];self.lastcal=0;self.torsotime=0
  self.body_only=False;self.blocked_since=None;self.auto_rest=0;self.auto=False
  self.head=[0,0];self.ears={};self.center=None;self.lastface=0;self.face=False;self.pose=HOME.copy()
 def disconnect_cue(self):
  if not self.alert_sent:
   self.alert_sent=True
   background(tracking_sound)
 def attention(self,reason):
  # One alert per live session, only if automatic following cannot resume.
  if self.cue_live and self.active and self.open and not self.stop and not self.park:
   self.cue_live=False
   self.interruption=reason
   self.disconnect_cue()
 def refresh_sources(self):
  try:
   devices=camera_inputs.inputs()
   with self.lock:self.sources={k:name for k,(_,name) in devices.items()}
  except (OSError,sp.SubprocessError):
   with self.lock:self.state='无法列出相机，请检查 FFmpeg'
  finally:
   with self.lock:self.refreshing=False
 def remember(self):
  if self.mode=='arms' and self.cal.base and not self.calibrating:
   self.profiles[(self.tab,self.view,self.waist)]=(CLOCK(),self.cal.base,self.neutral,self.armbias,self.station.anchor)
  self.profiles={k:v for k,v in self.profiles.items() if CLOCK()-v[0]<600}
 def restore(self):
  self.reset()
  profile=self.profiles.get((self.tab,self.view,self.waist))
  if self.mode=='arms' and profile and CLOCK()-profile[0]<600:
   _,self.cal.base,self.neutral,self.armbias,self.station.anchor=profile;self.progress=1
 def natural(self,f,angles,ts):
  if self.passive or self.stop or self.active or self.mode!='arms' or self.cal.base or (self.calibrating and not self.auto):return
  self.cal_hint=''
  if not f:self.cal_hint=self.state if self.state in ('请单人入镜','请靠近一点，让眼睛和嘴巴清晰入镜') else '请正对镜头'
  elif self.track.quality!=['full','full'] or not self.arms:self.cal_hint='请露出双肩、肘和手腕'
  elif abs(f['pitch'])>=17 or abs(f['yaw'])>=14:self.cal_hint='请正对镜头平视'
  elif self.waist and (not angles or abs(angles[0])>=.22 or abs(angles[1])>=.32):self.cal_hint='请摆正双肩'
  elif max(self.track.lift)>=.04 or max(self.low)>=.05 or not all(max(p,r)<.19 and e<.4 for p,r,e in self.arms):self.cal_hint='双臂自然下垂'
  if self.cal_hint:
   self.auto_rest=0
   if self.auto and ts-self.lastcal>.24:
    self.auto=False;self.calibrating=False;self.cal=Calibrate();self.progress=0;self.samples=[];self.rest_samples=[]
   return
  self.auto_rest=self.auto_rest or ts
  if ts-self.auto_rest>=.22:self.auto=True;self.calibrating=True
 def update_body(self,raw,angles,ts,lift=(None,None),inside=(None,None),low=(None,None)):
  if self.recovering and (ts-self.armtime>.14 or self.body_only):self.armzero=0
  observed=self.track.update(raw,ts,lift)
  if self.calibrating and observed and self.track.quality==['full','full']:
   if all(max(row[:2])<.21 and row[2]<.42 for row in observed):
    self.rest_samples=(self.rest_samples+[[row[2] for row in observed]])[-25:]
   else:self.rest_samples=[]
  self.arms=None if not observed else [
   (p,r,max(0.,e-bias)*.65/(.65-bias))
   for (p,r,e),bias in zip(observed,self.armbias)]
  for i,x in enumerate(inside):
   if x is not None and self.track.quality[i]=='full':
    self.inside[i]+=.41*(x-self.inside[i])
  for i,x in enumerate(low):
   if x is not None and self.track.quality[i]=='full':
    self.low[i]+=.40*(x-self.low[i])
    if self.low[i]<.012:self.low[i]=0.
  if raw and any(raw):self.armtime=ts
  if not angles or ts-self.torsotime>.18:self.torso_samples=[]
  self.torsotime=ts if angles else 0
  if self.arms and max(self.track.lift)<.04 and max(self.low)<.05 and max(max(row) for row in self.arms)<.26:
   if self.track.quality==['full','full']:self.armzero=self.armzero or ts
   elif self.recovering or min(self.track.wrist)<ts-.14:self.armzero=0
  else:self.armzero=0
  if self.cal.base and angles and self.waist and self.neutral:
   self.torso_samples=(self.torso_samples+[angles])[-3:]
   measured=tuple(map(median,zip(*self.torso_samples)))
   self.turn=tuple(a-b for a,b in zip(measured,self.neutral))
   aim=waist_target(measured,self.neutral,self.cfg['mirror'])
   self.trunk=tuple(.40*a+.60*b for a,b in zip(aim,self.trunk))
 def calibrate(self,f,angles,ts):
  self.cal_hint=''
  if self.mode=='arms':
   missing=f is None or (self.waist and (not angles or abs(angles[0])>.26 or abs(angles[1])>.36))
   if missing:
    if ts-self.lastcal>.24:self.samples=[];self.cal=Calibrate();self.progress=0
    self.cal_hint='请摆正双肩' if f else ('请单人入镜' if self.state=='请单人入镜' else '请正对镜头')
    return
   if self.lastcal and ts-self.lastcal>.24:self.cal=Calibrate();self.samples=[]
   self.lastcal=ts
  self.progress=self.cal.feed(f,ts,upper=self.mode=='arms')
  self.cal_hint=self.cal.hint
  if self.waist:
   self.samples=(self.samples+[angles])[-len(self.cal.buf):] if self.cal.buf else []
   if self.cal.base:self.neutral=tuple(map(median,zip(*self.samples)))
  if self.cal.base is not None:
   self.auto=False
   if len(self.rest_samples)>=8:
    self.armbias=[min(.25,median(side)) for side in zip(*self.rest_samples)]
   self.calibrating=False
 def valid(self):return self.face and CLOCK()-self.lastface<.30 and self.cal.base is not None
 def can_start(self):
  return self.valid() and (self.mode=='ears' or (self.arms is not None and self.track.quality==['full','full'] and self.armzero and CLOCK()-self.armzero>.35 and CLOCK()-self.armtime<.18))
 def detail(self):
  if not self.arms or (not self.high and not any(self.low)):return None
  result=[]
  for i,(p,r,e) in enumerate(self.arms):
   straight=clamp((.43-e)/.32)
   wide=straight*clamp((r-.32)/.28)*clamp((r-p-.04)/.32)*(1.-self.track.lift[i]*.78)
   tuck=clamp(self.low[i])*(1-self.track.lift[i]) if self.track.quality[i]=='full' else 0.
   result.append((clamp(self.inside[i]),wide,straight,tuck) if self.high else (0.,0.,0.,.72*tuck))
  return result[::-1] if self.cfg['mirror'] else result
 def arm_targets(self):
  return sculpt(ZERO[:2]+self.arm_base(),self.detail())[2:]
 def arm_base(self):
  return offsets(self.arms,self.cfg['mirror'],self.track.lift if self.high else (0.,0.)) if self.arms else ZERO[2:]
 def auto_target(self):
  # A camera calibration may finish before SSH. Never send an old start
  # request after an outage or while the board is still loading.
  if not self.cal.base or self.stop:return None
  if self.mode=='arms' and self.warm_status!='ready':return None
  if self.recovering and (not self.auto_enabled or not self.station.anchor or self.body_only or
                          CLOCK()-self.warm_seen>1.25 or CLOCK()-self.tick>.18):return None
  return self.auto_ticket
 def network_recovery(self,result,transport_lost=False):
  # Only a foreground, still-authorized camera session can recover. A fault
  # in the controller, an explicit disconnect or a stop is never a trigger.
  now=CLOCK()
  retryable=result in ('上肢中止 · 网络心跳中断','上肢中止 · 姿态数据持续延迟',
    '连接失败，请检查板端服务及 SSH','板端初始化超时，请检查网络及 SSH',
    '上肢启动中止 · 未收到控制权接管请求')
  if not (retryable or transport_lost):return
  if (self.mode!='arms' or self.stop or self.park or not self.open or not self.cam or
      not self.auto_enabled or self.passive or now-self.beat>.7 or not self.cal.base or
      not self.station.anchor or (GALLERY/'STOP').exists()):return
  self.recovering=True
  self.auto_ticket=secrets.token_hex(8)
  self.armzero=0
  self.warm_status='loading' if self.standby else 'offline'
  self.interruption=''
  self.remember()
 def current(self):
  quality=[('full' if self.tick-ts<.135 and q!='lost' else q) for q,ts in zip(self.track.quality,self.track.wrist)]
  return dict(warm=self.warm_status,interruption=self.interruption,displayQuality=quality,camera=self.cam,opened=self.open,worker=self.worker,line=self.state,active=self.active,robot=self.robot,
    source=self.source,sources=self.sources,refreshing=self.refreshing,cameraEpoch=self.camera_epoch,
    fps=round(self.fps),latency=self.latency,pose=self.pose,head=self.head,ack=self.ack,ears=self.ears,frame=self.frame,
    turn=self.turn if self.torsotime and CLOCK()-self.torsotime<.18 else None,
    feedback=self.feedback if self.active and CLOCK()-self.feedback_time<.27 else None,
    inside=self.inside,low=self.low,view=self.view,high=self.high,lift=self.track.lift,raised=self.track.raised,planes=self.track.planes,bodyOnly=self.body_only,auto=self.auto,joints=self.arm_targets(),mode=self.mode,waist=self.waist,trunk=self.trunk,arms=self.arms,quality=self.track.quality,armstate=self.armstate,ready=bool(self.can_start()),face=self.face,calibrating=self.calibrating,calibrated=self.cal.base is not None,
    thumb=round(self.thumb.progress*100),thumbOK=bool(self.gesture_cal and CLOCK()<self.success_until),
    thumbPoint=self.marker if self.thumb.side or (self.gesture_cal and CLOCK()<self.success_until) else None,paws=self.paws,linkHold=self.link_hold or bool(self.active and self.cue_live and CLOCK()-self.last_wire>.28),gestureCal=self.gesture_cal,
    progress=round(self.progress*100),calHint=self.cal_hint,pawAck=self.paw_ack if self.active else {},cfg=self.cfg,recovering=bool(self.recovering and self.auto_ticket),autoPending=bool(self.auto_ticket),autoTicket=self.auto_target())
 def begin_follow(self):
  self.recovering=False
  self.auto_ticket=None
  if self.active or self.calibrating or not self.open or not self.can_start() or CLOCK()-self.beat>.7:raise ValueError('请正对镜头完成校准')
  if (GALLERY/'STOP').exists():raise ValueError('实拍站仍有停止标记，请检查现场')
  self.thumb.cancel();self.link_hold=False;self.warm_status=''
  self.interruption='';self.cue_live=False;self.alert_sent=False
  self.stop=False;self.park=False;self.ack={};self.paw_ack={};self.armstate="";self.active=True;self.robot='连接中';background(self.follow)
 def issue(self,tab,what,data=None,auto_live=False):
  with self.lock:
   if what=='stop':
    self.thumb.cancel();self.auto_ticket=None
    if self.gesture_cal or self.auto:
     self.auto=False;self.auto_rest=0;self.gesture_cal=False;self.calibrating=False;self.progress=0;self.cal=Calibrate()
    self.stop=True
    if self.active:self.robot='停止中'
    return self.current()
   if not tab or len(tab)>80:raise ValueError('无效会话')
   if self.tab!=tab and (self.open or self.active or self.worker):
    raise ValueError('另一个窗口正在使用动捕，请先在原窗口关相机')
   if self.tab!=tab:
    if self.mode=='arms':self.cfg['mirror']=False
    if self.source!=camera_inputs.DEFAULT:
     self.source=camera_inputs.DEFAULT;self.profiles.clear();self.reset()
   self.tab=tab
   if what in ('cal','mode','view','waist','start','preview','close','hide'):self.interruption=''
   if what=='beat':
    self.auto_enabled=bool(auto_live)
    now=CLOCK()
    if self.auto_ticket and (now-self.beat>.7 or not self.open or self.active):
     self.auto_ticket=None
    fresh=now-self.beat<=.7
    self.beat=now
    if self.mode=='ears' and self.thumb.ready and fresh and self.cam and self.open and not self.active and self.face and now-self.thumb.seen<.15:
     anchor=self.station.anchor or self.center
     marker=self.marker
     self.issue(tab,'cal',auto_live=auto_live)
     self.station.anchor=anchor
     self.gesture_cal=True;self.marker=marker;self.success_until=now+.86
   elif what=='cancelAuto':self.thumb.cancel();self.auto_ticket=None
   elif what=='enableAuto':
    if self.mode=='arms' and self.open and not self.active and not self.stop:
     self.passive=False
     if not self.cal.base:self.auto_ticket=secrets.token_hex(8)
   elif what=='refreshSources':
    if not self.refreshing:
     self.refreshing=True;background(self.refresh_sources)
   elif what=='source':
    if self.active:raise ValueError('请先回正并断开，再切换相机')
    if not isinstance(data,str) or data not in self.sources:raise ValueError('相机已离线，请刷新列表')
    if data!=self.source:
     # Never carry a body lock, calibration or recovery ticket across lenses.
     self.source=data;self.camera_epoch+=1;self.profiles.clear();self.reset()
     self.cam=False;self.jpeg=None;self.fps=0;self.latency=0;self.thumb=ThumbHold()
     self.interruption='';self.robot='未连接';self.ack={};self.armstate=''
     self.state='正在切换相机' if self.open else '相机已选择'
     if self.open and not self.stop and self.mode=='arms' and auto_live is True:
      self.passive=False;self.auto_ticket=secrets.token_hex(8)
   elif what=='view':
    if self.active or (self.calibrating and not self.auto) or data not in ('wide','balanced','square'):raise ValueError('请先断开实机或结束校准')
    if data!=self.view:
     pending=None if self.recovering else self.auto_ticket
     self.remember();self.view=data;self.camera_epoch+=1;self.restore();self.cam=False;self.jpeg=None
     if self.mode=='arms' and not self.cal.base:self.auto_ticket=pending
   elif what=='high':
    if self.active or self.mode!='arms' or type(data)!=bool:raise ValueError('请先断开实机，再选择举手范围')
    self.high=data
   elif what in ('start','preview'):
    if not self.worker:
     self.passive=what=='preview' and not auto_live;self.stop=False;self.auto_enabled=False
     self.beat=CLOCK();self.thumb=ThumbHold();self.restore()
     if not self.passive and auto_live is True and self.mode=='arms' and not self.cal.base:self.auto_ticket=secrets.token_hex(8)
     self.open=True;self.worker=True;self.state='正在载入人脸和手部模型';background(self.camera)
   elif what in ('close','hide'):
    self.auto_ticket=None
    self.remember()
    self.open=False;self.stop=True;self.jpeg=None
   elif what=='cal':
    if self.active or not self.cam:raise ValueError('请先开相机并断开实机')
    self.stop=False;self.thumb.cancel();self.robot='未连接';self.armstate=''
    self.profiles.pop((tab,self.view,self.waist),None);self.reset();self.calibrating=True
    if auto_live is True:self.auto_ticket=secrets.token_hex(8)
   elif what=='waist':
    if self.active or self.mode!='arms' or type(data)!=bool:raise ValueError('请在断开后选择上肢模式')
    if self.waist!=data:
     pending=None if self.recovering else self.auto_ticket
     self.remember();self.waist=data;self.restore()
     if not self.cal.base:self.auto_ticket=pending
   elif what=='mode':
    if self.active:raise ValueError('请先回正并断开')
    if data not in ('ears','arms'):raise ValueError('未知动捕模式')
    if data!=self.mode:
     self.remember()
     if self.mode=='ears':self.ear_mirror=self.cfg['mirror']
     self.mode=data
     # Pose and Q1 both order anatomical left first. Only swap on request.
     self.cfg['mirror']=False if data=='arms' else self.ear_mirror
     self.thumb=ThumbHold();self.high=self.waist=data=='arms';self.restore();self.armstate=''
     if not self.stop and auto_live is True and data=='arms' and self.open and not self.cal.base:
      self.passive=False;self.auto_ticket=secrets.token_hex(8)
   elif what=='neckGain':
    axis=data['axis'];value=data['value']
    if axis not in ('yawGain','pitchGain') or type(value) not in (int,float) or not .5<=value<=3:
     raise ValueError('头颈灵敏度范围为 0.5 到 3.0')
    self.cfg[axis]=value
   elif what=='settings':
    if self.active:raise ValueError('请暂停跟随后再调节')
    if self.cfg['mirror']!=bool(data['mirror']):self.trunk=tuple(-v for v in self.trunk)
    self.cfg.update(mirror=bool(data['mirror']),neck=bool(data['neck']),gain=max(.55,min(1.45,float(data['gain']))),expression=max(1.,min(5.,float(data.get('expression',5.)))))
    self.mapper=Mapper()
   elif what=='live':
    # Both clicks use this same action. A delayed automatic click must not
    # override Stop or start a different calibration.
    if data is not None and data!=self.auto_target():
     raise ValueError('本轮自动启动已取消')
    if data is not None and not self.can_start():
     # A wrist may leave the frame between rendering and the click.
     self.armzero=0;self.auto_ticket=secrets.token_hex(8)
     return self.current()
    self.begin_follow()
    print('跟随启动',self.mode,'校准后自动点击' if data else '手动点击',flush=True)
   elif what=='park':self.auto_ticket=None;self.park=True
   else:raise ValueError('未知操作')
   return self.current()
 def camera(self):
  camera=tracker=lease=session=None
  msg='相机已关闭'
  try:
   GALLERY.mkdir(exist_ok=True)
   session=(GALLERY/'.session.lock').open('a')
   try:fcntl.flock(session,fcntl.LOCK_SH|fcntl.LOCK_NB)
   except BlockingIOError:raise RuntimeError('双机实拍中，等拍摄结束后再打开相机')
   lease=(GALLERY/'.head.lock').open('a')
   try:fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:raise RuntimeError('实拍站正在使用机位，等当前拍摄结束后再打开')
   from vision import Tracker,Camera,cv2
   tracker=Tracker()
   if not self.open or CLOCK()-self.beat>1.5:return
   epoch=-1;mode="ears"
   while self.open and CLOCK()-self.beat<1.45:
    if epoch!=self.camera_epoch:
     with self.lock:epoch,view,source=self.camera_epoch,self.view,self.source
     if camera:
      camera.close();camera=None
      tracker.close();tracker=Tracker();mode="ears"
     try:
      if source==camera_inputs.DEFAULT:camera=Camera() if view=='wide' else Camera(view)
      else:camera=Camera(view,source)
     except RuntimeError:
      if epoch!=self.camera_epoch:continue
      raise
     previous=0;lastKey=None;frozen=0;count=0;start=CLOCK()
    if mode!=self.mode:
     # Both modes share the MediaPipe video clock. Don't feed the same frame twice.
     mode=self.mode;tracker.configure(mode=='arms')
    try:ts,im=camera.get(previous,1.05 if previous else 6)
    except RuntimeError:
     if epoch!=self.camera_epoch:continue
     raise
    if epoch!=self.camera_epoch:continue
    if int(ts*1000)<=int(previous*1000):previous=max(ts,previous);continue
    if previous and ts-previous>.40:
     if mode!='arms':raise RuntimeError('相机中断，已停止')
     with self.lock:
      self.auto_ticket=None
      if self.active:self.stop=True
      self.armzero=0;self.track=ArmTrack();self.arms=None
      self.face=False;self.mapper=Mapper()
    previous=ts
    key=im[::24,::24,0].tobytes()
    frozen=frozen+1 if lastKey==key else 0;lastKey=key
    if frozen>10:raise RuntimeError('相机画面冻结')
    tracker.anchor=self.station.anchor
    f,ears,line,center=tracker.detect(im,ts)
    if mode!=self.mode or epoch!=self.camera_epoch:continue
    arms=tracker.arms if mode=='arms' else None
    angles=tracker.torso if arms else None
    if CLOCK()-ts>.33:
     if mode=='arms':continue
     raise RuntimeError('相机处理过慢')
    count+=1
    with self.lock:
     if not self.open:break
     if mode!=self.mode or epoch!=self.camera_epoch:continue
     self.tick=ts;self.cam=True;self.latency=round((CLOCK()-ts)*1000,1)
     if ts-start>.7:self.fps=count/(ts-start);start=ts;count=0
     self.state=line;self.ears=ears
     locked=self.station.anchor is not None
     unsafe=False
     if locked and not self.station.accept(center if f else None,ts):
      unsafe=True
      self.state='保持动作 · 回到校准位置自动续跟'
      self.ears={};f=None
     if mode=='ears':
      self.thumb.step(getattr(tracker,'thumb',None) if f else None,center if f else None,ts,
                      not self.active and not self.calibrating)
      point=getattr(tracker,'markers',{}).get(self.thumb.side)
      if point:
       h,w=im.shape[:2]
       self.marker=(point[0]/w,point[1]/h,w/h)
     self.paws=getattr(tracker,'paws',{}) if mode=='arms' and f else {}
     if mode=='arms':
      self.body_only=bool(not f and not unsafe and self.blocked_since is None and
                          getattr(tracker,'body_only',False) and arms and ts-self.lastface<=1.25)
      if self.body_only:self.state='脸部遮挡 · 头部保持，双臂跟随可见关节'
      self.update_body(arms if f or self.body_only else None,angles if f else None,ts,getattr(tracker,'lift',(None,None)),getattr(tracker,'inside',(None,None)),getattr(tracker,'low',(None,None)))
      self.natural(f,angles,ts)
     if self.calibrating and (not self.auto or self.auto_rest):
      waiting=self.gesture_cal and ts-self.thumb.seen<.20
      if waiting:
       self.cal=Calibrate();self.progress=0;self.samples=[]
      else:self.calibrate(f,angles,ts)
      if self.cal.base:self.gesture_cal=False
     if self.cal.base and not locked and f and center:
      self.station.anchor=center
     if mode=='arms' and self.cal.base:self.cal.refine_lips(f,ts)
     if f is None:
      self.face=False
     else:
      self.face=True;self.center=center;self.lastface=ts
      if self.cal.base is not None:
       folds=arm_ears(self.arms) if mode=='arms' else None
       self.head=[round(f[k]-self.cal.base[k],1) for k in ('yaw','pitch')]
       self.pose=self.mapper.target(f,self.cal.base,ears,ts,arm_folds=folds,**self.cfg)
     draw=(tuple(self.track.quality),tuple(self.track.planes))
    if mode=='arms' and hasattr(tracker,'draw_arms'):tracker.draw_arms(im,ts,*draw)
    # Publish control state before JPEG encoding. Preview has its own sequence.
    ok,pic=cv2.imencode('.jpg',cv2.flip(im,1),[cv2.IMWRITE_JPEG_QUALITY,78])
    if not ok:raise RuntimeError('相机处理过慢')
    with self.newframe:
     if self.open and epoch==self.camera_epoch and mode==self.mode:
      self.jpeg=pic.tobytes();self.frame+=1;self.newframe.notify_all()
  except Exception as e:
   msg=str(e)[:120];print('相机提示',msg,flush=True)
  finally:
   with self.lock:
    if msg!='相机已关闭' and self.mode!='arms':self.attention('相机中断，请重开预览并校准自然位。')
    self.remember()
    if self.open and self.mode=='arms' and self.cal.base and msg!='相机已关闭':
     msg+='。十分钟内重开可沿用校准'
    self.open=False;self.stop=True;self.cam=False;self.jpeg=None;self.state=msg;self.reset()
   try:
    if camera:camera.close()
    if tracker:tracker.close()
   finally:
    while self.active:time.sleep(.06)
    if lease:lease.close()
    if session:session.close()
    self.worker=False
 def desire(self):
  now=CLOCK()
  if self.stop or not self.open or now-self.beat>.85 or now-self.tick>.38 or (GALLERY/'STOP').exists():return 'stop'
  if self.park or (self.mode!='arms' and not self.station.anchor and now-self.lastface>.30) or not self.cal.base:
   if not self.cal.base:self.attention('跟踪中断，请重新校准自然位。')
   elif self.mode!='arms' and not self.station.anchor and now-self.lastface>.30:self.attention('跟踪暂停，请重新入镜，确认自然位后再开始。')
   self.park=True
   return 'park'
  if self.mode=='arms':
   # Keep issuing fresh heartbeats. Never send an unseen joint towards rest.
   mask=0 if self.torsotime and now-self.torsotime<.18 else 4
   if not self.face or now-self.lastface>.18:mask=12 if self.body_only and now-self.lastface<1.25 else 15
   for i in range(2):
    src=1-i if self.cfg['mirror'] else i
    quality=self.track.quality[src]
    if quality=='elbow' and not self.high and not self.low[src] and now-self.armtime<=.18:
     mask|=16<<i
    elif quality!='full' or now-self.armtime>.18:mask|=1<<i
   paws={}
   if self.face and now-self.lastface<.15 and self.cue_live:
    for i,k in enumerate('IK'):
     side='rl'[i] if self.cfg['mirror'] else 'lr'[i]
     if side in self.paws and not mask & (17<<i):paws[k]=self.paws[side]
   return dict(head=self.pose,arms=self.trunk+self.arm_base(),hold=mask,detail=self.detail(),paws=paws)
  if self.station.anchor and (not self.face or now-self.lastface>.18):
   return 'hold'
  return self.pose
 def follow(self):
  cue=None;phase=None;timed_out=False
  p=None;started=False;confirmed=False;result='连接失败，请检查板端服务及 SSH'
  try:
   if self.mode=='arms':
    with self.lock:
     p,self.standby=self.standby,None
     self.retry_at=0.;self.retry_delay=1.
    if p is not None:
     try:
      if p.poll() is not None:raise BrokenPipeError()
      p.stdin.write('START\n');p.stdin.flush()
     except (BrokenPipeError,OSError):
      self.discard(p);p=None
    if p is None:p=controller(True)
   else:p=controller()
   buf=b''
   while True:
    wait=22 if not started else 14 if phase=='ready' else 3.5 if phase=='starting' else 2.5
    if not select.select([p.stdout],[],[],wait)[0]:
     timed_out=True
     break
    chunk=os.read(p.stdout.fileno(),65536)
    if not chunk:break
    buf+=chunk
    lines=buf.split(b'\n');buf=lines.pop()
    if not lines:continue
    line=next((v.decode() for v in reversed(lines) if v.startswith((b'POSE ',b'STOP'))),'')
    if line.startswith('STOP'):
     if ' ARM ' in line:self.armstate=line.split(' ARM ',1)[1].strip()[:90]
     confirmed='!STOP' in line
     continue
    if not line.startswith('POSE '):continue
    phase,angles,*extra=json.loads(line[5:]);started=True
    if extra:self.armstate=extra[0]
    with self.lock:
     self.last_wire=CLOCK();self.link_hold=len(extra)>4 and extra[4] is True
     if len(extra)>2 and isinstance(extra[2],dict):self.paw_ack=extra[2]
     if len(extra)>3 and extra[3] is not None:
      self.feedback=extra[3];self.feedback_time=CLOCK()
     self.ack=angles;self.robot={'ready':'检查控制权','starting':'正在接管','home':'正在回正','live':'实机跟随','returning':'回正后断开'}[phase]
     target=self.desire()
     if phase=='live' and self.mode=='arms' and self.armstate!='上肢跟随':
      self.robot=self.armstate or '上肢准备中'
     if isinstance(target,dict) and not self.cue_live:
      if phase=='live' and self.robot=='实机跟随' and self.face:
       if cue is None:cue=background(ready_sound)
       if cue.is_alive():self.robot='回正完成 · 就绪提示音'
       else:self.cue_live=True
      elif phase=='live' and not self.face:self.robot='等待正脸入镜'
      # Continue heartbeats and the upper handshake, but never queue a
      # performer's pre-cue pose for execution on the first live frame.
      if not self.cue_live:
       target=dict(head=HOME,arms=ZERO,hold=target['hold']) if self.mode=='arms' else HOME
    if len(extra)>=2:target=[extra[1],target]
    p.stdin.write(json.dumps(target,separators=(',',':'))+'\n');p.stdin.flush()
  except Exception as exc:print('连接中断',str(exc)[:100],flush=True)
  finally:
   if p:
    try:p.stdin.close()
    except OSError:pass
    try:p.wait(timeout=5)
    except sp.TimeoutExpired:p.terminate()
   if confirmed:result='已回正并断开' if self.park and not self.stop and self.ack==HOME else '已停止并断开'
   elif started and self.ack:result='停止回执缺失，请现场检查'
   if self.mode=='ears' and self.armstate.startswith('跟随中止'):result=self.armstate
   if self.mode=='arms' and (not confirmed or self.armstate!='上肢已退出'):
    if '中止' in self.armstate or '未确认' in self.armstate:result=self.armstate
    elif self.stop and phase in (None,'ready'):result='已取消启动'
    elif phase is None and timed_out:result='板端初始化超时，请检查网络及 SSH'
    elif phase=='ready':result='上肢启动中止 · 未收到控制权接管请求'
    elif not confirmed and started:result='上肢退出未确认，请现场检查 · '+self.robot
    elif confirmed and not self.armstate:result='已停止 · 双臂尚未接管'
    elif confirmed:result='上肢退出未确认，请检查机器人模式'
   print('跟随退出',self.mode,phase,result,flush=True)
   with self.lock:
    self.thumb.cancel();self.link_hold=False;self.cue_live=False;self.active=False;self.robot=result;self.ack={};self.feedback=None
    lost=bool(p and p.returncode==255 and not confirmed and phase in ('live','home','starting')
              and not any(t in self.armstate for t in ('中止','未确认','退出')))
    self.network_recovery(result,lost)
    self.disconnect_cue()
 @staticmethod
 def discard(p):
  try:
   p.stdin.close()
   p.wait(timeout=2)
  except (sp.TimeoutExpired,OSError):
   if p.poll() is None:p.terminate()
  finally:p.stdout.close()
 def warm_preview(self):
  now=CLOCK()
  wanted=(self.open and self.mode=='arms' and self.auto_enabled and
          now-self.beat<.7 and not self.stop)
  # A second SSH session is read-only. It cannot acquire the actuator
  # interface until a later, separately authorized start.
  if self.active and not self.cue_live:return
  if not wanted:self.warm_status=''
  if self.standby and (not wanted or self.standby.poll() is not None or
                       now-max(self.warm_seen,self.warm_at)>25):
   if wanted:
    self.warm_status='offline';self.retry_at=now+self.retry_delay
    self.retry_delay=min(6.,self.retry_delay*2)
   old,self.standby=self.standby,None
   background(lambda:self.discard(old))
  if self.standby:
   pipe=self.standby.stdout
   try:
    if select.select([pipe],[],[],0)[0]:
     lines=(self.warm_buf+os.read(pipe.fileno(),512)).split(b'\n')
     self.warm_buf=lines.pop()[-64:]
     for line in lines:
      if line not in (b'SDK_READY',b'SDK_MODE',b'SDK_REST',b'SDK_SETTLING',b'SDK_FEEDBACK'):continue
      status=line[4:].decode().lower()
      if status=='ready' and self.warm_status!='ready' and not self.active:
       # New board confirmation requires a fresh rest period on camera.
       if self.auto_ticket and self.cal.base:self.armzero=0
       if any(t in self.robot for t in ('请让小熊站稳','没有处于站立自然位','当前模式不允许','上肢仍在运动')):
        self.robot='未连接';self.armstate=''
      self.warm_status=status;self.warm_seen=now;self.retry_delay=1.
    if self.warm_status!='loading' and now-self.warm_seen>2:self.warm_status='feedback'
   except (OSError,ValueError,TypeError):pass
  if wanted and self.standby is None and now>=self.retry_at:
   self.warm_at=now
   try:
    self.standby=controller(True,standby=True)
    self.warm_status='loading';self.warm_buf=b''
   except (OSError,ValueError):
    self.warm_status='offline';self.retry_at=now+self.retry_delay
    self.retry_delay=min(6.,self.retry_delay*2)
 def watch(self):
  while True:
   with self.lock:
    self.warm_preview()
    if self.open and CLOCK()-self.beat>1.4:self.auto_ticket=None;self.stop=True;self.open=False
   time.sleep(.1)

studio=Studio()
class UI(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def reply(self,b,mime='application/json',status=200):
  self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store')
  self.send_header('X-Frame-Options','DENY');self.send_header('Cross-Origin-Resource-Policy','same-origin')
  if mime=='image/jpeg':self.send_header('X-Frame',str(self.preview_seq))
  self.send_header('Content-Length',str(len(b)));self.end_headers()
  try:self.wfile.write(b)
  except OSError:pass
 def trusted_host(self):
  return self.headers.get('Host') in (self.server.addr,'localhost:'+str(self.server.server_port))
 def do_GET(self):
  if not self.trusted_host():return self.send_error(403)
  if self.path=='/health':return self.reply(b'mmq-mirror-1','text/plain')
  if self.path.split('?')[0]=='/':return self.reply((HERE/'ui.html').read_text().replace('__KEY__',TOKEN).encode(),'text/html; charset=utf-8')
  if self.path.split('?')[0]=='/frame' and self.headers.get('X-Studio')==TOKEN:
   query=self.path.partition('?after=')[2]
   with studio.newframe:
    if query==str(studio.frame) and studio.cam:studio.newframe.wait(.09)
    pic,seq=studio.jpeg,studio.frame
   self.preview_seq=seq
   if str(seq)==query:pic=None
   return self.reply(pic or b'','image/jpeg',200 if pic else 204)
  return self.send_error(404)
 def do_POST(self):
  if self.path!='/act' or not self.trusted_host():return self.send_error(403)
  origin=self.headers.get('Origin')
  root='http://'+self.headers['Host']
  # Local Chrome can rewrite Origin. Require both browser-set same-origin
  # metadata and an exact local page referrer in that case, plus the key below.
  site=self.headers.get('Sec-Fetch-Site')
  local=site=='same-origin' and self.headers.get('Referer','').partition('?')[0]==root+'/'
  if site not in (None,'same-origin') or (origin!=root and not local):
   return self.reply(b'{"error":"origin"}',status=403)
  if self.headers.get('X-Studio')!=TOKEN:
   return self.reply(b'{"error":"session"}',status=401)
  try:
   n=int(self.headers.get('Content-Length',0))
   if not 1<=n<=1000:raise ValueError('请求过长')
   data=json.loads(self.rfile.read(n));state=studio.issue(data['tab'],data['op'],data.get('data'),data.get('autoLive',False))
   self.reply(json.dumps(state).encode())
  except Exception as exc:self.reply(json.dumps({'error':str(exc)}).encode(),status=409)
def serve():
 studio.refresh_sources()
 if "--upper" in sys.argv or "--fixed" in sys.argv:studio.issue("startup","mode","arms")
 server=ThreadingHTTPServer(('127.0.0.1',61311 if '--fixed' in sys.argv else 0),UI);server.addr='127.0.0.1:'+str(server.server_port)
 url='http://'+server.addr+'/'
 print(url,flush=True);background(studio.watch)
 if '--no-open' not in sys.argv:webbrowser.open(url)
 def exit_server(*_):raise KeyboardInterrupt()
 signal.signal(signal.SIGTERM,exit_server)
 try:server.serve_forever(.15)
 except KeyboardInterrupt:pass
 finally:
  with studio.lock:
   studio.open=False;studio.stop=True;studio.warm_preview()
  for _ in range(60):
   if not studio.worker:break
   time.sleep(.1)
  server.server_close()
if __name__=='__main__':serve()
