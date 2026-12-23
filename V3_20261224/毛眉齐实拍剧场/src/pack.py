from build import out
from zipfile import ZipFile,ZIP_STORED
import json
z=out.parent/'毛眉齐-高清实拍剧场.zip'
temp=z.with_suffix('.partial')
files=[out/'index.html',out/'分镜.json']
for f in ('refs','gif','still'):
 files.extend([p for p in (out/f).iterdir() if p.is_file() and p.suffix.lower() in ['.gif','.jpg','.png','.jpeg','.webp']])
with ZipFile(temp,'w',compression=ZIP_STORED,allowZip64=True) as arc:
 for p in sorted(files):arc.write(p,arcname='毛眉齐实拍放映/'+str(p.relative_to(out)))
with ZipFile(temp) as arc:
 assert not arc.testzip()
 assert len(arc.namelist())==len(set(arc.namelist()))
temp.replace(z)
print(z.name,len(files),z.stat().st_size)
