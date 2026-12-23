"""Try up to one source frame on either side of estimated timing, retain higher agreement after GIF quantization."""
from render_share import *
from verify_sync import verify
checks={k:(i,score) for k,i,score in json.load(open('src/sync-check.json'))}
sys.argv.append('--force')
def refine(t):
 k=t['id'];i,best=checks[k]
 if not i:return
 path=out/(k+'.gif');backup=path.read_bytes()
 item=offsets[k];tick=winner=item['ticks']
 for diff in [1,2,3,4,5,6]:
  item['ticks']=tick+diff*(1 if i>0 else -1)
  render(t)
  _,lag,score=verify(t)
  if (lag==0 and score>=best-.06) or score>best+.02:best=score;backup=path.read_bytes();winner=item['ticks']
  if lag==0 and score>=best:break
 path.write_bytes(backup);item['ticks']=winner
with cf.ThreadPoolExecutor(5) as pool:list(pool.map(refine,[t for t in catalog() if t.get('side')]))
json.dump(list(offsets.values()),open('src/offsets.json','w'))
