from PIL import Image,ImageChops,ImageStat
from io import BytesIO
from pathlib import Path
def thumb(image):
 return Image.open(image).convert("L").resize((42,42)).crop((4,4,38,37))
def delta(name,image):
 return ImageStat.Stat(ImageChops.difference(thumb(Path(__file__).parent/('neutral-'+name+'.jpg')),thumb(BytesIO(image)))).mean[0]
if __name__=='__main__':
 import cv2
 for name,suffix in [('Mac','-side'),('USB','')]:
  path=Path('../raw')
  def frame(k):
   cap=cv2.VideoCapture(str(k))
   ok,f=cap.read();cap.release()
   return cv2.imencode('.jpg',f)[1].tobytes()
  Path('neutral-'+name+'.jpg').write_bytes(frame(path/('B501'+suffix+'.mp4')))
  print(name,sorted([(round(delta(name,frame(f)),1),f.name) for f in path.glob('*.mp4') if f.name.startswith(('B','S','M')) and (('-side' in f.name)==bool(suffix))])[-3:])

# Compare only the rim of the fixed camera views. Do not infer that the room is clear.
from functools import lru_cache
@lru_cache(maxsize=2)
def background(name):
 return Image.open(Path(__file__).parent/('neutral-'+name+'.jpg')).convert('L').resize((54,54))
def rim_delta(name,image):
 current=Image.open(BytesIO(image)).convert('L').resize((54,54))
 diff=ImageChops.difference(current,background(name))
 regions=[(0,0,16,7),(19,0,35,7),(38,0,54,7),(0,38,7,54),(47,38,54,54)]
 return max(ImageStat.Stat(diff.crop(box)).mean[0] for box in regions)
