// Procedural plush robot rig. X to the viewer's right, Y up, Z towards camera.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <gif_lib.h>
using namespace std;
using byte_t=unsigned char;
constexpr float pi=3.14159265f,deg=pi/180;
inline float sq(float x){return x*x;}
inline float sat(float x){return max(0.f,min(x,1.f));}
inline float lerp(float a,float b,float t){return a+(b-a)*t;}
struct V {
 float x,y,z;
 V(float a=0,float b=0,float c=0):x(a),y(b),z(c){}
 V operator+(V b)const{return V(x+b.x,y+b.y,z+b.z);}
 V operator-(V b)const{return V(x-b.x,y-b.y,z-b.z);}
 V operator*(float s)const{return V(x*s,y*s,z*s);}
 V by(V b)const{return V(x*b.x,y*b.y,z*b.z);}
 float dot(V b)const{return x*b.x+y*b.y+z*b.z;}
 V cross(V b)const{return V(y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x);}
 V unit()const{return (*this)*(1/sqrtf(max(1e-15f,dot(*this))));}
};
V blend(V a,V b,float k){return a+(b-a)*k;}
V X={1,0,0},Y={0,1,0},Z={0,0,1};
V coat={181,106,51},warm={242,211,162},brow={72,45,36},iris={41,29,29};
V coat2={208,136,75},brown={92,44,32},snout={247,215,170};
V light=V(-.6,.85,.85).unit(),rim_light=V(.55,.8,-.4).unit(),spec=(light+Z).unit();
struct M{
 V x=X,y=Y,z=Z;
 V operator()(V a)const{return x*a.x+y*a.y+z*a.z;}
 M operator*(M b)const{return {(*this)(b.x),(*this)(b.y),(*this)(b.z)};}
};
M yaw(float a){float c=cosf(a),s=sinf(a);return {{c,0,-s},Y,{s,0,c}};}
M pitch(float a){float c=cosf(a),s=sinf(a);return {X,{0,c,-s},{0,s,c}};}
M rot(float a){float c=cosf(a),s=sinf(a);return {{c,s,0},{-s,c,0},Z};}
uint32_t sd;
float rnd(){sd=sd*1664525u+1013904223u;return (sd>>8)*0x1p-24f;}
float noise(){return rnd()+rnd()+rnd()-1.5f;}
struct Pt{V p,n,c;};
int w=512;
vector<float> depth;
vector<V> pixels;
float zoom,center;
V project(V p){float z=zoom/(1-.114f*p.z);return V(.5f*w+p.x*z,center-p.y*z,p.z);}
void dot(int x,int y,float z,V c){
 if(unsigned(x)>=unsigned(w)||unsigned(y)>=unsigned(w))return;
 int i=y*w+x;
 if(depth[i]<z){depth[i]=z;pixels[i]=c;}
}
void tri(Pt a,Pt b,Pt c){
 V u=b.p-a.p,v=c.p-a.p;
 float den=u.x*v.y-u.y*v.x;
 if(fabsf(den)<.001f)return;
 float s=1/den;
 int xl=max(0,(int)ceilf(min({a.p.x,b.p.x,c.p.x}))),xr=min(w-1,int(max({a.p.x,b.p.x,c.p.x})));
 int yt=max(0,(int)ceilf(min({a.p.y,b.p.y,c.p.y}))),yb=min(w-1,int(max({a.p.y,b.p.y,c.p.y})));
 V g=b.c-a.c,h=c.c-a.c;
 for(int y=yt;y<=yb;y++)for(int x=xl;x<=xr;x++){
  float i=((x-a.p.x)*v.y-(y-a.p.y)*v.x)*s,j=((y-a.p.y)*u.x-(x-a.p.x)*u.y)*s;
  if(i>=-.001f&&j>=-.001f&&i+j<=1.001f)dot(x,y,a.p.z+i*u.z+j*v.z,a.c+g*i+h*j);
 }
}
V shade(V col,V n,int style=0){
 float lum=.62f+.42f*max(-.55f,light.dot(n))+.11f*max(0.f,n.y);
 float rim=max(0.f,rim_light.dot(n))*(1-sat(n.z));
 V color=col.by({lum+.06f,lum+.01f,lum-.03f})+V(63,55,44)*rim;
 if(style==1){
  float gl=powf(sat(n.dot(spec)),58);
  color=col*(.24+.42*sat(n.y))+V(30,36,42)*sq(sat(n.y)) +V(248,240,230)*gl +V(45,36,28)*sq(sat(-n.y));
 }
 if(style==2)color=color+V(46,43,38)*powf(sat(n.dot(spec)),12);
 return color;
}
M R;V ctr;
int serial;
template<class F>
void surface(F fun,int U,int W,float fur,int count,int style=0,int object=1){
 sd=135792u+serial++*23849;
 vector<Pt> pts((U+1)*(W+1));
 auto eval=[&](float u,float v){
  Pt a=fun(u,v);
  if(object){a.p=R(a.p)+ctr;a.n=R(a.n);}
  a.c=shade(a.c,a.n,style);
  a.p=project(a.p);
  return a;};
 for(int j=0;j<=W;j++)for(int i=0;i<=U;i++){
  Pt a=eval(float(i)/U,float(j)/W);
  int ix=j*(U+1)+i;pts[ix]=a;
  if(i&&j){
   auto &b=pts[ix-U-2],&c=pts[ix-1],&d=pts[ix-U-1];
   if(max({a.n.z,b.n.z,c.n.z,d.n.z})<-.21)continue;
   tri(b,c,a);tri(b,d,a);
  }
 }
 if(count==0)return;
 for(int k=0;k<count;k++){
  float a=rnd()*U,b=rnd()*W;
  int i=int(a),j=int(b);a-=i;b-=j;
  const auto *q=&pts[j*(U+1)+i];
  V p=blend(blend(q[0].p,q[1].p,a),blend(q[U+1].p,q[U+2].p,a),b);
  V n=q[0].n;
  float angle=noise()*1.7f,t=noise(),f=noise(),k1=noise(),k2=noise();
  if(n.z<-.12f||p.x<0||p.y<0||p.x>=w||p.y>=w)continue;
  if(depth[int(p.y)*w+int(p.x)]>p.z+.06)continue;
  V tint=blend(blend(q[0].c,q[1].c,a),blend(q[U+1].c,q[U+2].c,a),b);
  float tuft=sin(.23f*(i+3*j))*.05+sin(.66f*i-j*.426f)*.042f;
  V c=tint*(.99f+t*.16f+tuft);
  float length=fur*(1+.46f*f);
  V delta=V((n.x*.76f+k1*.78f)*zoom,(-n.y*.76f+.24f+k2*.77f)*zoom,n.z*.79f+.16f)*length;
  int steps=1+int(max(abs(delta.x),abs(delta.y))*1.15f);
  for(int l=0;l<=steps;l++){
   float r=float(l)/steps;
   V u=p+delta*r;
   u.z+=.0015f;
   dot(int(u.x),int(u.y),u.z,c*(.91f+.17f*r));
  }
 }
}
void ball(V pos,V rad,V col,float fuzz=0,int hairs=0,M axis={},int style=0,int obj=1,int res=42){
 surface([&](float a,float b){
   float t=(a-.5f)*2*pi,f=asinf(2*b-1);
   V e={sinf(t)*cosf(f),sinf(f),cosf(t)*cosf(f)};
   V pt=pos+axis(rad.by(e));
   V n=axis(V(e.x/rad.x,e.y/rad.y,e.z/rad.z).unit());
   return Pt{pt,n,col};
 },res,res/2,fuzz,hairs,style,obj);
}
template<class F> void tube(F fun,V col,float fuzz=0,int hairs=0,int style=0,int obj=1,int res=36){
 surface([&](float a,float b){
  float t=(b-.5f)*2*pi;
  auto v=fun(a);V dir=(fun(min(1.f,a+.002f)).first-fun(max(0.f,a-.002f)).first).unit();
  V up=(abs(dir.z)<.9? Z:Y).cross(dir).unit(),fr=dir.cross(up);
  V n=up*sinf(t)+fr*cosf(t);
  return Pt{v.first+n*v.second,n,col};
 },res,18,fuzz,hairs,style,obj);
}
using Seg=pair<V,float>;
void limb(V a,V b,float rad,V col,float fuzz,int num){
 V mid=(a+b)*.5,dir=(b-a).unit(),x=dir.cross(Z).unit();
 if(x.dot(x)<.1)x=dir.cross(X).unit();
 ball(mid,{rad,.5f*sqrtf((b-a).dot(b-a))+rad*.39f,rad},col,fuzz,num,{x,dir,x.cross(dir)},0,0,42);
}
void draw(float* a,int theme,bool arm){
 float innerL=(a[0]-100)/32,outerL=(100-a[1])/54,innerR=(a[2]-100)/32,outerR=(100-a[3])/54;
 float smL=(90-a[4])/46,smR=(a[5]-120)/40,open=sat((a[6]-40)/120);
 float up=(a[9]-75)*deg*1.72f,side=(a[10]-90)*deg*1.42f;
 serial=0;
 zoom=w*(arm?.251f:.382f);center=w*(arm?.368f:.483f);
 V backgrounds[]={{255,225,176},{185,226,217},{247,208,188},{212,224,240},{244,226,195},{218,214,239}};
 V bg=backgrounds[theme%6];
 depth.assign(w*w,-10);pixels.resize(w*w);
 for(int j=0;j<w;j++)for(int i=0;i<w;i++){
  float u=i*1.f/w,v=j*1.f/w;
  pixels[j*w+i]=bg*(1.003f-.07f*v-.054f*(sq(u-.5f)+sq(v-.36f)))+V(21,22,19)*sat(1-2.5*(sq(u-.45f)+sq(v-.33f)));
 }
 R=yaw(side)*pitch(up);
 ctr=R(V(0,.24f,.01f))-V(0,.24f,0);
 // Chest and shoulder articulation
 V jacket={42,126,118};
 ball({0,arm?-1.95f:-1.43f,-.19},{.71,arm?1.29f:.72f,.49},jacket,.008,7000,{},0,0,52);
 for(int h:{-1,1}){
   float s=h;V shoulder={s*.61f,-1.095f,-.18f};
   int base=h>0?11:15;
   M armRot=rot(s*a[base+1])*pitch(a[base]);
   V elbow=shoulder+armRot(V(0,-.61,.015));
   V hand=elbow+(armRot*rot(s*a[base+2])*pitch(a[base+3]))(V(0,-.56,.07));
   limb(shoulder,elbow,.176,jacket,0,0);
   limb(elbow,hand,.146,coat2,.022,4600);
   ball(hand,{.187,.208,.18},coat2,.024,4800,{},0,0);
   ball(hand+V(-s*.14,.02,.05),{.073,.111,.095},coat,.016,1600,{},0,0);
   tube([&](float t)->Seg{return {{s*(1-t)*.463f,-.91f-.30f*t,.215f+.142f*t},.03f};},{250,212,127},0,0,0,0);
 }
 for(float y:{-1.35f,-1.56f,-1.77f})ball({0,y,.306},{.044,.044,.025},{239,186,89},0,0,{},2,0);
 // ears
 for(int h:{-1,1}){
  float s=h,fold=h==1?(110-a[7])/50:(a[8]-50)/50;
  V p={s*(.797f+.087f*fold),.702f-.21f*fold,-.077f-.195f*fold};
  M ear=yaw(s*(.41f+.36f*fold))*rot(-s*(.69f+fold*.83f));
  ball(p,{.322,.354,.176},coat,.029,17500,ear);
  ball(p+ear(V(0,0,.102)),{.222,.236,.107},{114,59,39},.016,5800,ear);
  ball(p+ear(V(0,-.025,.143)),{.186,.195,.087},{191,113,75},.014,4700,ear);
 }
 // Main fur
 surface([&](float a,float b){
   float t=(a-.5)*2*pi,y=2*b-1,r=sqrtf(max(0.f,1-y*y)),x=sinf(t)*r,z=cosf(t)*r;
   V n={x,y,z};V pos={x*(1-.108f*y),y*.955f,z*.815f};
   float blaze=abs(x)<.13f*sat((.805f-y)*3.7f)+.015f*sinf(21*y)&&y>.38f&&y<.81f&&z>.05f;
   V tone=blend(coat,coat2,.38f+.28f*y+.13f*sinf(18*x)*sinf(17*y));
   if(blaze)tone=warm;
   return Pt{pos,n,tone};
 },136,96,.023,149000);
 // soft cream mask, sharp high arch
 for(int h:{-1,1}){
   float s=h;
   ball({.295f*s,.052f,.592f},{.453,.51,.247},warm,.014,30000,yaw(s*.22f)*rot(-s*.07));
 }
 ball({0,-.058,.643},{.369,.593,.204},warm,.015,14000);
 // muzzle & articulated jaw
 float wid=.351f+.041f*(smL+smR)+.024f*open;
 auto line=[&](float x){
   float u=x/wid,sm=lerp(smR,smL,.5f+.5f*u);
   return -.466f+.116f*sm*u*u+.024f*expf(-98*x*x);
 };
 auto gap=[&](float x){
   float u=abs(x/wid);
   return (.032f+.176f*open)*powf(max(0.f,1-u*u),.73f);
 };
 auto lipz=[&](float x){return 1.031f-.77f*x*x;};
 // lower chin
 ball({0,-.475f-.104f*open,.667f},{.462f,.251f,.293f},snout,.014,23000);
 for(float side:{-1.f,1.f})ball({.186f*side,-.305f,.81f},{.292f,.195f,.184f},snout,.013,15900);
 surface([&](float a,float b){
   float u=2*a-1,x=u*wid;
   float z=lipz(x);
   float v=sin(pi*b);
   return Pt{{x,line(x)-gap(x)*b,z+.006f-v*.019f},V(u*.55f,.1f,1).unit(),V(48,22,24)*(1-.34f*v)};
 },72,20,0,0);
 surface([&](float a,float b){
   float u=2*a-1,x=u*wid*.79f;
   float t=(1-u*u)*(.11f+.25f*open);
   float v=1-t*(1-b);
   return Pt{{x,line(x)-gap(x)*v,lipz(x)+.009f-sinf(pi*v)*.018f},V(u*.3f,.1f,1).unit(),V(164,66,65)*(.72f+.22f*b)};
 },54,10,0,0);
 for(int h:{-1,1}){
   float s=h;
   surface([&](float a,float b){
     float u=sin(a*pi*.5f),x=s*u*(wid+.043f);
     float z=lipz(x);
     float ang=b*2.68f;
     V p={x,line(x)+.004f+(.177f+.003f*u)*sinf(ang)*sqrtf(max(.0f,1-u*u)),z+.067f*sinf(ang)-.186f*(1-cosf(ang))-.056f*powf(u,8)-.013f*expf(-60*x*x)};
     V n=V(x*1.9f,sinf(ang-.38f),cosf(ang-.38f)).unit();
     return Pt{p,n,snout*(.86f+.12f*sat(b*4))};
   },44,30,.013,11500);
 }
 surface([&](float a,float b){
  float u=2*a-1,x=u*wid;
  float ang=b*2.55f;
  float m=max(0.f,1-u*u);
  return Pt{{x,line(x)-gap(x)-.122f*sinf(ang)*sqrtf(m),lipz(x)+.003f+.021f*sinf(ang)-.162f*(1-cosf(ang))},V(x*1.9f,-sinf(ang),cosf(ang)).unit(),snout*.94f};
 },64,22,.012,12800);
 tube([&](float t)->Seg{return {{0,lerp(-.239,line(0),t),1.041f+.012f*sinf(pi*t)},.011f};},brown);
 // Rounded triangular nose
 surface([&](float a,float b){
   float t=a*2*pi,y=2*b-1,r=sqrtf(max(0.f,1-y*y)),x=sinf(t)*r,z=cosf(t)*r;
   return Pt{{.172f*x*(1+.32f*y),-.209f+.124f*y,1.018f+z*.119f},V(.8f*x,y-.19f,z).unit(),V(57,38,32)};
 },64,40,.003,5700,2);
 for(int h:{-1,1}){
   float s=h,inner=h==1?innerL:innerR,outer=h==1?outerL:outerR;
   V eye={s*.302f,.058,.837};
   ball(eye-V(0,.002,.025),{.103,.111,.068},{115,67,38},.012,2200);
   ball(eye,{.091,.102,.070},iris,0,0,{},1);
   ball(eye+V(-.024,.035,.062),{.021,.021,.012},{252,248,223},0,0,{},0,1,20);
   ball(eye+V(.028,.008,.066),{.009,.009,.008},{232,214,188},0,0,{},0,1,16);
   // eyebrows tapered at both ends, independent motors
   auto arch=[=](float t)->Seg{
     float x=s*(.061f+.53f*t),y=.354f+lerp(.152f*inner,.150f*outer,t)+(.090f+.012f*(outer-inner))*sinf(t*pi);
     float z=.89f-.48f*x*x-.23f*y*y;
     float r=(.084f-.021f*t)*sqrtf(sat(t*5)*sat((1-t)*4.6f))+.001f;
     return {{x,y,z},r};
   };
   tube([&](float t)->Seg{auto pt=arch(t);pt.first=pt.first-V(0,.041,.056);pt.second*=.97;return pt;},V(154,100,62),.009,1500);
   tube(arch,brow,.022,12500,0,1,52);
 }
}
int example(int argc,char** argv){
 float a[19]={68,46,132,81,76,160,69,102,56,78,87};
 if(argc>1)w=atoi(argv[1]);
 if(argc>2)for(int i=0;i<11;i++)a[i]=atof(argv[i+2]);
 draw(a,0,false);
 ofstream out("test.ppm",ios::binary);out<<"P6\n"<<w<<" "<<w<<"\n255\n";
 for(V c:pixels)for(float v:{c.x,c.y,c.z})out.put((unsigned char)clamp(v,0.f,255.f));return 0;
}
struct RGB {byte_t r,g,b;};
int hashcol(RGB c){return (int(c.r>>2)<<12)|(int(c.g>>2)<<6)|int(c.b>>2);}
struct Clip {
 int side,theme,arms;
 vector<vector<RGB>> frames;
 vector<int> delays;
 vector<int> hist=vector<int>(262144);
 void add(float* a,int delay){
  w=side*2;
  draw(a,theme,arms);
  vector<RGB> f(side*side);
  for(int y=0;y<side;y++)for(int x=0;x<side;x++){
   V *ptr=&pixels[(2*y)*w+2*x];
   V v=(ptr[0]+ptr[1]+ptr[w]+ptr[w+1])*.25f;
   RGB c={(byte_t)clamp(v.x,0.f,255.f),(byte_t)clamp(v.y,0.f,255.f),(byte_t)clamp(v.z,0.f,255.f)};
   f[y*side+x]=c;hist[hashcol(c)]++;
  }
  frames.push_back(std::move(f));delays.push_back(delay);
 }
 void write(string name,int best){
  vector<V> pal,cols;
  vector<float> cnt;
  vector<vector<int>> boxes(1);
  for(int k=0;k<262144;k++)if(hist[k]){
   boxes[0].push_back(cols.size());
   cols.emplace_back((k>>12)*4+2,((k>>6)&63)*4+2,(k&63)*4+2);
   cnt.push_back(powf(hist[k],.68f));
  }
  auto mean=[&](int i){
    V m;float ct=0;
    for(int k:boxes[i]){m=m+cols[k]*cnt[k];ct+=cnt[k];}
    return m*(1/max(ct,1.f));
  };
  auto variance=[&](int i){
   V m=mean(i),v;
   for(int k:boxes[i]){V d=cols[k]-m;v=v+d.by(d)*cnt[k];}
   return v;
  };
  vector<V> var={variance(0)};
  while(boxes.size()<255){
   int which=0;float mx=0;V dir;
   for(int i=0;i<boxes.size();i++){
    V v=var[i];
    float m=max({v.x,v.y,v.z});
    if(m>mx&&boxes[i].size()>1){which=i;mx=m;dir=v.x==m?X:v.y==m?Y:Z;}
   }
   if(!mx)break;
   float mid=mean(which).dot(dir);
   vector<int> a,b;
   for(int k:boxes[which])(cols[k].dot(dir)<mid?a:b).push_back(k);
   if(a.empty()||b.empty())break;
   boxes[which]=std::move(a);boxes.push_back(std::move(b));var[which]=variance(which);var.push_back(variance(boxes.size()-1));
  }
  ColorMapObject *map=GifMakeMapObject(256,nullptr);
  for(int i=0;i<boxes.size();i++){
   V k=mean(i);pal.push_back(k);
   map->Colors[i]={(byte_t)k.x,(byte_t)k.y,(byte_t)k.z};
  }
  vector<byte_t> table(262144);
  for(int k=0;k<262144;k++)if(hist[k]){
   float best=1e8;V c((k>>12)*4+2,((k>>6)&63)*4+2,(k&63)*4+2);
   for(int j=0;j<pal.size();j++){
    V d=c-pal[j];float err=d.dot(d);
    if(err<best){table[k]=j;best=err;}
   }
  }
  int err;
  GifFileType *file=EGifOpenFileName((name+".gif").c_str(),false,&err);
  if(!file)throw runtime_error("gif open");
  EGifSetGifVersion(file,true);
  EGifPutScreenDesc(file,side,side,8,0,map);
  EGifPutExtensionLeader(file,APPLICATION_EXT_FUNC_CODE);
  EGifPutExtensionBlock(file,11,"NETSCAPE2.0");byte_t sub[3]={1,0,0};
  EGifPutExtensionBlock(file,3,sub);EGifPutExtensionTrailer(file);
  vector<byte_t> last(side*side,255),c(side*side);
  for(int j=0;j<frames.size();j++){
   int xa=side,xb=0,ya=side,yb=0;
   for(int y=0;y<side;y++)for(int x=0;x<side;x++){
    int idx=y*side+x,ci=table[hashcol(frames[j][idx])];
    if(last[idx]==ci)c[idx]=255;
    else{
     c[idx]=ci;last[idx]=ci;
     xa=min(xa,x);xb=max(xb,x);ya=min(ya,y);yb=max(yb,y);
    }
   }
   if(xa>xb)xa=ya=xb=yb=0;
   byte_t block[4]={5,(byte_t)delays[j],(byte_t)(delays[j]>>8),255};
   EGifPutExtension(file,GRAPHICS_EXT_FUNC_CODE,4,block);
   EGifPutImageDesc(file,xa,ya,xb-xa+1,yb-ya+1,false,nullptr);
   for(int y=ya;y<=yb;y++)if(EGifPutLine(file,&c[y*side+xa],xb-xa+1)==GIF_ERROR)throw runtime_error("gif write");
  }
  EGifCloseFile(file,&err);GifFreeMapObject(map);
  ofstream out(name+".ppm",ios::binary);out<<"P6\n"<<side<<" "<<side<<"\n255\n";
  out.write((char*)frames[best].data(),frames[best].size()*3);
 }
};
int main(int argc,char** argv){
 if(argc<2)return example(argc,argv);
 string dest;int s,theme,arms,n,peak;
 ifstream stream(argv[1]);
 while(stream>>dest>>s>>theme>>arms>>n>>peak){
  Clip clip{s,theme,arms};
  for(int i=0;i<n;i++){
   float a[19];int delay;
   stream>>delay;
   for(float&v:a)stream>>v;
   if(!stream)throw runtime_error("input");
   clip.add(a,delay);
  }
  clip.write(dest,peak);
  cout<<dest<<" "<<n<<endl;
 }
}
