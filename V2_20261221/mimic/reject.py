"""Exclude the physical puppet when its muzzle is mistaken for a human mouth."""
from pathlib import Path
import cv2
import numpy as np
from motion import dist
from functools import lru_cache
@lru_cache(maxsize=1)
def patterns():
 # Two 52 x 49 grayscale muzzle templates, no room or operator imagery.
 archive=Path(__file__).with_name('bear_templates.npy')
 if archive.exists():
  refs=np.load(archive,allow_pickle=False)
  if refs.shape!=(2,49,52) or refs.dtype!=np.uint8:raise ValueError('熊脸标定数据错误')
  return list(refs)
 root=Path(__file__).resolve().parents[1]/'毛眉齐实拍剧场'/'src'
 result=[]
 for camera,y,x,span in [('Mac',371,380,87),('USB',339,254,113)]:
  im=cv2.imread(str(root/('neutral-'+camera+'.jpg')),0)
  if im is None:raise RuntimeError('缺少熊脸标定参考图')
  # Include eyes and cheeks so an open mouth alone cannot match the template.
  result.append(cv2.resize(im[y-round(1.27*span):y+round(.60*span),x-span:x+span],(52,49),interpolation=cv2.INTER_AREA))
 return result
def score(im,p):
 x,y=map(round,[(p[13][k]+p[14][k])/2 for k in (0,1)])
 w=round(dist(p[33],p[263]))
 if w<20:return 0
 src=im[max(0,y-2*w):y+w,max(0,x-2*w):x+2*w]
 if min(src.shape[:2])<.75*w:return 0
 scene=cv2.cvtColor(src,cv2.COLOR_BGR2GRAY)
 best=0
 for z in (.60,.76,.94,1.14,1.38,1.64):
  small=cv2.resize(scene,None,fx=26/(w*z),fy=26/(w*z),interpolation=cv2.INTER_LINEAR)
  if small.shape[0]<49 or small.shape[1]<52:continue
  for ref in patterns():
   best=max(best,float(cv2.minMaxLoc(cv2.matchTemplate(small,ref,cv2.TM_CCOEFF_NORMED))[1]))
 return best
