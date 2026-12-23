from station import *
from bear import compile_scene,HOME,check_smile
book=[]
for k in sorted(lib):
 t=lib[k]
 compile_scene(t)
 p=HOME.copy()
 for f in t['frames']:
  p.update(f['targets'] or HOME)
  check_smile(p)
 assert p==HOME
 rec={u:t[u] for u in ('id','title','actor','group','kind','duration','frames','pose','peak','ref','origin','source','arm') if u in t}
 if t.get('ref'):shutil.copyfile(app/t['ref'],out/t['ref'])
 if k=='B101':rec['ref']='refs/bear.jpg'
 book.append(rec)
assert len(set(t['id'] for t in book))==843
(out/'分镜.json').write_text(json.dumps(book,ensure_ascii=False,separators=(',',':')))
print(len(book),'shots',sum(1 for t in book if t.get('arm')),'arm suggestions')
