"""Loopback-only GIF clipboard and single-shot head replay. No hardware access on load."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from contextlib import ExitStack
import os,re,json,sys,time,subprocess as sp,fcntl,secrets,threading,shlex,webbrowser
from plans import ROOT,plans

SRC=ROOT/'src'
HOST='127.0.0.1:61312'
TOKEN=secrets.token_urlsafe(32)
BOOK=plans()
GIF={k:ROOT/'share'/(k+'.gif') for k in [*BOOK,'mini','pocket','wall','all'] if (ROOT/'share'/(k+'.gif')).exists()}
from freeze import freezes
for code in freezes():
 file=ROOT/'share'/('card'+code+'.png')
 if file.is_file():GIF[code]=file
def ssh(scene):
 remote="cd ~/doc/3-motor/bear_theatre && python3 -Bu -c "+shlex.quote((SRC/'board.py').read_text())+' '+shlex.quote(json.dumps([scene],separators=(',',':')))
 password=bool(os.getenv('SSHPASS'))
 cmd=(['sshpass','-e'] if password else [])+['ssh','-T','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=4','-o','NumberOfPasswordPrompts=1','-o','ServerAliveInterval=2','-o','ServerAliveCountMax=2']
 if not password:cmd+=['-o','BatchMode=yes']
 return sp.Popen(cmd+['sunrise@192.168.8.61',remote],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,text=True,bufsize=1)
class Player:
 def __init__(self):
  self.lock=threading.Lock();self.job='';self.active=False;self.message='待机'
 def start(self,k,job):
  with self.lock:
   if self.active:raise ValueError('正在复现，请先停止')
   if (ROOT/'STOP').exists():raise ValueError('实拍站已停止，请先检查现场和 STOP 标记')
   self.job=job;self.last=time.monotonic();self.active=True;self.abort=threading.Event()
   self.message=k+' · 正在连接'
   threading.Thread(target=self.run,args=(k,),daemon=True).start()
 def signal(self,job,stop):
  with self.lock:
   if self.job!=job:raise ValueError('会话已结束')
   if stop:self.abort.set()
   elif self.active:self.last=time.monotonic()
   return {'active':self.active,'message':self.message}
 def run(self,k):
  result='未完成，请检查小熊电源、连接、控制权与 SSH 登录'
  try:
   with ExitStack() as ctx:
    for name in ('.session.lock','.head.lock'):
     f=ctx.enter_context((ROOT/name).open('a'))
     fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=ssh(BOOK[k])
    deadline=time.monotonic()+32
    done=stopped=False
    def watch():
     while p.poll() is None:
      now=time.monotonic()
      if self.abort.is_set() or now-self.last>1.25 or now>deadline or (ROOT/'STOP').exists():
       self.abort.set()
       try:p.stdin.close()
       except OSError:pass
       try:p.wait(timeout=4)
       except sp.TimeoutExpired:p.kill()
       return
      time.sleep(.05)
    monitor=threading.Thread(target=watch,daemon=True);monitor.start()
    try:
     for line in p.stdout:
      if line.startswith('CHECK') and not self.abort.is_set():
       p.stdin.write('go\n');p.stdin.flush()
       if line.startswith('CHECK home'):self.message=k+' · 正在回正'
      if line.startswith('START '):self.message=k+(' · 正在摆表情，保持 4 秒后回正' if k in GIF and GIF[k].suffix=='.png' else ' · 正在复现头部')
      if line.startswith('END '+k):done=True
      if line.startswith('STOP ') and '!STOP' in line:stopped=True
    except (BrokenPipeError,ValueError):self.abort.set()
    finally:
     if not p.stdin.closed:p.stdin.close()
     rc=p.wait();monitor.join();p.stdout.close()
    if self.abort.is_set():result='已停止' if stopped else '已中断，未收到停机回执，请现场确认'
    elif done and stopped and not rc:result=k+' · 已回正并断开'
    elif stopped:result='复现中断，已收到停机回执'
  except BlockingIOError:result='动捕或拍摄正在使用头部，请先断开'
  except Exception as e:print('replay error',type(e).__name__,flush=True)
  finally:
   with self.lock:self.message=result;self.active=False
player=Player()
class Server(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def reply(self,b,kind='application/json',status=200):
  if isinstance(b,dict):b=json.dumps(b).encode()
  self.send_response(status)
  for h,v in [('Content-Type',kind),('Content-Length',str(len(b))),('Cache-Control','no-store' if kind.startswith(('text','application')) else 'private, max-age=120'),('X-Frame-Options','DENY'),('X-Content-Type-Options','nosniff'),('Cross-Origin-Resource-Policy','same-origin'),('Referrer-Policy','no-referrer')]:self.send_header(h,v)
  self.end_headers()
  try:self.wfile.write(b)
  except OSError:pass
 def do_GET(self):
  if self.headers.get('Host')!=HOST:return self.send_error(403)
  path=urlsplit(self.path).path
  if path in ('/','/index.html'):
   return self.reply((ROOT/'index.html').read_text().replace('__LOCAL_KEY__',TOKEN).encode(),'text/html; charset=utf-8')
  if path=='/health':return self.reply({'gallery':True})
  if not re.fullmatch(r'/(share|gif|still|refs)/[a-zA-Z0-9_-]+\.(gif|jpg|jpeg|png|webp)',path):return self.send_error(404)
  f=ROOT/path[1:]
  if not f.is_file() or not f.resolve().is_relative_to(ROOT):return self.send_error(404)
  self.reply(f.read_bytes(),'image/'+f.suffix[1:].replace('jpg','jpeg'))
 def do_POST(self):
  if self.headers.get('Host')!=HOST or self.headers.get('Origin')!='http://'+HOST or self.headers.get('X-Gallery')!=TOKEN:return self.send_error(403)
  try:
   n=int(self.headers.get('Content-Length','0'))
   if self.path!='/control' or not 1<=n<=512:raise ValueError()
   op,k,j=json.loads(self.rfile.read(n))
   if not all(type(x)==str for x in (op,k,j)):raise ValueError()
   if op=='copy' and k in GIF:
    sp.run([str(SRC/'.copygif'),str(GIF[k])],timeout=6,check=True,env={key:v for key,v in os.environ.items() if key!='SSHPASS'})
    return self.reply({'message':('对照图' if GIF[k].suffix=='.png' else 'GIF')+'已复制，到微信按 ⌘V 粘贴'})
   if re.fullmatch('[a-f0-9-]{36}',j):
    if op=='play' and k in BOOK:player.start(k,j)
    if op in ('play','beat','stop'):return self.reply(player.signal(j,op=='stop'))
  except ValueError as e:return self.reply({'error':str(e)[:65] or '参数无效'},status=400)
  except Exception:return self.reply({'error':'操作未完成。可下载 GIF 后拖入微信。'},status=500)
  return self.reply({'error':'无效操作'},status=400)
if __name__=='__main__':
 server=ThreadingHTTPServer(('127.0.0.1',61312),Server)
 print('http://'+HOST+' / 关闭终端可退出',flush=True)
 if '--no-open' not in sys.argv:webbrowser.open('http://'+HOST+'/')
 try:server.serve_forever()
 finally:
  server.server_close()
  if player.active:
   player.abort.set()
   for _ in range(50):
    if not player.active:break
    time.sleep(.1)
