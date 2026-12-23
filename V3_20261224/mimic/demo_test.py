from vision import *
import sys
tr=Tracker()
try:
 for j,n in enumerate(['portrait','victory','right_hands']):
  im=cv2.imread(sys.argv[1]+'/'+n+'.jpg')
  im=cv2.resize(im,(int(im.shape[1]*600/im.shape[0]),600))
  t=time.monotonic()
  for i in range(8):
   result=tr.detect(im.copy(),t+i*.05)
  print(n,result[2],result[3],round((time.monotonic()-t)/8*1000,1),'ms')
  if j==0:
   assert result[0];print({k:round(v,3) for k,v in result[0].items()})
  if j==1:
   data=tr.hand.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(im,cv2.COLOR_BGR2RGB)),int((t+.41)*1000))
   from motion import ears_for_hand
   p=[(v.x*im.shape[1],v.y*im.shape[0]) for v in data.hand_landmarks[0]]
   u=dist(p[0],p[9])
   print('V',ears_for_hand(p,(p[9][0]-1.5*u,p[9][1]+u),u*1.5))
  time.sleep(.45)
finally:tr.close()
