from station import *
import build
def priority():
 ids=['S018']+['B%03d'%i for i in [161,181,201,241,261,281,301,321,341,361,381,401,421,461,3,6,8,9,10,2]]
 ids+=['B%03d'%i for i in range(41,61)]
 ids+=['S%03d'%i for i in range(7,19)]+['M%03d'%i for i in range(3,9)]
 for offset in range(20):
  ids+=['B%03d'%(1+i+offset) for i in range(100,500,20)]
  if offset<10:ids+=['B%03d'%(1+i+offset) for i in range(0,100,10)]
 return list(dict.fromkeys(ids+list(lib)))
def main(until):
 limit=dt.datetime.fromisoformat(until).timestamp()
 started=time.time()
 while not (out/'STOP').exists():
  keys=[];eta=13.
  for k in priority():
   if (out/'takes'/(k+'.json')).exists(): continue
   extra=lib[k].get('duration',9000)/1000+1.9
   if time.time()+eta+extra>limit:continue
   keys.append(k);eta+=extra
   if len(keys)==10:break
  if not keys:break
  if shutil.disk_usage(out).free < 5*1024**3:raise RuntimeError('disk')
  print('BATCH',*keys,flush=True)
  try:batch(keys)
  finally:build.build()
  time.sleep(9)
 print('FINISH',dt.datetime.now(),flush=True)
if __name__=='__main__':main(sys.argv[1])
