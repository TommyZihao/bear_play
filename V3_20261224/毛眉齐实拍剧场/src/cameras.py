import os,sys,subprocess as sp,re,threading,collections,time,json,shlex,signal
from pathlib import Path
from time import monotonic as now
out=Path(os.environ['REAL'])
cam={'USB':('1080P USB Camera','1280x720','crop=610:610:365:5'),'Mac':('FaceTime高清相机','1552x1552','crop=952:952:294:103')}
def read(pipe,q):
 buf=b''
 while True:
  b=os.read(pipe.stdout.fileno(),131072)
  if not b: return
  buf+=b
  while b'\xff\xd9' in buf:
   im,buf=buf.split(b'\xff\xd9',1)
   if im.startswith(b'\xff\xd8') and len(im)>5000:q.append((now(),im+b'\xff\xd9'))
class Cameras:
 def __init__(self):
  self.q={k:collections.deque(maxlen=360) for k in cam}
  self.procs=[]
 def __enter__(self):
  dev=sp.run(['ffmpeg','-hide_banner','-list_devices','true','-f','avfoundation','-i',''],stderr=sp.PIPE,text=True).stderr
  try:
   for key,(device,size,crop) in cam.items():
    n=re.search(r'\[(\d+)\] '+re.escape(device),dev).group(1)
    cmd=f'ffmpeg -nostdin -v error -f avfoundation -framerate 30 -video_size {size} -pixel_format uyvy422 -i {n}:none -an -vf fps=15,{crop},scale=540:540:flags=area -threads 2 -q:v 3 -c:v mjpeg -f image2pipe pipe:1'
    ff=sp.Popen(cmd.split(),stdout=sp.PIPE,bufsize=0)
    self.procs.append(ff)
    threading.Thread(target=read,args=(ff,self.q[key]),daemon=True).start()
   for i in range(140):
    if min(map(len,self.q.values()))>15:break
    time.sleep(.06)
   self.check()
   return self
  except:self.__exit__();raise
 def check(self):
  for k,q in self.q.items():
   if not q or now()-q[-1][0]>.55:raise RuntimeError(k+' camera stale')
   if len(q)>9 and len(set(b for t,b in list(q)[-9:]))<2:raise RuntimeError(k+' camera stuck')
 def __exit__(self,*_):
  for f in self.procs:f.terminate()
  for f in self.procs:
   try:f.wait(2)
   except: f.kill();f.wait()
 def write(self):
  for k,q in self.q.items():Path(k+'.jpg').write_bytes(q[-1][1])
if __name__=='__main__':
 with Cameras() as c:
  c.write()
  for k,q in c.q.items():print(k,len(q),q[-1][0]-q[0][0],len(q[-1][1]))
