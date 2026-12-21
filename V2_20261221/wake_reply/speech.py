"""Wake-mode timing only. Raw servo_web S13: 135 closed, 85 normal open."""
class ReplyFace:
 def __init__(self):
  self.until=self.text_until=self.begin=self.last_audio=self.last_text=-100.
  self.kind='tell';self.level=0;self.heard=False;self.audio_count=0
  self.events=0;self.replies=0;self.texts=0;self.publishers=[0,0,0]
 def event(self,key,now,*args):
  if key=='online':self.publishers=list(args);return
  if key=='result':self.replies+=1;return
  if key=='level':
   if self.active(now):
    self.heard=True;self.last_audio=now;self.audio_count+=1
    self.level=min(1.,args[0]/1450.)
    if now<self.until:self.until=min(self.begin+25,now+1.65)
    else:self.text_until=min(self.begin+25,now+1.05)
   return
  if key=='end':
   self.until=self.text_until=now
   return
  if key not in ('text','start'):return
  if not self.active(now):
   self.begin=now;self.heard=False;self.level=0;self.last_audio=-100.
   if now-self.last_text>1.2:self.kind='tell'
  if key=='text':
   self.texts+=1;self.last_text=now;self.kind=args[0]
   if now>=self.until:
    # A fresh chunk may extend the window but should not truncate the current phrase.
    duration=1.05 if self.heard else min(7.,.42+args[1]*.18)
    self.text_until=min(self.begin+25,max(self.text_until,now+duration))
  else:
   self.events+=1
   # Without an audio monitor only the end event or watchdog is reliable.
   self.until=now+(4. if self.publishers[2] else 12.)
   self.text_until=now
 def active(self,now):return now<max(self.until,self.text_until)
 def targets(self,now):
  if not self.active(now):return (135,90,120)
  age=now-self.begin
  audible=not self.heard or now-self.last_audio<.130
  beat=int(age/.42)
  peak=self.level if self.heard else (.84,.50,.67)[beat%3]
  # Break long vowels into beats and close during pauses.
  depth=round(28+22*peak) if audible and age%.42<.215 else 0
  left,right={'joy':(60,140),'ask':(66,137),'soft':(79,130),'tell':(71,135)}[self.kind]
  return (135-depth,left,right)
