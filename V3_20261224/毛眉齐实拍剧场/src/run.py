from station import *
import build,getpass
def prepare():
 ss=sp.run(['sshpass','-e','ssh','-T','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=4','sunrise@192.168.8.61','cd ~/doc/3-motor/bear_theatre && python3 -B -c "import native;assert native.available()" && curl -fsS --max-time 2 http://127.0.0.1:18776/status'],capture_output=True,text=True)
 if ss.returncode:raise RuntimeError('未能连接板端或检查剧场。未发动作。')
 s=json.loads(ss.stdout)
 if not s['ready'] or s['busy'] or s['castState']!='off':raise RuntimeError('剧场正在使用，未发动作')
def main():
 print('实拍站 · 只动头部 11 路。每批最多 10 段，拍完回位停机。')
 print('请先检查头壳稳定、颈部及耳朵留空、有人可随时断电。拍摄中双击「停止拍摄.command」可请求停止。')
 build.build()
 while True:
  print('输入 5 拍龙妈眉毛三段，1 拍导演精选，2 续拍头部，3 续拍明星，4 续拍梗图，6 限时分批续拍，7 更新便携单文件。也可直接输入编号。回车退出。')
  choice=input('选择 > ').strip().upper()
  if not choice:break
  if choice=='7':
   build.build(True);continue
  minutes=0
  if choice=='6':
   category=input('续拍范围 B 头部，S 明星，M 梗图，回车则按推荐次序 > ').strip().upper()
   if category not in ('B','S','M',''):continue
   val=input('本次现场可以持续看护多少分钟？输入正整数，回车取消 > ').strip()
   if not val.isdecimal() or int(val)<1:continue
   minutes=int(val)
   from assisted import timed,priority
  options={'5':['B501','B502','B503'],'1':'B501 B502 B503 B101 B005 B051 B045 B007 B221'.split(),'2':[k for k in lib if k.startswith('B')],'3':[k for k in lib if k.startswith('S')],'4':[k for k in lib if k.startswith('M')]}
  keys=[k for k in priority() if not category or k.startswith(category)] if minutes else options.get(choice,choice.split())
  todo=[k for k in keys if k in lib and not (out/'takes'/(k+'.json')).exists()]
  if not todo:print('没有待拍编号');continue
  keys=list(dict.fromkeys(todo))[:10]
  if minutes:print('限时续拍',minutes,'分钟。每批最多 10 段，回正释放控制后休息 15 秒，直至到时或收到停止请求。')
  print('首批候选' if minutes else '本批',', '.join(k+' '+lib[k]['title'] for k in keys))
  if not os.getenv('SSHPASS'):os.environ['SSHPASS']=getpass.getpass('请输入板端 SSH 密码 > ')
  stop=out/'STOP'
  prev_stop=stop.stat().st_mtime_ns if stop.exists() else None
  if prev_stop is not None:print('上次有停止请求，请先排查原因。确认拍摄后才会清除旧标记。')
  prepare()
  with Cameras() as c:c.write()
  sp.run(['open','USB.jpg','Mac.jpg'],check=True)
  print('请检查两张机位图均能看到熊脸。若已更改机位，请退出重新取景。')
  if input('确认现场看护就位、头部无遮挡，输入 拍摄 开始本批 > ').strip()!='拍摄':break
  if stop.exists():
   if stop.stat().st_mtime_ns!=prev_stop:print('收到新的停止请求，未发动作。');break
   stop.unlink()
  try:
   if minutes:timed(minutes,category)
   else:batch(keys)
  finally:build.build()
  print('本次拍摄流程已结束。请查看实拍，检查温度及机构并安排休息。')
  sp.run(['open',str(out/'index.html')])
if __name__=='__main__':main()
