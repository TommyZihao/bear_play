"""Adapter for the installed daily wake-up service. No additional servo writer."""
import http.client,json,threading,time,sys
import mouth_talk as base
from speech import ReplyFace
from reply_source import listen

class CheckedLink(base.ServoLink):
 def post(self,sid,angle,ms):
  bounds={**base.BROW_LIMITS,1:(60,90),21:(120,140),13:(85,135)}
  lo,hi=bounds[sid]
  if not lo<=angle<=hi or not 150<=ms<=2500:raise ValueError('invalid face target')
  if self._http is None:
   self._http=http.client.HTTPConnection(base.SERVO_HOST,base.SERVO_PORT,timeout=self.timeout)
  try:
   self._http.request('POST','/api/servo',body=json.dumps(dict(id=sid,angle=angle,duration=ms)).encode(),headers={'Content-Type':'application/json'})
   response=self._http.getresponse();response.read()
   if response.status!=200:raise RuntimeError('servo HTTP '+str(response.status))
  except Exception:
   self.close();self._http=None;raise

class WakeMouth(base.Mouth):
 def __init__(self,*a,**kw):
  super().__init__(*a,**kw)
  self.face=ReplyFace();self.mutex=threading.RLock()
  self.link=CheckedLink(self.api_timeout);self.sent={};self.returned=True
 def stats(self):
  f=self.face
  return dict(super().stats(),wake_version=2,reply_events=f.replies,text_events=f.texts,
              turns=f.events,voice_blocks=f.audio_count,reply_sources=f.publishers,
              expression=f.kind,last_sent=dict(self.sent),released=self.returned)
 def request(self,on):
  self.event('start' if on else 'end')
 def event(self,key,*args):
  now=time.monotonic()
  with self.mutex:
   self.face.event(key,now,*args)
   if key in ('start','text') and self.face.active(now):
    super().request(True)
   elif key=='end':super().request(False)
 def control_loop(self):
  while not self._stop.is_set():
   with self.mutex:
    if self._want and (not self.face.active(time.monotonic()) or time.time()-self._last_on>self.watchdog_s):
     super().request(False)
    if not self._want and self.speaking and time.time()-self._want_t>=min(.12,self.grace_s):
     self.set_speaking(False,why='(end)')
   self._stop.wait(.02)
 def _move(self,ch,v,ms):
  if self.sent.get(ch)==v:return
  start=time.monotonic()
  self.link.post(ch,v,ms)
  self.sent[ch]=v
  dt=(time.monotonic()-start)*1000
  self._srv_n+=1;self._srv_sum+=dt;self._srv_max=max(self._srv_max,dt)
  if ch==13:
   self._cycles+=1
   if v<135 and self._on_t:
    self._lag_ms=(time.time()-self._on_t)*1000;self._on_t=0
 def _loop(self):
  next_jaw=0.;last_open=False;release_at=0.
  while not self._stop.is_set():
   self._stop.wait(.018)
   if not self.enabled or (self.returned and not self.speaking):continue
   if self._busy() or base.face_scripts_running():
    if not self._yielding:self._yields+=1
    self._yielding=True;self.sent={};self._stop.wait(.07);continue
   self._yielding=False
   now=time.monotonic()
   with self.mutex:
    on=self.speaking and self.face.active(now)
    jaw,l,r=self.face.targets(now)
   try:
    if on:
     if self._delay_until>time.time():continue
     if self.returned:self.sent={};self.returned=False
     release_at=0.
     # Both corners must have a positive acknowledgement before opening.
     self._move(1,l,230);self._move(21,r,230)
     if now>=next_jaw and (last_open!=(jaw<135) or 13 not in self.sent):
      self._move(13,jaw,160 if jaw<135 else 175)
      last_open=jaw<135;next_jaw=now+.155
    elif not self.returned:
     self._move(13,135,180);last_open=False;next_jaw=0.
     if not release_at:release_at=now+.19
     if now>=release_at:
      self._move(1,90,280);self._move(21,120,280);self.returned=True
   except Exception as e:
    self._errs+=1;self._stop.wait(.12)
    if self._errs%20==1:base.log('WAKE_YIELD '+str(e)[:60])

class WakeBrows(base.Brows):
 def _pick(self):
  kind=self.mouth.face.kind
  order={'ask':(1,4,2),'joy':(3,4,0),'soft':(0,2),'tell':(4,3,1,0,2)}[kind]
  key=(self.mouth.face.begin,kind)
  if getattr(self,'last_turn',None)!=key:self.last_turn=key;self.index=0
  preset=self.presets[order[self.index%len(order)]]
  self.index+=1
  return preset
 def stop(self):
  self._stop.set()
  if self._moved and not self._busy():self._apply(base.BROW_NEUTRAL_PHASE,self.back_ms)
  self._link.close()

class WakeWatcher(base.TtsWatcher):
 def run(self):
  stop=threading.Event()
  def event(key,*args):
   if key=='state':
    v=args[0];self.samples+=1;self.last_state=v;self.last={'state':v}
    key='start' if v in self.speak_states else 'end'
   if self.active:self.mouth.event(key,*args)
  while True:
   try:listen(event,stop)
   except Exception as e:base.log('WAKE_SOURCE '+str(e)[:100])
   self.mouth.request(False)
   time.sleep(2)

if __name__=='__main__':
 if '--active' in sys.argv and '--no-ros' not in sys.argv:
  base.Mouth=WakeMouth;base.Brows=WakeBrows;base.ServoLink=CheckedLink;base.TtsWatcher=WakeWatcher
  if '--brow-gap' not in sys.argv:sys.argv.extend(['--brow-gap','0.35,0.75'])
 sys.exit(base.main())
