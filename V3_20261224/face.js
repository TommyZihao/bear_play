/* 毛眉齐 · 11 路舵机仿真。观察者左侧对应小熊自身的 X、W、S、U。 */
(() => {
  'use strict';
  const mounted = new WeakMap();
  const density = 2, width = 420, height = 400, origin = 171;
  const tau = 2 * Math.PI;
  let textures;

  // 只在首次绘制时生成绒毛、布料和光照。动画帧只需组合各个关节。
  function randomSource(seed) {
    return () => (seed = seed * 16807 % 2147483647) / 2147483647;
  }
  function layer(x,y,w,h,paint) {
    const canvas = document.createElement('canvas');
    canvas.width = w*density;
    canvas.height = h*density;
    const ctx = canvas.getContext('2d',{willReadFrequently:true});
    ctx.scale(density,density);
    ctx.translate(-x,-y);
    paint(ctx);
    return {canvas,x,y,w,h};
  }
  function place(ctx,part,x=0,y=0,angle=0,sx=1,sy=1) {
    ctx.save();
    ctx.translate(x,y);
    if (angle) ctx.rotate(angle);
    ctx.scale(sx,sy);
    ctx.drawImage(part.canvas,part.x,part.y,part.w,part.h);
    ctx.restore();
  }
  function shape(ctx,d,color) {
    ctx.fillStyle=color;
    ctx.fill(new Path2D(d));
  }
  function oval(ctx,x,y,rx,ry,fill,angle=0) {
    ctx.beginPath();
    ctx.ellipse(x,y,rx,ry,angle,0,tau);
    ctx.fillStyle=fill;
    ctx.fill();
  }
  function gradient(g,stops) {
    for (const [t,c] of stops) g.addColorStop(t,c);
    return g;
  }
  function radial(ctx,x,y,r,stops) {
    return gradient(ctx.createRadialGradient(x,y,0,x,y,r),stops);
  }
  function wash(ctx,x,y,rx,ry,color,angle=0) {
    ctx.save();
    ctx.translate(x,y);
    ctx.rotate(angle);
    ctx.scale(rx,ry);
    oval(ctx,0,0,1,1,radial(ctx,0,0,1,[[0,color],[1,color.slice(0,7)+'00']]));
    ctx.restore();
  }

  // 可平铺的长短绒高度场。用坡向计算明暗，绒毛末端打破几何轮廓。
  function fleece() {
    const size=512, mask=size-1, rand=randomSource(12123);
    const field=new Float32Array(size*size);
    for (const [step,strength] of [[64,.35],[32,.47],[16,.52],[8,.39],[4,.18],[2,.09],[1,.035]]) {
      const n=size/step, grid=Float32Array.from({length:n*n},()=>rand()*2-1);
      for (let y=0;y<size;y++) {
        const a=Math.floor(y/step)*n, b=(a+n)%grid.length;
        let v=y%step/step;
        v=v*v*(3-2*v);
        for (let x=0;x<size;x++) {
          const i=Math.floor(x/step), j=(i+1)%n;
          let u=x%step/step;
          u=u*u*(3-2*u);
          field[y*size+x]+=strength*((grid[a+i]*(1-u)+grid[a+j]*u)*(1-v)+(grid[b+i]*(1-u)+grid[b+j]*u)*v);
        }
      }
    }
    function at(x,y) {return field[(y&mask)*size+(x&mask)];}
    // 将短毛拧成小卷，保留每一簇的受光边缘。
    const curls=new Float32Array(field.length);
    for (let y=0;y<size;y++) for (let x=0;x<size;x++) {
      const u=x+Math.round(5*at(x+61,y-27)), v=y+Math.round(5*at(x-173,y+153));
      const strand=at(u+32,v);
      curls[y*size+x]=at(u,v)+.35*Math.cos(4.8*strand)+.14*Math.cos(7*at(u,v-95));
    }
    return function texture(ctx,seed,depth=1) {
      const w=ctx.canvas.width,h=ctx.canvas.height;
      const pixels=ctx.getImageData(0,0,w,h), data=pixels.data, base=data.slice();
      for (let y=0;y<h;y++) for (let x=0;x<w;x++) {
        const k=((y+seed)&mask)*size+((x+3*seed)&mask);
        const z=curls[k], grain=rand()-.5;
        const dx=Math.round(depth*(6*at(x+seed,y)+grain*2.6));
        const dy=Math.round(depth*(6*at(x,y+seed)+(rand()-.5)*2.6));
        const u=x+dx,v=y+dy;
        if (u<0||u>=w||v<0||v>=h) continue;
        const i=(y*w+x)*4, j=(v*w+u)*4;
        data[i+3]=base[j+3];
        if (!data[i+3]) continue;
        const slope=z-curls[(k-2*size-1)&(curls.length-1)];
        const light=(.19*z+.27*slope+.075*grain)*depth;
        for (let ch=0;ch<3;ch++) {
          const value=base[j+ch];
          data[i+ch]=value+(value*.56+30)*light;
        }
      }
      ctx.putImageData(pixels,0,0);
    };
  }

  function build() {
    const fur=fleece();
    const torso=layer(-195,70,390,178,c=>{
      // 绒布背心、白色关节罩、铝合金肩轴。肩关节不跟着脖子转。
      oval(c,0,140,46,74,'#1f2324');
      oval(c,0,218,98,112,radial(c,-38,190,135,[[0,'#ad7c53'],[.58,'#865b39'],[1,'#48291c']]));
      oval(c,0,246,58,73,radial(c,-12,220,87,[[0,'#f1eee4'],[1,'#a49480']]));
      for(const side of [-1,1]){
        c.save(); c.scale(side,1);
        oval(c,120,227,42,66,'#8e603f',-.27);
        wash(c,100,212,40,65,'#271714c1');
        c.restore();
      }
      wash(c,0,144,130,68,'#1b100de0');
      fur(c,102,1);
      for(const side of [-1,1]){
        c.save();c.scale(side,1);
        const metal=gradient(c.createLinearGradient(71,118,134,167),[[0,'#545958'],[.24,'#c3d2d8'],[.37,'#f4f7f7'],[.48,'#9cadb7'],[.64,'#5d707e'],[1,'#243347']]);
        oval(c,100,144,33,45,metal,-.29);
        oval(c,106,152,30,42,'#43494e',-.29);
        oval(c,110,159,29,43,radial(c,115,129,72,[[0,'#fafdfc'],[.62,'#c9d8dc'],[.84,'#aebec6'],[1,'#687e8c']]),-.29);
        oval(c,112,162,25,37,radial(c,118,124,85,[[0,'#f4f8f7'],[.75,'#c6d2d5'],[1,'#98acb6']]),-.29);
        wash(c,114,131,17,4,'#ffffffec',-.3);
        c.restore();
      }
    });
    const sleeve=layer(-56,-35,112,96,c=>{
      shape(c,'M-43 -7 Q-23 -1 -16 7 Q2 11 20 -10 L29 -17 Q44 1 46 55 H-45Z',
        radial(c,22,1,76,[[0,'#b78353'],[.6,'#704831'],[1,'#382117']]));
      fur(c,66,1.05);
    });
    const ear=layer(-61,-66,122,132,c=>{
      oval(c,0,0,43,53,radial(c,-15,-38,90,[[0,'#c89668'],[.38,'#956442'],[.85,'#65412c'],[1,'#382218']]));
      wash(c,4,5,36,47,'#341d12fc');
      wash(c,9,14,29,43,'#2c180dfa');
      wash(c,-8,-42,29,14,'#ffe4b271',-.32);
      fur(c,94,1.35);
    });
    const head=layer(-166,-168,332,331,c=>{
      const outline='M0 -146 C88 -146 148 -87 148 1 C148 89 85 144 0 144 C-85 144 -148 89 -148 1 C-148 -87 -88 -146 0 -146Z';
      shape(c,outline,radial(c,-33,-108,243,[[0,'#c49a72'],[.29,'#ac7b52'],[.64,'#936341'],[.87,'#714729'],[1,'#482b1b']]));
      c.save();
      c.clip(new Path2D(outline));
      wash(c,0,-146,130,31,'#ffefd5a1');
      wash(c,119,-75,55,80,'#ffecbd68',-.7);
      wash(c,-129,-72,55,89,'#ffe7c44d',.65);
      wash(c,0,135,156,42,'#25160ea9');
      c.restore();
      fur(c,13,1.18);
    });
    const mask=layer(-140,-135,280,276,c=>{
      shape(c,'M-120 -24 Q-118 -85 -62 -82 Q-27 -80 -17 -99 Q-8 -115 0 -118 Q10 -115 20 -99 Q29 -82 53 -82 C99 -86 125 -63 120 -12 Q118 41 74 58 Q43 111 0 113 Q-44 110 -74 58 Q-122 39 -120 -24Z',
        radial(c,-21,-63,184,[[0,'#f5f4ee'],[.56,'#dedbd1'],[.82,'#c1b6a5'],[1,'#958474']]));
      wash(c,0,60,114,64,'#664f3790');
      wash(c,0,-36,118,43,'#5c4e4066');
      for(const side of [-1,1]){
        wash(c,side*88,9,32,47,'#fffdf880');
        wash(c,side*44,-4,28,24,'#5a4a40b9');
      }
      fur(c,195,.72);
    });
    const eye=layer(-29,-25,58,50,c=>{
      oval(c,0,0,17.6,16,'#342721cc',.21);
      oval(c,0,0,16.7,15.3,'#0f1015',.19);
      fur(c,77,.68);
      oval(c,0,0,15.6,14.1,radial(c,-4,-6,22,[[0,'#222939'],[.44,'#0c111e'],[.83,'#060912'],[1,'#252225']]),.19);
      oval(c,1,1,11,11,'#07091898');
      wash(c,-7,-6,7,4,'#839bc873',-.83);
      oval(c,-5.5,-6.6,1.8,1.5,'#e4f3ffde',-.69);
      oval(c,-1,-7,1,.8,'#c9e4febb');
      oval(c,6,7,.9,.7,'#94adc899');
    });
    const brows=[browLayer(180),browLayer(71)];
    // 下巴带有向后翻卷的浅色绒边，绒边与口腔的暗面分层。
    const chin=layer(-86,-40,172,98,c=>{
      shape(c,'M-68 -16 Q-59 -34 0 -29 Q59 -34 68 -16 C76 11 40 43 0 43 C-40 43 -76 11 -68 -16Z',
        radial(c,-12,21,76,[[0,'#ded8ca'],[.55,'#c1b6a5'],[1,'#675440']]));
      wash(c,0,-5,82,37,'#231616b0');
      wash(c,0,4,62,23,'#20171695');
      wash(c,1,36,44,10,'#fff7dc47');
      fur(c,49,.86);
    });
    const muzzle=layer(-104,-6,208,149,c=>{
      shape(c,'M-80 69 C-83 23 -45 7 0 7 C45 7 83 23 80 69 Q78 89 0 99 Q-78 89 -80 69Z',
        radial(c,-15,31,98,[[0,'#fffdf5'],[.7,'#e8e6db'],[1,'#ad9b85']]));
      fur(c,125,.64);
    });
    const cheeks=[23,128].map(seed=>layer(-12,-112,116,145,c=>{
      // 以鼻下中缝为原点。外缘随嘴角牵引，内端留在鼻子下方。
      shape(c,'M-3 -38 Q-3 -66 14 -78 C53 -89 89 -63 83 -28 Q80 -5 64 3 C46 13 23 10 0 0 Q-4 -3 -3 -38Z',
        radial(c,31,-54,79,[[0,'#fffef6'],[.58,'#eae6db'],[.87,'#cec4b4'],[1,'#a49480']]));
      wash(c,31,9,52,13,'#604d393f');
      fur(c,seed,.76);
    }));
    return {torso,sleeve,ear,head,mask,eye,brows,chin,muzzle,cheeks,nose:noseLayer()};
  }

  // 单眉的局部坐标：从眉心向外为 +x，向下为 +y，左右共用一套机构。
  // 轴心、力臂和转角比例由实拍近似，单位是画布坐标和弧度，不是实机尺寸。
  const browRig = {
    railX:21, pivotX:112, pivotY:-64, radius:8, turn:0.73, grip:28,
    rise:20, fall:26
  };
  function browCurve(inner,outer){
    const r=browRig;
    const slide=Math.max(-50,Math.min(40,inner-100));
    const y0=r.pivotY-(slide>=0?r.rise*slide/40:r.fall*slide/50);
    const theta=r.turn*Math.max(-1,Math.min(1,(outer-100)/70));
    // 外侧夹头向眉心伸出，夹点沿圆弧走，夹持方向随旋钮转动。
    const ux=Math.cos(theta), uy=-Math.sin(theta);
    const x3=r.pivotX-r.radius*ux, y3=r.pivotY-r.radius*uy;
    // 三次贝塞尔模拟柔性眉条。内端可随弯曲摆动，外端切线锁定到旋钮。
    return [
      [r.railX,y0],
      [r.railX+(x3-r.railX)*.34,y0+(y3-y0)*.29],
      [x3-r.grip*ux,y3-r.grip*uy],
      [x3,y3]
    ];
  }

  // 在眉条的弦坐标系里采样绒毛，令纹理、轮廓与投影一起沿曲线连续变形。
  // 转头仅改变投影，不能改变滑轨位置或驱动旋钮。
  function drawBrow(c,tex,side,inner,outer,sin,cos,nod){
    const curve=browCurve(inner,outer);
    const points=curve.map(([x,y])=>{
      const depth=125-(x-browRig.railX)*.40;
      return [side*x*cos+depth*sin,y+(depth-side*x*sin)*nod];
    });
    const [[x0,y0],[x1,y1],[x2,y2],[x3,y3]]=points;
    const span=side*(x3-x0);
    // 用整数像素列作画，避免斜切纹理时的透明接缝。复用画布，左右可独立弯曲。
    const strip=tex.strip, b=strip.ctx, scale=density;
    if(tex.inner!==inner || tex.outer!==outer || tex.nod!==nod || tex.sin!==sin){
      b.clearRect(0,0,strip.width,strip.height);
      const step=1/(scale*span);
      let t=0;
      for(let i=0;i<strip.width;i++){
        const u=(i+.5-strip.width/2)/(scale*span)+.5;
        if(u<-.29 || u>1.29)continue;
        // x(t) 单调，用牛顿法反解投影后每一列在眉条上的位置。
        t=Math.min(1,t+step);
        for(let j=0;j<2;j++){
          const v=1-t;
          const x=v*v*v*x0+3*v*v*t*x1+3*v*t*t*x2+t*t*t*x3;
          const dx=3*(v*v*(x1-x0)+2*v*t*(x2-x1)+t*t*(x3-x2));
          t=Math.max(0,Math.min(1,t+(x0+u*(x3-x0)-x)/dx));
        }
        const v=1-t;
        const y=v*v*v*y0+3*v*v*t*y1+3*v*t*t*y2+t*t*t*y3;
        const dy=3*(v*v*(y1-y0)+2*v*t*(y2-y1)+t*t*(y3-y2));
        const dx=3*(v*v*(x1-x0)+2*v*t*(x2-x1)+t*t*(x3-x2));
        const slope=Math.max(-1.2,Math.min(1.2,dy/Math.abs(dx)));
        const edge=u<0?u:Math.max(0,u-1);
        const h=.83*Math.hypot(1,slope*.72);
        const src=tex.canvas.width/2+(u-.5)*scale*92;
        // 超出夹点的绒毛延续末端切线，靠近边缘逐渐收短。
        const py=scale*(y+168+edge*span*slope*.62);
        b.drawImage(tex.canvas,src,0,1,tex.canvas.height,
          i,py+tex.y*scale*h,1,tex.canvas.height*h);
      }
      Object.assign(tex,{inner,outer,nod,sin});
    }
    c.save();
    c.translate((x0+x3)/2,-168);
    c.scale(side,1);
    c.drawImage(strip,-strip.width/(2*scale),0,strip.width/scale,strip.height/scale);
    c.restore();
  }

  // 眉毛的内端统一画在纹理左侧。
  function browLayer(seed) {
    const tex=layer(-81,-53,162,129,c=>{
      const rand=randomSource(seed);
      wash(c,0,12,70,34,'#20140cb5');
      wash(c,2,9,63,27,'#0f0a09ed');
      shape(c,'M-54 7 Q-54 -12 -31 -16 Q-16 -20 0 -16 Q18 -13 41 -11 Q54 -8 52 6 Q50 20 32 16 Q13 16 -2 11 Q-21 8 -40 17 Q-54 20 -54 7Z',
        radial(c,-22,-19,63,[[0,'#594130'],[.6,'#251816'],[1,'#191315']]));
      c.lineCap='round';
      for (let i=0;i<7800;i++) {
        const u=rand()*2-1, x=53*u;
        const span=16*Math.sqrt(1-u**8);
        const y=4-3*Math.cos(u*3.1+.59)+(rand()*2-1)*span;
        const endX=x-2+5*u+(rand()-.5)*14;
        const endY=y-2-4*rand()+(rand()-.5)*11;
        const sun=Math.max(0,Math.min(1,(-endY-2)/23));
        const warm=rand()*36+sun*rand()*77;
        c.strokeStyle='rgba('+Math.round(15+warm)+','+Math.round(15+warm*.96)+','+Math.round(16+warm*.92)+','+(.16+.42*rand())+')';
        c.lineWidth=.18+.7*rand();
        c.beginPath();
        c.moveTo(x,y);
        c.quadraticCurveTo(x-3+rand()*6,y-6+rand()*4,endX,endY);
        c.stroke();
      }
      wash(c,-25,-16,35,12,'#ffdfb52c',-.2);
    });
    const strip=document.createElement('canvas');
    strip.width=188*density;
    strip.height=200*density;
    strip.ctx=strip.getContext('2d');
    tex.strip=strip;
    return tex;
  }

  function noseLayer() {
    return layer(-55,-10,110,96,c=>{
      wash(c,1,44,53,42,'#491d10bd');
      wash(c,4,48,42,29,'#2b1009cf');
      const contour=new Path2D('M-40 23 C-40 3 -23 -1 -3 -1 C17 -1 41 3 41 24 C41 43 22 56 9 63 Q0 68 -10 62 C-28 51 -40 39 -40 23Z');
      c.clip(contour);
      c.fillStyle=radial(c,-7,4,62,[[0,'#465367'],[.39,'#222c38'],[.68,'#0f151e'],[.92,'#080910'],[1,'#242021']]);
      c.fill(contour);
      wash(c,-5,9,28,10,'#d5ebff85',-.07);
      wash(c,4,7,10,5,'#eeffff80',.43);
      wash(c,-34,23,7,19,'#bed0fa3a',.28);
      wash(c,23,15,18,9,'#bdd8ff2b',.41);
      const rand=randomSource(37);
      for (let i=0;i<4500;i++) {
        const x=rand()*85-43,y=rand()*68;
        c.strokeStyle=i%2?'#0504072b':'#cde6ff11';
        c.lineWidth=.24+.38*rand();
        c.beginPath();
        c.moveTo(x,y);
        c.quadraticCurveTo(x+rand()-.5,y+.7,x+1.5*(rand()-.5),y+rand()*2);
        c.stroke();
      }
    });
  }

  // 斜侧实拍估计的投影参数，单位为画布像素。M 使用剧场角度，40 闭、160 开。
  // 下颌上缘绕横轴向下、向后转。正面能看到的绒边随之变窄。
  function mouthRig(A,U,M,sin,nod) {
    const jaw=Math.max(0,Math.min(1,(M-40)/120));
    const angle=.82*jaw;
    const drop=36*Math.sin(angle);
    const retreat=44*(1-Math.cos(angle))+10*Math.sin(angle);
    const seam=[17*sin,108+7*nod];
    const hinge=[seam[0]-(13+retreat)*sin, seam[1]+4+drop-retreat*nod];
    const rim=45-drop-4*jaw;
    const corners=[U-120,90-A].map((delta,i)=>{
      const side=i?1:-1;
      // 开口时只允许上提。两侧舵机独立，保留单边挑嘴的幅度差。
      const a=Math.max(-1,Math.min(1,delta/46));
      const pull=jaw>0?Math.max(0,a):a;
      const lift=(pull>0?15:9)*pull;
      const width=1-.84*side*sin+.046*pull;
      return {side,width,lift,x:seam[0]+side*66*width,y:seam[1]+4-lift};
    });
    return {jaw,drop,retreat,seam,hinge,rim,corners};
  }

  function mouth(c,t,A,U,M,sin,nod) {
    const {jaw,seam:[sx,sy],hinge:[hx,hy],rim,corners}=mouthRig(A,U,M,sin,nod);
    const [l,r]=corners;
    // 下颌根部始终埋在两颊内。只有前缘翻入阴影，不能把整块绒毛压扁。
    const chinX=(l.x+r.x)*.5+(hx-sx)*.40, chinY=hy+rim-43;
    const tilt=(r.y-l.y)*.003;
    place(c,t.chin,chinX,chinY,tilt,(r.x-l.x)/131,1);
    wash(c,hx,hy,65,17,'#1e1511cc',tilt);
    // 口缝两端压在上唇绒毛下。闭口呈浅双弧，张开后下缘向中央收成圆弧。
    const open=new Path2D();
    open.moveTo(l.x,l.y-10);
    open.quadraticCurveTo(sx,57,r.x,r.y-10);
    open.lineTo(r.x,r.y+2);
    for(const {side:s,lift,x,y} of [r,l]){
      const a=[x-s*(8+jaw*5),y+8+jaw*13];
      const b=[hx+(x-hx)*.57,hy+(1-jaw)*14-lift*.16];
      if(s===1)open.bezierCurveTo(...a,...b,hx,hy);
      else open.bezierCurveTo(...b,...a,x,y+2);
    }
    open.closePath();
    c.fillStyle=gradient(c.createLinearGradient(0,95,0,hy+7),[[0,'#1d1510'],[.54,'#09070b'],[1,'#151117']]);
    c.fill(open);
    place(c,t.muzzle,-36*sin,0,0,1-.10*sin*sin,1);
    for(const [i,{side,width,lift}] of corners.entries()){
      c.save();
      // 在唇缝处固定内端，用剪切牵起外端，鼻头和鼻下缝不会跟着转动。
      c.transform(side*width,-lift/64,0,1-lift*.004,sx,sy);
      place(c,t.cheeks[i]);
      c.restore();
    }
    c.beginPath();
    c.moveTo(44*sin,87+17*nod);
    c.quadraticCurveTo(26*sin,100+10*nod,sx,sy);
    c.lineWidth=2.1;
    c.strokeStyle='#38251adb';
    c.stroke();
    place(c,t.nose,49*sin,28+18*nod,-.06*sin,1-.38*sin*sin,1);
  }

  function render(c,t,pose,view) {
    const {F=100,W=100,G=100,S=100,A=90,U=120,M=40,E=110,X=50,D=75,P=90}=pose;
    const yaw=Math.max(-.65,Math.min(.65,(P-90)*.014+view));
    const pitch=(75-D)*.015;
    const sin=Math.sin(yaw),cos=Math.cos(yaw),nod=Math.sin(pitch);
    c.clearRect(-width/2,-origin,width,height);
    place(c,t.torso);
    for(const s of [-1,1]) place(c,t.sleeve,s*119,187,-s*.13,s);
    wash(c,12*sin,135+nod*35,144,55,'#231912bb');
    c.save();
    c.translate(17*sin,16*nod);
    for(const [s,bend] of [[-1,X-50],[1,110-E]]){
      const fold=Math.sin(bend*Math.PI/120);
      place(c,t.ear,s*(117*cos+12*fold)-53*sin,-95+46*fold-57*nod,
        s*(.31+.8*fold),-s*(1-.15*s*sin),1-.34*fold);
    }
    place(c,t.head);
    // Receding cheek is foreshortened. Keep the cap of white fur on the skull.
    c.save();
    c.clip(new Path2D('M0 -145C91 -145 148 -81 148 0C148 89 85 144 0 144C-85 144 -148 89 -148 0C-148 -81 -88 -145 0 -145Z'));
    place(c,t.mask,77*sin,87*nod,-sin*nod*.45,cos,Math.cos(pitch));
    c.restore();
    for (const [i,s,inside,outside] of [[0,-1,W,S],[1,1,F,G]]) {
      const ex=s*45*cos+124*sin,ey=-4+nod*(131-s*45*sin);
      place(c,t.eye,ex,ey,.01,-s*(1-.32*s*sin),1);
      drawBrow(c,t.brows[i],s,inside,outside,sin,cos,nod);
    }
    c.translate(136*sin,135*nod);
    c.rotate(-sin*nod*.55);
    c.scale(.35+.65*cos,Math.cos(pitch));
    wash(c,-16*sin,66,107,75,'#4b3522be');
    mouth(c,t,A,U,M,sin,nod);
    c.restore();
  }

  window.drawBear=function drawBear(el,pose={}) {
    let state=mounted.get(el);
    if(!state){
      const canvas=document.createElement('canvas');
      canvas.width=width*density;
      canvas.height=height*density;
      canvas.setAttribute('role','img');
      canvas.setAttribute('aria-label','毛眉齐 11 路舵机表情仿真');
      canvas.style.cssText='display:block;width:100%;height:100%;object-fit:contain;object-position:center bottom';
      const ctx=canvas.getContext('2d');
      ctx.scale(density,density);
      ctx.translate(width/2,origin);
      textures ||= build();
      el.replaceChildren(canvas);
      state={ctx,view:0};
      const control=el.parentElement.querySelector('[data-viewpoint]');
      if(control){
        // Camera orbit is local. Never feed a view angle into servo targets.
        control.onclick=()=>{
          const views=[0,.38,-.38];
          const index=(views.indexOf(state.target||0)+1)%views.length;
          const from=state.view, start=performance.now();
          state.target=views[index];
          control.querySelector('span').textContent=['正面','左侧','右侧'][index];
          cancelAnimationFrame(state.animation);
          function orbit(now){
            const t=Math.min(1,Math.max(0,(now-start)/320));
            state.view=from+(state.target-from)*t*t*(3-2*t);
            render(ctx,textures,state.pose,state.view);
            if(t<1)state.animation=requestAnimationFrame(orbit);
          }
          state.animation=requestAnimationFrame(orbit);
        };
      }
      mounted.set(el,state);
    }
    state.pose=pose;
    render(state.ctx,textures,pose,state.view);
  };
  // 离线机构演示共用渲染器的几何模型，无需连接实机。
  window.drawBear.mouthRig = mouthRig;
  window.drawBear.brow = Object.freeze({curve:browCurve, rig:Object.freeze(browRig), width, height, origin});
})();
