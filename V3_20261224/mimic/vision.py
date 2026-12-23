from gestures import identify,PawGestures
from exhibit import select_person,corrected_span
from math import degrees,atan2
from concurrent.futures import ThreadPoolExecutor
from arms import torso
from tracking import BodyLock,wrist_lift,inward_reach,low_reach,ARM_COLORS
from types import SimpleNamespace
import cv2,mediapipe as mp,numpy as np,time,threading,re,subprocess as sp
from camera_inputs import DEFAULT,resolve
from mediapipe.tasks.python import vision as v
from mediapipe.tasks.python import BaseOptions
from pathlib import Path
from reject import score
from motion import signals,dist,Ears
cv2.setNumThreads(1)
ROOT=Path(__file__).resolve().parent
def options(key):return BaseOptions(model_asset_path=str(ROOT/'models'/(key+'.task')))
class Tracker:
 def __init__(self):
  self.face=v.FaceLandmarker.create_from_options(v.FaceLandmarkerOptions(base_options=options('face'),running_mode=v.RunningMode.VIDEO,num_faces=2,output_face_blendshapes=True,output_facial_transformation_matrixes=True,min_face_detection_confidence=.56,min_tracking_confidence=.55))
  opts=dict(running_mode=v.RunningMode.VIDEO,num_hands=2,min_hand_detection_confidence=.40,
            min_hand_presence_confidence=.42,min_tracking_confidence=.42)
  if (ROOT/'models/gesture.task').is_file():
   self.hand=v.GestureRecognizer.create_from_options(v.GestureRecognizerOptions(base_options=options('gesture'),**opts))
   self.detect_hands=self.hand.recognize_for_video
  else:
   self.hand=v.HandLandmarker.create_from_options(v.HandLandmarkerOptions(base_options=options('hand'),**opts))
   self.detect_hands=self.hand.detect_for_video
  self.ear=Ears();self.pose=None;self.arms=None
  self.pool=ThreadPoolExecutor(max_workers=3)
  self.detail=None;self.last_box=None
 def configure(self,upper):
  self.ear=Ears();self.arms=None;self.last_box=None
  self.lock=BodyLock();self.lines=[None,None];self.paw_filter=PawGestures()
  if upper and self.pose is None:
   self.pose=mp.solutions.pose.Pose(model_complexity=1,smooth_landmarks=False,min_detection_confidence=.52,min_tracking_confidence=.48)
  elif not upper and self.pose:
   self.pose.close();self.pose=None
 def close(self):
  self.pool.shutdown(wait=True)
  self.face.close();self.hand.close()
  if self.detail:self.detail.close()
  if self.pose:self.pose.close()
 def local_face(self,rgb,box):
  x,y,size,_=box
  if self.detail is None:
   self.detail=v.FaceLandmarker.create_from_options(v.FaceLandmarkerOptions(base_options=options('face'),num_faces=2,output_face_blendshapes=True,output_facial_transformation_matrixes=True,min_face_detection_confidence=.5))
  crop=mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(rgb[y:y+size,x:x+size]))
  return self.detail.detect(crop)
 def detect(self,im,t):
  h,w=im.shape[:2]
  rgb=cv2.cvtColor(im,cv2.COLOR_BGR2RGB)
  img=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
  self.thumb=None;self.paws={};self.markers={}
  self.body_only=False;self.coords=None
  self.arms=None;self.torso=None;self.lift=[None,None];self.inside=[None,None];self.low=[None,None];self.wrists={}
  pose_task=self.pool.submit(self.pose.process,rgb) if self.pose else None
  aux=self.pool.submit(self.detect_hands,img,int(t*1000))
  roi=self.pool.submit(self.local_face,rgb,self.last_box) if self.last_box else None
  face=self.face.detect_for_video(img,int(t*1000))
  body=pose_task.result() if pose_task else None
  # Retry a small face around the pose nose, retaining the full-view multi-face check.
  box=(0,0,w,h)
  extra=roi.result() if roi else None
  previous=self.last_box;self.last_box=None
  if not face.face_landmarks and body and body.pose_landmarks:
   pts=body.pose_landmarks.landmark
   d=abs(pts[11].x-pts[12].x)*w
   if min(pts[i].visibility for i in (0,11,12))>.56 and .08*w<d<.46*w:
    size=min(w,h,max(120,round(1.42*d)))
    x=max(0,min(w-size,round(w*pts[0].x-size*.5)))
    y=max(0,min(h-size,round(h*pts[0].y-size*.53)))
    self.last_box=(x,y,size,size)
    if extra and extra.face_landmarks and abs(x-previous[0])+abs(y-previous[1])<size*.18:
     face=extra;box=previous
    else:
     box=self.last_box;face=self.local_face(rgb,box)
  hands=aux.result()
  def xy(landmarks):return [(p.x*w,p.y*h) for p in landmarks]
  def paint(points,ids,color=(165,249,87)):
   cv2.polylines(im,[np.int32([points[i] for i in ids])],False,color,6 if color==(28,26,24) else 3,cv2.LINE_AA)
  x0,y0,bw,bh=box
  candidates=[(i,[(x0+q.x*bw,y0+q.y*bh) for q in f]) for i,f in enumerate(face.face_landmarks)]
  people=[(i,p) for i,p in candidates if score(im,p)<.73]
  anchor=getattr(self,'anchor',None)
  yaws=[degrees(atan2(m[0,2],m[2,2])) for m in face.facial_transformation_matrixes]
  people=select_person(people,anchor,w,h,yaws)
  hp=list(map(xy,hands.hand_landmarks))
  labels={id(p):(g[0].category_name,g[0].score) for p,g in zip(hp,getattr(hands,'gestures',())) if g}
  for p in hp:
   paint(p,[0,1,2,3,4],(42,204,255));paint(p,[0,5,6,7,8],(42,204,255));paint(p,[0,9,10,11,12],(42,204,255))
   for i in (8,12):cv2.circle(im,tuple(map(int,p[i])),5,(42,204,255),-1)
  def measure(center):
   if not body or not body.pose_landmarks or not body.pose_world_landmarks:return
   pts=body.pose_landmarks.landmark
   arm=[SimpleNamespace(x=q.x,y=q.y*h/w,visibility=q.visibility if .003<q.y<.997 else 0.) for q in pts]
   world=body.pose_world_landmarks.landmark
   self.arms=self.lock.measure(arm,world,center,t)
   if not self.arms:return
   self.body_only=self.lock.body_only
   if not self.lock.partial and not self.body_only:self.torso=torso(arm,world)
   self.coords=xy(pts)
   for k,row in enumerate(self.arms):
    if row and row[2] is not None:
     self.wrists['lr'[k]]=self.coords[15+k]
     if not self.lock.partial:
      self.lift[k]=wrist_lift(arm,k,row)
      self.inside[k]=inward_reach(arm,k,row)
      self.low[k]=low_reach(arm,world,k,row)
  if anchor and len(people)!=1:
   self.ear=Ears()
   return None,{},'原位等待',None
  if len(people)!=1:
   if self.pose:
    if not candidates:measure(None)
    else:self.lock=BodyLock();self.lines=[None,None]
   self.ear=Ears()
   return None,{},'请单人入镜' if people else ('镜头里是小熊，请将屏幕转向你' if candidates else '等待人脸'),None
  idx,p=people[0];mat=face.facial_transformation_matrixes[idx]
  span=dist(p[33],p[263])
  nose=((p[33][0]+p[263][0])/2,(p[33][1]+p[263][1])/2)
  if self.pose and span>=20:
   measure((nose[0]/w,nose[1]/w,span/w))
   # Even if facial data is unusable, allow the associated, visible arms.
   self.body_only=bool(self.arms)
  frontal=corrected_span(span,yaws[idx])
  minimum=max(23,.029*w) if self.pose else .062*w
  if (not anchor and span<minimum) or (anchor and (span<max(19,.53*minimum) or frontal<.79*minimum)):
   return None,{},'请靠近一点，让眼睛和嘴巴清晰入镜',None
  # The forehead and chin contours lie outside the features we drive.
  # Do not reject an otherwise complete face solely because hair is cropped.
  required=[33,263,70,300,107,336,1,61,291,13,14] if self.pose or anchor else [10,152,234,454]
  if not all(.006*w<x<.994*w and .006*h<y<.994*h for x,y in [p[k] for k in required]):
   msg='脸在画面上沿，请把镜头抬高或往后站' if min(p[k][1] for k in required)<.006*h else '请退后一点，让五官完整入镜'
   return None,{},msg,None
  b={c.category_name:c.score for c in face.face_blendshapes[idx]}
  f=signals(p,b,mat)
  if not np.isfinite(list(f.values())).all() or abs(f['yaw'])>(59 if anchor else 49) or abs(f['pitch'])>(47 if anchor else 39):return None,{},'请稍微转回正面',None
  for line in [[70,63,105,66,107],[336,296,334,293,300],[61,40,37,0,267,270,291,321,314,17,84,91,61]]:paint(p,line)
  cv2.circle(im,tuple(map(int,p[1])),4,(165,249,87),-1)
  self.body_only=False
  # A visible wrist can still identify a thumb when its elbow is occluded.
  # These extra wrists never supply arm targets or paw controls.
  linked=dict(self.wrists)
  if body and body.pose_landmarks:
   pts=body.pose_landmarks.landmark
   if pts[0].visibility>.55 and dist((pts[0].x*w,pts[0].y*h),nose)<1.05*span:
    for k,q in zip('lr',pts[15:17]):
     if q.visibility>.53 and 0<q.x<1 and 0<q.y<1:linked.setdefault(k,(q.x*w,q.y*h))
  if anchor and len(candidates)>1:
   # Reject unassociated hands in crowds.
   hp=[hand for hand in hp if any(dist(hand[0],wrist)<1.25*span for wrist in linked.values())]
  seen=set()
  self.thumb,vs=identify(hp,nose,span,self.wrists,self.pose is not None,len(candidates)>1,labels,linked,self.markers,seen)
  if self.pose:
   self.paws=self.paw_filter.step(vs,self.wrists,t,seen)
   ears={}
  else:ears=self.ear.track(hp,nose,span,t,self.wrists)
  return f,ears,'已跟踪', (nose[0]/w,nose[1]/h,frontal/w)
 def draw_arms(self,im,t,quality,planes):
  # Drawing-only smoothing. Never feed a projected or held pixel to a motor.
  for k,q in enumerate(quality):
   old=self.lines[k];now=None
   if self.coords and q in ('full','elbow'):
    n=3 if q=='full' else 2
    now=np.array([self.coords[11+k+2*j] for j in range(n)],float)
    if not np.isfinite(now).all():continue
    if old and t-old[0]<.2:
     m=min(n,len(old[1]));delta=now[:m]-old[1][:m]
     weight=np.clip(.23+np.linalg.norm(delta,axis=1)/32,.23,.96)
     now[:m]=old[1][:m]+delta*weight[:,None]
    self.lines[k]=t,now
   elif old and 0<=t-old[0]<.32:now=old[1]
   if now is None:continue
   front,side=ARM_COLORS[k]
   color=side if planes[k]=='side' else front
   if planes[k]=='diagonal':color=tuple((a+b)//2 for a,b in zip(front,side))
   if q=='held':color=tuple(int(c*.68) for c in color)
   line=np.int32(now)
   cv2.polylines(im,[line],False,(28,26,24),7,cv2.LINE_AA)
   cv2.polylines(im,[line],False,color,4,cv2.LINE_AA)
   for pt in line:cv2.circle(im,tuple(pt),5,color,-1,cv2.LINE_AA)
   cv2.circle(im,tuple(line[0]),7,front,-1,cv2.LINE_AA)
   if q=='elbow' and old and len(old[1])==3:
    self.lines[k]=(t,np.vstack([now,old[1][2]]))
    cv2.circle(im,tuple(np.int32(old[1][2])),5,color,1,cv2.LINE_AA)

FORMATS={'wide':('1280x720',960,540),'balanced':('1760x1328',880,664),'square':('1552x1552',768,768)}
class Camera:
 def __init__(self,view='wide',source=DEFAULT):
  self.source=source
  self.recent=None;self.ready=threading.Event();self.failed=False
  size,self.width,self.height=FORMATS[view]
  self.length=self.width*self.height*3
  self._start(size if source==DEFAULT else '1280x720','30')
 def _start(self,size,rate):
  index,self.name=resolve(self.source)
  w,h=self.width,self.height
  # Preserve proportions for USB/virtual cameras without the Mac's native views.
  vf=f'scale={w}:{h}:force_original_aspect_ratio=increase:flags=fast_bilinear,crop={w}:{h},setpts=N/(30*TB)'
  cmd=['ffmpeg','-nostdin','-v','error','-f','avfoundation','-framerate',rate,
       '-video_size',size,'-pixel_format','uyvy422','-i',f'{index}:none','-an',
       '-filter_threads','1','-vf',vf,'-threads:v','1','-fps_mode','passthrough',
       '-pix_fmt','bgr24','-f','rawvideo','pipe:1']
  self.proc=sp.Popen(cmd,stdout=sp.PIPE,stderr=sp.PIPE,bufsize=self.length)
  self.log=bytearray()
  def drain(proc,log):
   for line in proc.stderr:
    if len(log)<32768:log.extend(line)
  self.drain=threading.Thread(target=drain,args=(self.proc,self.log),daemon=True)
  self.reader=threading.Thread(target=self._read,daemon=True)
  self.drain.start();self.reader.start()
 def _read(self):
  while True:
   data=self.proc.stdout.read(self.length)
   if len(data)!=self.length:
    self.failed=True;self.ready.set();return
   self.recent=(time.monotonic(),data);self.ready.set()
 def _retry_format(self):
  # Some cameras only advertise e.g. 640×480 or 25 fps. Retry the same camera once.
  self.drain.join(.2)
  modes=re.findall(rb'(\d+)x(\d+)@\[([\d.]+) ([\d.]+)\]fps',bytes(self.log))
  if not modes or getattr(self,'retried',False) or self.recent:return False
  def rank(m):
   w,h,lo,hi=map(float,m)
   return (max(lo-30,30-hi,0),abs(w-1280)+abs(h-720))
  w,h,lo,hi=min(modes,key=rank)
  rate=min(max(30.,float(lo)),float(hi))
  self.close();self.retried=True;self.failed=False
  self._start(f'{int(w)}x{int(h)}',str(rate))
  return True
 def get(self,last,timeout=1.0):
  end=time.monotonic()+timeout
  while time.monotonic()<end:
   self.ready.clear();r=self.recent
   if self.failed:
    if self._retry_format():continue
    break
   if r and r[0]>last:return r[0],np.frombuffer(r[1],dtype=np.uint8).reshape(self.height,self.width,3).copy()
   self.ready.wait(max(0,end-time.monotonic()))
  raise RuntimeError('相机无新帧，请检查权限及机位占用')
 def close(self):
  if self.proc.poll() is None:self.proc.terminate()
  try:self.proc.wait(timeout=2)
  except sp.TimeoutExpired:self.proc.kill();self.proc.wait()
  self.reader.join(.5);self.drain.join(.5)
  self.proc.stdout.close();self.proc.stderr.close()
