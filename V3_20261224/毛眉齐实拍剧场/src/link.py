"""Single private authenticated transport for the duration of a capture session."""
import os,subprocess as sp,tempfile,time
from contextlib import contextmanager
from pathlib import Path
host='sunrise@192.168.8.61'
@contextmanager
def transport():
 with tempfile.TemporaryDirectory(prefix='mmq-',dir='/tmp') as d:
  socket=str(Path(d)/'ssh')
  args=['ssh','-S',socket,'-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=4','-o','ServerAliveInterval=2','-o','ServerAliveCountMax=2']
  pre=['sshpass','-e'] if os.getenv('SSHPASS') else []
  master=sp.Popen(pre+args+['-M','-N','-T',host],stdin=sp.DEVNULL,stdout=sp.DEVNULL)
  try:
   for _ in range(90):
    if master.poll()!=None:raise RuntimeError('SSH connection unavailable')
    if os.path.exists(socket):break
    time.sleep(.1)
   sp.run(args+['-O','check',host],check=True,timeout=4)
   os.environ['MMQ_LINK']=socket
   yield
  finally:
   os.environ.pop('MMQ_LINK',None)
   if os.path.exists(socket):sp.run(args+['-O','exit',host],timeout=4)
   try:master.wait(timeout=4)
   except sp.TimeoutExpired:master.terminate();master.wait(timeout=3)
