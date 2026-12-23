"""只由实拍站在有人值守、确认起拍后调用。"""
from station import *
from shoot import priority
import build
def timed(minutes,category):
 limit=now()+minutes*60
 todo=[k for k in priority() if not category or k.startswith(category)]
 while not (out/'STOP').exists():
  group=[];cost=18
  for k in todo:
   if (out/'takes'/(k+'.json')).exists():continue
   extra=lib[k]['duration']/1000+2.1
   if now()+cost+extra>limit:continue
   group.append(k);cost+=extra
   if len(group)==10:break
  if not group:return
  if shutil.disk_usage(out).free<5*1024**3:raise RuntimeError('磁盘余量不足')
  print('本批',*group,flush=True)
  try:batch(group)
  finally:build.build()
  if (out/'STOP').exists() or now()+35>limit:return
  print('休息中，请检查机构和温度，如有异常立即停止。')
  for i in range(15):
   if (out/'STOP').exists():return
   time.sleep(1)
