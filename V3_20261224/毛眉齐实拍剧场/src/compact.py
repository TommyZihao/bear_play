from build import out,build
import subprocess as sp
def shrink():
 for folder in ('gif','still'):
  target=out/'compact'/folder
  target.mkdir(parents=True,exist_ok=True)
  for p in sorted((out/folder).iterdir()):
   if p.suffix not in ('.gif','.jpg'):continue
   q=target/p.name
   if q.exists() and q.stat().st_mtime>p.stat().st_mtime:continue
   if not p.name.startswith('R') and not (out/'takes'/(p.stem.split('-')[0]+'.json')).exists():continue
   temp=q.with_name('new'+p.suffix)
   if folder=='gif':
    src=out/'raw'/(q.stem+'.mp4')
    sp.run(['ffmpeg','-v','error','-threads','1','-filter_complex_threads','1','-y','-i',str(src if src.exists() else p),'-filter_complex','fps=6,scale=168:-2:flags=area,split[a][b];[a]palettegen=max_colors=112[m];[b][m]paletteuse=dither=none:diff_mode=rectangle','-loop','0',str(temp)],check=True)
   else:
    sp.run(['ffmpeg','-v','error','-y','-i',str(p),'-vf','scale=220:-2:flags=area','-q:v','4','-frames:v','1',str(temp)],check=True)
   temp.replace(q)
if __name__=='__main__':
 shrink()
 if __import__('sys').argv[1:]:build(True)
