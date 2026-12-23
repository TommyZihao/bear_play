"""Position association only. Never enroll a replacement during a session."""
from math import hypot,cos,radians

def corrected_span(span,yaw):
 # Limited foreshortening compensation. Do not widen the station itself.
 return span/max(.59,cos(radians(yaw)))


def near(a,b):
 x,y,s=a
 return (.66*s<=b[2]<=1.37*s and
         hypot((x-b[0])/min(.16,max(.075,1.15*s)),
               (y-b[1])/min(.23,max(.12,1.8*s)))<=1)

def select_person(people,anchor,w,h,yaws=None):
 if not anchor:return people
 def matches(i,p):
  (x,y),(u,v)=p[33],p[263]
  return near(anchor,((x+u)/(2*w),(y+v)/(2*h),corrected_span(hypot(x-u,y-v)/w,yaws[i] if yaws else 0)))
 return [(i,p) for i,p in people if matches(i,p)]

class Station:
 def __init__(self):
  self.anchor=None
  self.pending=None
  self.missing=False
 def accept(self,center,t):
  if center is None or not near(self.anchor,center):
   self.pending=None
   self.missing=True
   return False
  if self.missing:
   if not self.pending or not near(self.pending[0],center) or t-self.pending[2]>.14:
    self.pending=(center,t,t,1)
    return False
   a,start,_,n=self.pending
   self.pending=(a,start,t,n+1)
   if n<3 or t-start<.13:return False
   self.missing=False
   self.pending=None
  return True
