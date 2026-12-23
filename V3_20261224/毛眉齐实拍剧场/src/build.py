from pathlib import Path
import os,json,base64
out=Path(os.environ.get('REAL',Path(__file__).resolve().parents[1])).resolve()
source=Path(__file__).resolve().parent
def build(single=False):
 prior=json.load(open(out/'archive.json'))
 new=sorted([json.load(open(p)) for p in (out/'takes').glob('*.json')],key=lambda t:t['time'])
 extras=json.loads((source/'encore.json').read_text())
 ids={t['id'] for t in new}
 pending=[t for t in extras if t['id'] not in ids]
 from render_share import catalog
 data=catalog()
 scenes=json.loads((out.parent/'scenes.json').read_text())
 for item in data:
  if item['id'].startswith('R'):
   num=int(item['id'][1:])
   if num>=13:
    bv=scenes[num-12]['original']['bv'] if num<=17 else 'BV1YFfqYyE75' if num<=21 else 'BV1Shw4eWEo8'
    item['origin']='https://www.bilibili.com/video/'+bv
 from freeze import merge
 legacy=[t.copy() for t in data]
 data=merge(data)
 a=(source/'index.html').read_text().replace('/*EXTRA_CSS*/',(source/'gallery.css').read_text()).replace('/*EXTRA_JS*/',(source/'gallery.js').read_text())
 a=a.replace('__CATALOG__',json.dumps(data,ensure_ascii=False))
 a=a.replace('__PENDING__',json.dumps(pending,ensure_ascii=False))
 book=(out/'分镜.json').read_text()
 a=a.replace('/*BOOK*/[]',book.replace('</','<\\/'))
 temp=out/('new-%d.html'%os.getpid());temp.write_text(a);temp.replace(out/'index.html')
 if single:
  data=legacy
  a=(source/'original.html').read_text().replace('__CATALOG__',json.dumps(data,ensure_ascii=False))
  a=a.replace('__PENDING__',json.dumps(pending,ensure_ascii=False)).replace('/*BOOK*/[]',book.replace('</','<\\/'))
  from compact import shrink
  shrink()
  paths={out/t['ref'] for t in json.loads(book) if t.get('ref')}
  for t in data:
   for suffix in (['','-side'] if t.get('side') else ['']):
    k=t['id']+suffix
    paths.update([out/'gif'/(k+'.gif'),out/'still'/(k+'.jpg')])
   if t.get('ref'):paths.add(out/t['ref'])
  a=a.replace('实体小熊　/　摄像头记录','实体小熊　/　便携版 · 6 帧／秒')
  a=a.replace('const url=s=>s;',"""const blobs=new Map();function url(k){if(!blobs.has(k)){const b=atob(document.getElementById('f'+k).textContent),u=new Uint8Array(b.length);for(let j=0;j<b.length;j++)u[j]=b.charCodeAt(j);blobs.set(k,URL.createObjectURL(new Blob([u],{type:k.endsWith('gif')?'image/gif':k.endsWith('png')?'image/png':'image/jpeg'})))}return blobs.get(k)}""")
  first,last=a.split('<script>',1)
  dest=out.parent/'毛眉齐-摄像头实拍.html'
  tmp=dest.with_suffix('.part')
  with tmp.open('wb') as f:
   f.write(first.encode())
   for p in paths:
    f.write(('<script type="application/octet-stream" id="f'+str(p.relative_to(out))+'">').encode()+base64.b64encode((p if p.parent.name=='refs' else out/'compact'/p.parent.name/p.name).read_bytes())+b'</script>\n')
   f.write(('<script>'+last).encode())
  tmp.replace(dest)
  print('single',dest.stat().st_size)
 print(len(new),'new',len(prior),'old')
if __name__=='__main__':
 import sys
 build('--legacy-single' in sys.argv)
