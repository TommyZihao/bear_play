"""Simulated face, no device access or active servo calls."""
import app,sys,threading,types,time,subprocess,os,tempfile
from pathlib import Path
from test_motion import high
import cv2,numpy as np
class Vision:
 def detect(self,a,t):return high,{},'模拟输入',(.42,.45,.18)
 def close(self):pass
class Camera:
 def get(self,*a):time.sleep(.04);return time.monotonic(),np.full((220,220,3),int(time.monotonic()*100)%255,np.uint8)
 def close(self):pass
sys.modules['vision']=types.SimpleNamespace(Camera=Camera,Tracker=Vision,cv2=cv2)
def fake():
 return subprocess.Popen([sys.executable,'-u','-c',"""import json
while True:
 print('POSE '+json.dumps(['live',{'M':40}]))
 if json.loads(input())=='stop':
  print('STOP !STOP');break
 import time;time.sleep(.1)"""],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
app.controller=fake
with tempfile.TemporaryDirectory() as d:
 app.GALLERY=Path(d)
 server=app.ThreadingHTTPServer(('127.0.0.1',0),app.UI);server.addr='127.0.0.1:'+str(server.server_port)
 app.background(server.serve_forever)
 subprocess.run([sys.executable,'ui_test.py','http://'+server.addr+'/','mock'],check=True)
 server.shutdown()
