from pathlib import Path
a=Path('rig.cpp').read_text().split('int main(')[0]
a=a.replace("if(last[idx]==ci)c[idx]=255;","""bool near=(last[idx]==ci);
    if(last[idx]!=255&&!near){
     V err=pal[last[idx]]-pal[ci];
     near=err.dot(err)<900.f;
    }
    if(near)c[idx]=255;""")
a=a.replace('boxes.size()<255','boxes.size()<158')
a+="""
int main(int argc,char** argv){
 int width=atoi(argv[2]);Clip c{width,0,0};
 ifstream in(argv[1]);string dest;int side,theme,arms,n,key;
 in>>dest>>side>>theme>>arms>>n>>key;
 int kept=0;
 for(int i=0;i<n;i++){
  int delay;float trash;in>>delay;
  for(int j=0;j<19;j++)in>>trash;
  vector<RGB> rgb(width*width);
  if(fread(rgb.data(),3,width*width,stdin)!=width*width)throw runtime_error("short stream");
  if(i>1&&i%3==2&&delay<=11&&i!=key&&i+1<n){c.delays.back()+=delay;continue;}
  for(auto &p:rgb)c.hist[hashcol(p)]++;
  c.frames.push_back(std::move(rgb));c.delays.push_back(delay);if(i==key)kept=c.frames.size()-1;
 }
 c.write(dest,kept);
}
"""
Path("light.cpp").write_text(a)
