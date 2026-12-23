from pathlib import Path
import json,os,shutil,sys
out=Path(os.environ.get('APP','..'))
def load(a):return json.load(open(a+'.json'))
def dump(data):return json.dumps(data,ensure_ascii=False,separators=(',',':'))
def build():
 b=load('bear')
 arms=load('arm')
 for a in arms:
  t=b[int(a['id'][1:])-1];assert t['frames']==a['frames'];t['arm']=a['arm']
 b[100]['photo']='photos/inspiration.jpg'
 catalog=b+load('starscores')+load('meme')
 timing=json.load(open("checked.json"))
 for t in catalog:t["playMs"]=timing[t["id"]][0]
 from PIL import Image
 for t in catalog:
  if t.get("ref"):
   with Image.open(out/t["ref"]) as im:t["size"]=list(im.size)
 (out/'catalog.js').write_text('const DATA='+dump(catalog)+';\n')
 (out/'src'/'catalog.json').write_text(dump(catalog))
 (out/'src'/'references.tsv').write_text('编号\t来源标签\t来源页\t图片链接\n'+''.join(f"{t['id']}\t{t['actor']}\t{t['origin']}\t{t['source']}\n" for t in catalog if t.get('ref')))
 if Path('rig.cpp').exists() and Path.cwd().resolve()!=(out/'src').resolve():
  for file in ['rig.cpp','mkjob.py','basis.txt','arms.py','cast.txt','bear.json','meme.json','arm.json','starscores.json','design.py','render.py','steps.py','pack.py']:
   shutil.copyfile(file,out/'src'/file)
 print(len(catalog),len(set(t['actor'] for t in catalog if t['id'][0]=='S')))
if __name__=='__main__':build()
