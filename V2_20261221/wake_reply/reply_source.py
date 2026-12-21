"""Receive Q1 reply events in a separate ROS context. No publisher or motor access."""
import os, time, struct, re, math, subprocess
from array import array

def status(data):
 # Q1 TtsStatus raw frame as used by custom/mouth_talk. Never decode the request ID.
 if len(data)<22 or data[:2] not in (b'\0\1',b'\0\0'):return None
 n=struct.unpack_from('<I' if data[1] else '>I',data,16)[0]
 if not 1<=n<=1024 or 20+n>=len(data) or data[19+n]!=0:return None
 return data[20+n]

def tone(text):
 if re.search('[？?]|为什么|怎么|哪[里个]|吗[。！]?$|呢$',text):return 'ask'
 if re.search('哈哈|开心|太好|喜欢|棒|恭喜|[！!]',text):return 'joy'
 if re.search('抱歉|对不起|难过|伤心|别怕|遗憾|别担心',text):return 'soft'
 return 'tell'

def caption(raw):
 # Optional hint only. Ignore IDs, opaque data and non-string fields.
 strings=[]
 if len(raw)>65536 or raw[:2] not in (b'\0\1',b'\0\0'):return ''
 fmt='<I' if raw[1] else '>I'
 for k in range(4,len(raw)-4,4):
  n=struct.unpack_from(fmt,raw,k)[0]
  if not 3<=n<=2048 or k+4+n>len(raw) or raw[k+3+n]!=0:continue
  try:text=raw[k+4:k+3+n].decode()
  except UnicodeError:continue
  if text.isprintable() and re.search('[一-鿿]',text):strings.append(text)
 return max(strings,key=len,default='')

def listen(event,stop):
 import rclpy
 from rclpy.qos import QoSProfile,ReliabilityPolicy,DurabilityPolicy
 from aimdk_msgs.msg import TtsStatus,TtsResult
 from rclpy.signals import SignalHandlerOptions
 rclpy.init(args=[],signal_handler_options=SignalHandlerOptions.NO)
 node=rclpy.create_node('mmq_reply_'+str(os.getpid()))
 qos=QoSProfile(depth=8,reliability=ReliabilityPolicy.BEST_EFFORT,durability=DurabilityPolicy.VOLATILE)
 def on_state(raw):
  v=status(raw)
  if v is not None:event('state',v)
 def on_reply(raw):
  event('result')
  text=caption(raw)
  if text:event('text',tone(text),min(len(text),100))
 node.create_subscription(TtsStatus,'/interaction/tts_status',on_state,qos,raw=True)
 node.create_subscription(TtsResult,'/aima/agent/tts_result',on_reply,qos,raw=True)
 monitors={}
 def remove(role):
  proc=monitors.pop(role)
  if proc.poll() is None:
   proc.terminate()
   try:proc.wait(.4)
   except subprocess.TimeoutExpired:proc.kill();proc.wait()
  proc.stdout.close()
 def open_monitor(role):
  # Dialogue and SDK playback appear on different sinks. Pin the monitor
  # explicitly, never fall back to a microphone or the default recording device.
  proc=subprocess.Popen(['parec','--server=tcp:10.1.1.100:4713',
    '--device=input.loopback.sink.role.'+role.lower()+'.monitor',
    '--property=media.role='+role,'--raw','--rate=16000','--channels=1',
    '--format=s16le','--latency-msec=40','--process-time-msec=20','-n','MMQ-'+role],
    stdout=subprocess.PIPE,stdin=subprocess.DEVNULL)
  os.set_blocking(proc.stdout.fileno(),False)
  monitors[role]=proc
 try:
  event('ready')
  deadline=retry=0
  while rclpy.ok() and not stop.is_set():
   rclpy.spin_once(node,timeout_sec=.018)
   now=time.monotonic()
   if now>=retry:
    for role in ('Communication','Music'):
     if role in monitors and monitors[role].poll() is not None:remove(role)
     if role not in monitors:
      try:open_monitor(role)
      except OSError:pass
    retry=now+6
   if now>=deadline:
    event('online',node.count_publishers('/interaction/tts_status'),node.count_publishers('/aima/agent/tts_result'),sum(p.poll() is None for p in monitors.values()))
    deadline=now+1
   peak=0
   for audio in monitors.values():
    try:b=os.read(audio.stdout.fileno(),8192)
    except BlockingIOError:continue
    if len(b)>1:
     samples=array('h',b[:len(b)//2*2])
     peak=max(peak,int(math.sqrt(sum(x*x for x in samples)/len(samples))))
   if peak>95:event('level',peak)
 finally:
  for role in list(monitors):remove(role)
  node.destroy_node();rclpy.shutdown()

if __name__=='__main__':
 import threading
 stop=threading.Event()
 threading.Timer(7,stop.set).start()
 def report(*fields):
  if fields[0] in ('online','ready'):print(*fields,flush=True)
 listen(report,stop)
