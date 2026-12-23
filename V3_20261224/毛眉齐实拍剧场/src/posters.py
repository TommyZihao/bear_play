from render_share import *
def poster(t):
 k=t['id'];path=out/(k+'.gif')
 sp.run(['ffmpeg','-nostdin','-y','-v','error','-threads','1','-ss',str(t['secs']*.45),'-i',str(path),'-frames:v','1','-q:v','3',str(path.with_suffix('.jpg'))],check=True)
with cf.ThreadPoolExecutor(6) as pool:list(pool.map(poster,catalog()))
