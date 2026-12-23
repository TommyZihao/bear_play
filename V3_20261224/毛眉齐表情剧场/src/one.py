from pathlib import Path
import json,os,base64,sys,re
out=Path(os.environ.get('APP','..')).resolve()
root=out.parent
lite=Path('lite')
dest=root/'毛眉齐表情剧场-随身版.html'
def text(p):return (out/p).read_text()
def enc(p):return base64.b64encode(p.read_bytes())
a=text('index.html')
a=a.split('<script src="archive')[0]
a=a.replace('href="mark.svg"','href="data:image/svg+xml;base64,'+enc(out/'mark.svg').decode()+'"').replace('src="mark.svg"','src="data:image/svg+xml;base64,'+enc(out/'mark.svg').decode()+'"')
a=a.replace('<link rel="stylesheet" href="stage.css">','<style>'+text('stage.css')+'</style>')
a=a.replace('毛眉齐 · 表情剧场','毛眉齐 · 表情剧场 · 随身版').replace('表情剧场</span>','随身剧场</span>').replace('3D 动作预演 · 离线浏览','随身版 · 3D 动作预演')
a+='<div id="lobby" style="position:fixed;inset:0;background:#faf8f1;display:flex;flex-direction:column;align-items:center;justify-content:center;z-index:30;gap:18px"><h2>毛眉齐 · 随身剧场</h2><progress style="accent-color:#155045" max="100" value="1"></progress><p>正在读取本地动图</p></div>'
z=text('stage.js')
z=z.replace("const pic=k=>'still/'+k+'.jpg', gif=k=>'gif/'+k+'.gif',","const pic=k=>localFile('steps/'+k+'-'+(item(k).peak+1)+'.jpg'), gif=(k,fresh=false)=>localFile('gif/'+k+'.gif',fresh),")
z=z.replace("return 'steps/'+key+'-'+seek+'.jpg'","return localFile('steps/'+key+'-'+seek+'.jpg')")
z=z.replace("+t.ref+","+localFile(t.ref)+").replace("+t.photo+","+localFile(t.photo)+").replace('${t.ref||t.photo}','${localFile(t.ref||t.photo)}')
z=z.replace("gif(viewKey)+'?run='+(++serial)","gif(viewKey,true)").replace('${gif(key)}?quiz=${++serial}','${gif(key,true)}')
z=z.replace('download href="src/references.tsv"','download="参考清单.tsv" href="${localFile(\'src/references.tsv\')}"')
z=z.replace("src='archive/'+name+'.gif'","src=localFile('archive/'+name+'.gif',true)").replace('"archive/smiles.jpg"','"${localFile(\'archive/smiles.jpg\')}"')
z=z.replace('这里是离线 3D 预演。','单文件随身版使用 160 像素 GIF，动作时长与完整版一致，部分过渡帧有精简。')
z=z.replace('const byId=',"""const urls=new Map();
function localFile(key,fresh=false){
 if(!fresh&&urls.has(key))return urls.get(key);
 const el=document.getElementById('f_'+key);
 if(!el)throw new Error('资源不存在 '+key);
 const binary=atob(el.textContent);
 const buf=new Uint8Array(binary.length);
 for(let i=0;i<binary.length;i++)buf[i]=binary.charCodeAt(i);
 const type=key.endsWith('.gif')?'image/gif':key.endsWith('.png')?'image/png':key.endsWith('.tsv')?'text/tab-separated-values':'image/jpeg';
 const uri=URL.createObjectURL(new Blob([buf],{type}));
 if(!fresh)urls.set(key,uri);else setTimeout(()=>URL.revokeObjectURL(uri),120000);
 return uri
}
const byId=""")
files={}
for k in ['photos','refs']:
 for p in (out/k).iterdir():
  if p.suffix.lower() in ['.jpg','.jpeg','.png']:files[str(p.relative_to(out))]=p
for k in ['archive','gif','steps']:
 for p in (lite/k).iterdir():
  if p.suffix in ['.gif','.jpg']:files[str(p.relative_to(lite))]=p
for k in ['archive/smiles.jpg','src/references.tsv']:files[k]=out/k
assert len(files)==101+340+17+903+5586+2,len(files)
total=sum(p.stat().st_size for p in files.values());n=0;progress=0
with dest.open('wb') as f:
 f.write(a.encode())
 for key,p in sorted(files.items()):
  f.write(('<script type="application/octet-stream" id="f_'+key+'">').encode()+enc(p)+b'</script>\n')
  n+=p.stat().st_size
  v=n*100//total
  if v>progress+3:
   f.write(('<script>document.querySelector("#lobby progress").value='+str(v)+'</script>\n').encode())
   progress=v
 f.write(('<script>'+text('archive/archive.js')+'\n'+text('catalog.js')+'\n'+z+'\ndocument.getElementById("lobby").remove()\n</script></body></html>').encode())
print(dest,dest.stat().st_size)
