from gestures import ThumbHold
from statistics import median,quantiles
import random
rng=random.Random(20261223)
for hz in (10,15,20,25,30):
 times=[]
 for k in range(1000):
  g=ThumbHold()
  for i in range(2*hz+1):
   side=('l' if k%2 else 'r') if rng.random()>.20 else None
   g.step(side,(.5+rng.uniform(-.02,.02),.35,.09),i/hz,True)
   if g.ready:
    times.append(i/hz)
    break
 print(hz,len(times),round(median(times),3),round(quantiles(times,n=20)[-1],3))
