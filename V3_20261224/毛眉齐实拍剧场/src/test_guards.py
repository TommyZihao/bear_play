"""Offline only. Use synthetic camera/controller state and never open a device."""
import sys,types,json,runpy,io,contextlib
from unittest.mock import patch
import bear
from pathlib import Path
from align import rim_delta,delta
class Mock:
 def __init__(self):
  self.last=bear.HOME.copy()
  self.epoch=None
 def connect(self):events.append('connect');self.epoch=1
 def move(self,v,ms):self.last.update(v);events.append('move');return (0,'mock')
 def close(self):events.append('close')
 def stop(self):events.append('stop');return '!STOP'
module=types.ModuleType('native')
module.NativeDriver=Mock;module.automatic_writers=contextlib.nullcontext
status=types.SimpleNamespace(read=lambda:b'{"ready":true,"busy":false,"castState":"off"}')
for count in (0,1,5,50):
 events=[]
 scene=json.load(open('encore.json'))[0]
 with patch.dict(sys.modules,{'native':module}),patch.object(sys,'argv',['board.py',json.dumps([scene])]),patch.object(sys,'stdin',io.StringIO('go\n'*count)),patch('select.select',lambda *x:([sys.stdin],[],[])),patch('urllib.request.urlopen',return_value=contextlib.nullcontext(status)),patch('time.sleep',lambda t:None),patch('time.monotonic',side_effect=range(0,20000,10)),patch('signal.signal'),contextlib.redirect_stdout(io.StringIO()):
  try:runpy.run_path('board.py',run_name='__main__')
  except InterruptedError:assert count<50
 if count==0:assert events==['close']
 else:assert events[-2:]==['stop','close']
 print('heartbeats',count,events)
for cam in ('USB','Mac'):
 path=Path('neutral-'+cam+'.jpg')
 if not path.exists():
  print(cam, 'skip missing local reference')
  continue
 ref=path.read_bytes()
 assert rim_delta(cam,ref)==delta(cam,ref)==0
 print(cam,'neutral ok')
