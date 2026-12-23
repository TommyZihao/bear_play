const localKey='__LOCAL_KEY__',online=location.hostname==='127.0.0.1'&&!localKey.startsWith('__');
const liveBase='http://127.0.0.1:61312/';
const sharePath=(id,poster=false)=>url('share/'+id+(poster?'.jpg':'.gif'));
const cardPath=id=>url('share/card'+id+'.png');
const pick='C001 C002 C003 C004 C005 S003 C007 S001 M001 C006 B101 B502 B045 B051 B221 B224 C008 C019 S015 S016 C011 C020 B007 M003 S007 S006 C010 M002 B501 R013 R018 R025 B121 B503 S002 S004 S005 C014 C021'.split(' ');
const panda=t=>t.actor?.includes('熊猫头')||['M008','M009'].includes(t.id);
const early=['M001','M002','M003','M006','M009'];
const classic=t=>t.classic||early.includes(t.id);
const rank=t=>pick.includes(t.id)?pick.indexOf(t.id):t.classic?50:t.id[0]==='M'&&!early.includes(t.id)?200:100;
let job='',pulse,waiting=false;
const send=async(op,k='',id=job)=>{
 const res=await fetch('/control',{method:'POST',headers:{'Content-Type':'application/json','X-Gallery':localKey},body:JSON.stringify([op,k,id]),keepalive:op==='stop',signal:AbortSignal.timeout(op==='copy'?8000:1900)});
 const obj=await res.json();if(!res.ok)throw Error(obj.error||'操作未完成');return obj;
};
function notice(text){
 const node=D.open?$('msg'):$('feedback');if(node)node.textContent=text
}
async function copyGif(k){
 try{notice('正在复制…');notice((await send('copy',k)).message)}catch(e){notice('复制失败，请下载图片后拖入微信。')}
}
function buttons(){
 D.querySelectorAll('[data-robot]').forEach(b=>b.disabled=!!job||!$('allow').checked);
 if($('halt'))$('halt').hidden=!job;
 if($('allow'))$('allow').disabled=!!job;
 D.querySelectorAll('[data-a],#before,#after,#go').forEach(b=>b.disabled=!!job);
}
function clearJob(){clearInterval(pulse);job='';waiting=false;buttons()}
function halt(){
 if(!job)return;
 const id=job;clearJob();notice('已请求停止，等待回执');
 send('stop','',id).then(async res=>{
 for(let i=0;res.active&&i<14;i++){await new Promise(ok=>setTimeout(ok,200));res=await send('beat','',id)}
 if(!job)notice(res.active?'请现场确认已停止':res.message)
 }).catch(()=>{if(!job)notice('请现场确认小熊已停止')})
}
async function run(k){
 if(job||!online||!D.open||document.hidden||!$('allow').checked)return;
 clearTimeout(timer);auto=false;$('go').textContent='连演 '+(pos+1)+' / '+r.length;
 const id=job=crypto.randomUUID();buttons();notice('正在连接小熊…');
 try{
  const state=await send('play',k,id);
  if(job!==id){send('stop','',id).catch(()=>{});return}
  notice(state.message);
  pulse=setInterval(async()=>{
   if(waiting||job!==id)return;
   if(document.hidden||!D.open){halt();return}
   waiting=true;
   try{const s=await send('beat','',id);if(job===id){notice(s.message);if(!s.active)clearJob()}}
   catch(e){if(job===id)halt()}
   finally{waiting=false}
  },300)
 }catch(e){if(job===id){clearJob();notice(e.message+'，请检查本机图库服务。')}}
}
function controlBar(t){
 if(!t.joined)return '';
 const save=t.freeze?'<a href="'+cardPath(t.id)+'" download="'+t.id+'-'+title(t)+'.png">下载对照图</a>':'<a href="'+sharePath(t.id)+'" download="'+t.id+'-'+title(t)+'.gif">下载合成 GIF</a>';
 const copy=online?'<button class="on" id="copy">复制'+(t.freeze?'对照图':' GIF ')+'到微信</button>':'<a class="goLive" href="'+liveBase+'#'+t.id+'">到本机版复制或复现 ↗</a>';
 const help=t.id==='B101'?'<p class="smirk">待复拍 · 单边挑嘴　闭嘴，右嘴角上挑、左嘴角下压。上方为原版实拍。</p>':'';
 const replay=!online?'':('<div class="cue"><label><input id="allow" type="checkbox" '+(armed?'checked':'')+'> 已开机、站稳，头颈周围留空，有人看护</label><button data-robot="'+t.id+'">'+(t.freeze?'摆这个表情 · 4 秒':t.id[0]==='R'?'复现头部片段':'实机复现')+'</button>'+(t.id==='B101'?'<button data-robot="B101X">试单边挑嘴</button>':'')+'<button id="halt" hidden>立即停止 · Esc</button></div>');
 return '<div class="shareRow">'+copy+save+'</div>'+help+replay+'<div id="msg" role="status">'+(online?'只动头部，完成后回正。关闭详情或切出页面将中断动作。':'离线版可保存图片。复制和复现需先双击「打开实拍图库.command」。')+'</div>'
}
let armed=false;
function bindControls(t){
 if($('copy'))$('copy').onclick=()=>copyGif(t.id);
 if(!$('allow'))return;
 $('allow').onchange=()=>{armed=$('allow').checked;buttons()};
 D.querySelectorAll('[data-robot]').forEach(b=>b.onclick=()=>run(b.dataset.robot));
 $('halt').onclick=halt;buttons()
}
window.addEventListener('pagehide',halt);
document.addEventListener('visibilitychange',()=>{if(document.hidden){halt();armed=false}});
D.addEventListener('cancel',e=>{if(job){e.preventDefault();halt()}});
function galleryTop(){
 const copy=online?'<button id="copyAll">复制全机位轻量版</button>':'<a class="goLive" href="'+liveBase+'">打开本机版 ↗</a>';
 $('vault').innerHTML='<div><b>原实拍合集</b><span>571 个实拍画面，6 秒循环</span></div><div class="wallLinks">'+copy+
 [['pocket','全机位轻量版','1.72 MB'],['mini','298 段轻量版','1.54 MB'],['wall','298 段合集','27.9 MB'],['all','571 个机位画面','53 MB']].map(([k,v,w])=>'<a href="'+sharePath(k)+'" download="毛眉齐-'+v+'.gif">'+v+' <small>'+w+' ↓</small></a>').join('')+'</div>';
 $('feedback').textContent=online?'点开卡片即可复制对照图或 GIF。实机复现只动头部，浏览时不会连接小熊。':'下载后可将文件直接拖进微信。要复制或复现，请双击文件夹里的「打开实拍图库.command」。';
 if($('copyAll'))$('copyAll').onclick=()=>copyGif('pocket');
}
