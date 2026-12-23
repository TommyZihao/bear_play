'use strict';
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const shape={
 love:'M20.8 5.8a5.5 5.5 0 0 0-7.8 0l-1 1-1-1a5.5 5.5 0 0 0-7.8 7.8L12 22l8.8-8.4a5.5 5.5 0 0 0 0-7.8Z',
 play:'M6 4l14 8-14 8Z', still:'M5 4h5v16H5zM14 4h5v16h-5z',
 back:'M15 5l-7 7 7 7',next:'M9 5l7 7-7 7',down:'M5 9l7 7 7-7',up:'M5 15l7-7 7 7',
 star:'M12 1C13.6 9 15 10.4 23 12 15 13.5 13.4 15 12 23 10.5 15 9 13.6 1 12 9 10.4 10.4 9 12 1Z',
 close:'M5 5l14 14M19 5L5 19',get:'M12 2v13m-5-5 5 5 5-5M4 16v5h16v-5',
 glass:'M17.5 10.5a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5L21 21', film:'M3 6h14v13H3zM7 3h14v12M8 10l4 2.5L8 15z',
 game:'M4 4h16v16H4zM8 8h.2M16 16h.2M12 12h.2M8 16h.2M16 8h.2',
 redo:'M4 4v6h6M4.5 10a8 8 0 1 1 1 7', go:'M5 12h14M13 6l6 6-6 6',
 stop:'M5 5h14v14H5z'
};
function ico(key){return '<svg aria-hidden="true" viewBox="0 0 24 24" class="'+key+'" fill="'+(['stop','play','still','star'].includes(key)?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+shape[key]+'"/></svg>'}
function esc(v){return String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')}
const byId=new Map(DATA.map(t=>[t.id,t])),ids=DATA.map(t=>t.id);
const byType=c=>DATA.filter(t=>t.id[0]===c).map(t=>t.id);
const banks={B:byType('B'),S:byType('S'),M:byType('M'),A:DATA.filter(t=>t.arm).map(t=>t.id+'-arm')};
const tabs={B:'头部表情',S:'明星对照',M:'梗图模仿',A:'上肢排练',F:'我的收藏'};
const intro={B:'',S:'左边是静态参考图，右边是小熊。按眉峰、嘴角、开口和头部朝向编排动作。人物标签沿用素材来源，部分图带原字幕。',M:'左边保留原梗，右边看毛眉齐接戏。点进卡片可以逐拍对照。',A:'从头部表情中选出 63 组，加上 10 种手势。打开详情可以切换纯头部版本。上肢仅作动画预演。',F:'按收藏的先后顺序连演。收藏仅保存在本浏览器中。'};
const home={F:100,G:100,W:100,S:100,A:90,U:120,M:40,E:110,X:50,D:75,P:90};
const joints={F:['左内眉',50,140],G:['左外眉',30,170],W:['右内眉',50,140],S:['右外眉',30,170],A:['左嘴角',30,140],U:['右嘴角',60,170],E:['左耳',50,110],X:['右耳',50,110],D:['俯仰',60,95],P:['偏航',50,130],M:['张嘴',40,160]};
const picks=[
['B101','右眉抬起，左眉慢半拍压下。头轻轻一转，右边嘴角悄悄勾起来。'],
['B005','两边眉毛拧向相反方向，左耳突然软下来。刚转过头，就把笑意藏了回去。'],
['B007','嘴角先咧开，仰头笑出三拍。最后一声收得短，配上鼓掌就像台下的捧场王。'],
['B045','内眉压低，眉尾挑起，头一扭就吼出来。最适合台词里的突然发作。'],
['B051','两条眉毛挤成八字，耳朵垂下来。低头，闭紧嘴，等对方先心软。'],
['B221','一边眉峰先过桥，另一边接住。最后眉心一起提起，活像突然想出坏主意。'],
['B441','皱起眉毛，抿住嘴，左右摇头。最后又看回来，等你再劝一次。'],
['B481','上一拍还在客气，下一拍突然拉下脸。这一小段停顿最适合留给观众笑。']
];
const allKeys=new Set([...ids,...banks.A]), item=k=>byId.get(k.slice(0,4)), arm=k=>k.endsWith('-arm');
const pic=k=>'still/'+k+'.jpg', gif=k=>'gif/'+k+'.gif', motion=(t,k)=>arm(k)?t.arm:t.kind;
const heading=(t,k)=>t.id[0]==='S'?t.actor+' · '+t.title:t.title;
const length=t=>t.playMs/1000;
const secs=t=>length(t).toFixed(1)+' s';
const u=(v)=>Array.from(new Set(v));
const pageSize=12;
let tab='B',category='全部',page=1,deck=[],peek=0,expand=false,actor='',favs=new Set(),manualPlay=!matchMedia('(prefers-reduced-motion: reduce)').matches;
try{favs=new Set(JSON.parse(localStorage.getItem('mmq2026Stars')||'[]').filter(k=>allKeys.has(k)))}catch{}
let toastTimer;
function toast(v){$('#status').textContent=v;$('#status').style.display='block';clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#status').style.display='none',1600)}
function save(k){
 if(favs.has(k))favs.delete(k);else favs.add(k);
 try{localStorage.setItem('mmq2026Stars',JSON.stringify([...favs]))}catch{toast('当前浏览器只能在本次打开期间保存')}
 favUI();
 if(tab==='F')draw();
}
function favUI(){
 $('#collection').classList.toggle('current',tab==='F');$('#collection').innerHTML=ico('love')+'收藏 '+favs.size;
 $$('[data-save]').forEach(el=>{const on=favs.has(el.dataset.save);el.classList.toggle('saved',on);el.setAttribute('aria-pressed',on);el.title=on?'取消收藏':'收藏这段表情';el.setAttribute('aria-label',el.title)})
}
const watch=new IntersectionObserver(list=>list.forEach(v=>{let e=v.target;if(!e.isConnected)return;e.dataset.show=v.isIntersecting?'1':'0';setImage(e)}),{threshold:0,rootMargin:'10px'});
function setImage(img){
 const k=img.dataset.key;
 const on=img.dataset.show==='1'&&manualPlay&&!document.hidden&&!$('dialog[open]');
 clearTimeout(img.start);
 if(on&&!img.closest('#hero')&&img.getAttribute('src')===pic(k)){
  const pos=Array.from($('#grid').children).indexOf(img.closest('.card'));
  img.start=setTimeout(()=>{if(img.isConnected&&img.dataset.show==='1'&&manualPlay&&!document.hidden&&!$('dialog[open]'))img.src=gif(k)},1250+210*(pos%4));
  return
 }
 const src=on?gif(k):pic(k);
 if(img.getAttribute('src')!==src)img.src=src
}
function activeImgs(){$$('img[data-key]').forEach(setImage)}
function observe(){watch.disconnect();$$('img[data-key]').forEach(el=>watch.observe(el))}
document.addEventListener('visibilitychange',activeImgs);
function cine(k){return '<img decoding="async" data-key="'+k+'" src="'+pic(k)+'" alt="'+esc(item(k).title)+' · 小熊 3D 预演">'}
function hero(){
 const [key,note]=picks[peek],t=item(key);
 $('#hero').innerHTML=tab!=='B'||category!=='全部'||page!==1||$('#query').value.trim()?'':`
 <div class="copy"><div class="kicker">${ico('star')} 导演精选 <i></i> 0${peek+1} / 08</div>
 <h1>${t.title}</h1><p>${note}</p>
 <div class="herobuttons"><button class="primary" data-open="${key}">${ico('play')}看动作分解</button>
 <button class="circle" data-peek="-1" aria-label="上一条精选">${ico('back')}</button><button class="circle" data-peek="1" aria-label="下一条精选">${ico('next')}</button></div></div>
 <button aria-label="放大${t.title}" class="stage" data-open="${key}">${cine(key)}</button>
 <div class="stars">${ico('star').repeat(4)}</div>`;
}
function goTab(c){
 tab=c;category='全部';actor='';page=1;expand=false;$('#query').value='';
 $('#nav').innerHTML=Object.keys(banks).map(x=>'<button data-tab="'+x+'" aria-current="'+(x===tab?'page':'false')+'" class="'+(x===tab?'active':'')+'">'+tabs[x]+' <small>'+banks[x].length+'</small></button>').join('')+'<button id="history">实拍回放 <small>17</small></button>';
 $('#libname').textContent=c==='B'?'头部表情库':tabs[c];
 $('#desc').textContent=intro[c];$('#query').placeholder=c==='S'?'搜明星、表情、编号':'搜表情、动作、编号';
 draw();window.scrollTo(0,0)
}
const groupOf=k=>arm(k)?item(k).arm:item(k).group;
function filters(){
 const all=tab==='F'?[...favs]:banks[tab];
 let cats=tab==='B'?['精选','邪魅','大笑','浅笑','坏笑','生气','委屈','波浪眉','点头','摇头','反转']:tab==='S'?['周星驰','赵本山','憨豆','沈腾','成龙','金凯瑞']:tab==='F'?Object.values(tabs).slice(0,4):[];
 if(tab!=='F')cats.push(...all.map(groupOf));
 cats=u(['全部',...cats]);
 let limit=tab==='B'?12:tab==='S'?7:12;
 let shown=expand?cats:cats.slice(0,limit);
 if(!shown.includes(category))shown.push(category);
 const options=tab==='S'?'<select id="people" aria-label="按来源人物筛选"><option value="">全部人物</option>'+u(all.map(k=>item(k).actor)).sort((a,b)=>a.localeCompare(b,'zh')).map(t=>'<option '+(actor===t?'selected':'')+'>'+esc(t)+'</option>').join('')+'</select>':'';
 $('#categories').innerHTML=shown.map(g=>'<button data-cat="'+esc(g)+'" class="chip '+(g===category&&!actor?'on':'')+'">'+(g==='精选'?ico('star'):'')+esc(g)+'</button>').join('')+
 (cats.length>limit?'<button class="chip more" id="more">'+(expand?'收起':tab==='S'?'按表情':'更多')+ico(expand?'up':'down')+'</button>':'')+options;
 const q=$('#query').value.trim().toLowerCase();
 const good=k=>{const t=item(k);return (!actor||t.actor===actor)&&(category==='全部'||(category==='精选'?picks.some(p=>p[0]===k):tab==='F'?tabs[arm(k)?'A':k[0]]===category:category===groupOf(k)||category===t.actor))&&[t.title,t.kind,t.group,k,t.actor||'',arm(k)?t.arm:'',t.actor==='憨豆'?'罗温 艾金森':''].join(' ').toLowerCase().includes(q)};
 deck=(tab==='B'&&category==='精选'?picks.map(p=>p[0]):all).filter(good);
}
function refCrop(t,full=false){
 if(full||!t.rect)return '<span class="refcrop full"><img loading="lazy" src="'+t.ref+'" alt="静态参考"></span>';
 let [a,b,c,d]=t.rect,[w,h]=t.size;
 let side=Math.min(w,h,Math.max((c-a)*w,(d-b)*h)*1.57);
 let x=Math.min(w-side,Math.max(0,(a+c)*w/2-side/2)),y=Math.min(h-side,Math.max(0,(b+d)*h/2-side*.47));
 return '<span class="refcrop"><img loading="lazy" src="'+t.ref+'" alt="静态表情参考" style="width:'+w/side*100+'%;left:'+(-x/side*100)+'%;top:'+(-y/side*100)+'%"></span>'
}
function card(k){
 const t=item(k),ref=t.ref?refCrop(t,k[0]==='M'):'',starred=picks.some(p=>p[0]===t.id);
 let name=heading(t,k);
 return `<article class="card"><button data-open="${k}" class="open" aria-label="查看 ${esc(name)}">
 <span class="image">${ref}${cine(k)}</span>
 ${ref?'':'<span class="smalltag">'+(starred?ico('star'):'')+esc(arm(k)?t.arm:t.group)+'</span>'}
 <span class="info"><span class="cardTitle">${esc(name)}</span><span class="line2"><span><span class="serial">${t.id}</span> · ${t.kind}</span><span class="time">${secs(t)}</span></span></span>
 </button><button data-save="${k}" class="heart">${ico('love')}</button></article>`
}
function draw(){
 filters();const n=deck.length,pages=Math.ceil(n/pageSize);page=Math.max(1,Math.min(page,pages));hero();
 $('#counter').innerHTML=n?'共 <strong>'+n+'</strong> 组　·　第 '+page+' / '+pages+' 页':'未找到表情';
 $('#viewinfo').textContent=tab==='S'||tab==='M'?'静态参考图　 /　 小熊 GIF':'3D 预演　·　分拍可看';
 $('#freeze').innerHTML=ico(manualPlay?'still':'play')+(manualPlay?'定格':'动起来');
 $('#run').disabled=!n;$('#run').innerHTML=ico('film')+'连演';
 $('#grid').className=(tab==='S'||tab==='M')?'pairs':tab==='F'?'mixed':'';
 $('#grid').innerHTML=deck.slice((page-1)*pageSize,page*pageSize).map(card).join('')||'<section class="empty"><h3>'+(tab==='F'&&!favs.size?'还没收藏表情':'没有匹配的表情')+'</h3><p>'+(tab==='F'&&!favs.size?'点一下卡片上的爱心，把喜欢的表情排成一场戏。':'尝试换个关键词，或清空分区筛选。')+'</p><button data-tab="'+(tab==='F'&&!favs.size?'B':tab)+'" class="tool solid">'+(tab==='F'&&!favs.size?'去挑表情':'清空筛选')+'</button></section>';
 const pg=(p,label,aria)=>'<button data-page="'+p+'" aria-label="'+aria+'" '+(p<1||p>pages?'disabled':'')+' class="'+(p===page?'active':'')+'">'+label+'</button>';
 let dots=[],prev=0;
 for(let j=1;j<=pages;j++){if(j>1&&j<pages&&Math.abs(page-j)>1)continue;if(j-prev>1)dots.push('…');dots.push(pg(j,j,'第 '+j+' 页'));prev=j}
 $('#pages').innerHTML=pages<2?'':pg(page-1,ico('back'),'上一页')+dots.join('')+pg(page+1,ico('next'),'下一页');
 if(tab==='F'&&deck.length){
  $('#desc').innerHTML=intro.F+' <button id="exportShelf">导出筛选结果的工作台定格 ↗</button>';
  $('#exportShelf').onclick=()=>boardFile(deck.map(item),'毛眉齐收藏-原工作台定格')
 }else $('#desc').textContent=intro[tab];
 favUI();observe()
}
$('#query').oninput=()=>{page=1;draw()};
$('#categories').onchange=e=>{actor=e.target.value;category='全部';page=1;draw()};
$('#freeze').onclick=()=>{manualPlay=!manualPlay;$('#freeze').innerHTML=ico(manualPlay?'still':'play')+(manualPlay?'定格':'动起来');activeImgs()};
$('#collection').onclick=()=>goTab('F');$('#home').onclick=()=>goTab('B');
$('#mag').innerHTML=ico('glass');$('#quiz').innerHTML=ico('game')+'猜表情';
document.addEventListener('click',e=>{
 const el=e.target.closest('button');if(!el)return;
 const d=el.dataset;
 if(d.tab)goTab(d.tab);
 if(d.peek){peek=(peek+Number(d.peek)+picks.length)%picks.length;hero();observe()}
 if(d.cat){page=1;category=d.cat;actor='';draw();$('#library').scrollIntoView({block:'start'})}
 if(el.id==='history')archiveView();
 if(el.id==='more'){expand=!expand;filters()}
 if(d.page){page=+d.page;draw();$('#library').scrollIntoView()}
 if(d.save)save(d.save);
 if(d.open){if($('#reels').open)$('#reels').close();openClip(d.open)}
 if(d.exit)el.closest('dialog').close()
});

const viewer=$('#viewer'),closeBtn='<button class="circle" aria-label="关闭" data-exit="1">'+ico('close')+'</button>';
let playlist=[],index=0,viewKey='',autoplay=false,seek=-1,serial=0,autoTick,refFull=false;
function openClip(key,run=false){
 playlist=deck.includes(key)?deck.slice():[key];index=playlist.indexOf(key);autoplay=run;
 if(!viewer.open)viewer.showModal();
 activeImgs();showClip(key)
}
$('#run').onclick=()=>{if(deck.length)openClip(deck[(page-1)*pageSize],true)};
function nextClip(dir){index=(index+dir+playlist.length)%playlist.length;showClip(playlist[index])}
function asset(key){return 'steps/'+key+'-'+seek+'.jpg'}
function angles(t,n){
 let q={...home};
 const frame=n<0?t.peak+1:n;
 for(let f of t.frames.slice(0,frame))q=Object.keys(f.targets).length?{...q,...f.targets}:{...home};
 return q
}
function refPanel(t){
 let image='';
 if(t.ref){image=refFull||t.id[0]==='M'?'<img src="'+t.ref+'" alt="静态参考图">':refCrop(t)}
 if(t.photo)image='<img src="'+t.photo+'" class="'+(refFull?'':t.id==='B101'?'board':'shot')+'" alt="参考照片">';
 if(!image)return '';
 const label=t.photo?(t.id==='B101'?'你发的参考图':'上一版实拍定格'):t.id[0]==='M'?'原梗 · 静态图':esc(t.actor)+' · 静态参考';
 return `<div class="panel"><button class="box" id="refswitch" aria-label="切换参考图全景">${image}</button>
 <figcaption>${label}　<a href="${t.ref||t.photo}" target="_blank" rel="noopener">原图 ↗</a></figcaption></div>`
}
function showClip(k){
 clearTimeout(autoTick);viewKey=k;refFull=false;
 const t=item(k),paired=!!(t.photo||t.ref);
 viewer.classList.toggle('wide',paired);
 viewer.innerHTML=`<div class="titlebar"><div class="line"><span class="stamp">${t.id}</span><h2>${esc(heading(t,k))}</h2></div><div class="line"><button class="circle" data-save="${k}">${ico('love')}</button>${closeBtn}</div></div>
 <div class="detail"><section>
 <div class="media">${refPanel(t)}<div class="panel"><div class="box"><img id="screen" alt="小熊动作" src="${pic(k)}"></div>
 <figcaption>毛眉齐 · ${arm(k)?t.arm:'头部预演'}　${secs(t)}</figcaption></div></div>
 <div class="cuearea"><div class="rowhead"><h3>逐拍看动作</h3>
 ${t.arm?'<button id="changeArms" class="switch">'+(arm(k)?'只看头部':'加上'+t.arm)+'</button>':''}</div>
 <div class="framebar"><button class="switch" data-seek="-1">${ico('play')}整段</button><button class="switch" data-seek="0">起势</button>
 ${t.frames.map((f,i)=>'<button data-seek="'+(i+1)+'" class="switch '+(i===t.peak?'top':'')+'">'+(i===t.peak?'亮相':i===t.frames.length-1?'收势':'第 '+(i+1)+' 拍')+'</button>').join('')}</div>
 <div class="note" id="cue"></div></div>
 ${t.ref?'<div class="assets"><a target="_blank" rel="noreferrer" href="'+esc(t.origin)+'">素材来源 ↗</a><a href="'+esc(t.source)+'" target="_blank" rel="noreferrer">图片出处 ↗</a>'+(t.id[0]==='S'?'<button id="fullRef">看完整构图</button>':'')+'</div>':''}
 </section><section><div class="rowhead"><h3 id="phase"></h3><span class="stamp">11 路</span></div>
 <div class="angles" id="readout"></div><p class="note">左右按小熊自身区分。M 为剧场开口角，40° 闭嘴，160° 全开。张嘴前先提嘴角。工作台定格导出亮相帧，M 已反向换算。${arm(k)?'手臂动作仅供看效果，不含实机关节指令。':''}</p>
 <div class="assets"><a href="${gif(k)}" download="${k}-${esc(t.title)}.gif">${ico('get')}保存 GIF</a><button id="json">${ico('get')}头部动作 JSON</button><button id="board" title="导出亮相帧，供原工作台载入">${ico('get')}工作台定格</button></div>
 </section></div>
 <div class="bottom between"><button class="tool" id="prev">${ico('back')}上一组</button>
 <button class="tool solid" id="autoplay"></button><button class="tool" id="next">下一组${ico('next')}</button></div>`;
 $('#prev').disabled=$('#next').disabled=playlist.length<2;
 $('#prev').onclick=()=>nextClip(-1);$('#next').onclick=()=>nextClip(1);
 $('#autoplay').onclick=()=>{autoplay=!autoplay;if(autoplay)showFrame(-1);else autoState()};
 if(t.arm)$('#changeArms').onclick=()=>showClip(arm(k)?t.id:t.id+'-arm');
 if(paired){
  function refClick(){
   $('#refswitch').onclick=()=>{refFull=!refFull;$('#refswitch').parentElement.outerHTML=refPanel(t);if($('#fullRef'))$('#fullRef').textContent=refFull?'放大看脸':'看完整构图';refClick()}
  }
  refClick();if($('#fullRef'))$('#fullRef').onclick=()=>$('#refswitch').click()
 }
 $('#json').onclick=()=>download(t);$('#board').onclick=()=>boardFile([t],t.id+'-'+t.title+'-工作台亮相定格');
 $$('[data-seek]').forEach(el=>el.onclick=()=>{autoplay=false;showFrame(Number(el.dataset.seek))});
 favUI();showFrame(-1);viewer.scrollTop=0
}
function autoState(){
 clearTimeout(autoTick);$('#autoplay').innerHTML=ico(autoplay?'stop':'film')+(autoplay?'停下':'连演')+' '+(index+1)+' / '+playlist.length;
 if(autoplay&&viewer.open&&!document.hidden)autoTick=setTimeout(()=>{if(index+1===playlist.length){autoplay=false;autoState();showFrame(item(viewKey).peak+1)}else nextClip(1)},length(item(viewKey))*1000+30)
}
function showFrame(n){
 const t=item(viewKey);seek=n;
 const show=n<0?t.peak+1:n,f=t.frames[show-1],q=angles(t,n),screen=$('#screen');
 $$('[data-seek]').forEach(el=>el.classList.toggle('on',+el.dataset.seek===n));
 $('#phase').textContent=n<0?'亮相角度':n===0?'自然姿态':n===t.frames.length?'回到自然姿态':'第 '+n+' 拍角度';
 $('#readout').innerHTML=Object.entries(joints).map(([c,[name,min,max]])=>'<div class="angle"><b>'+c+'</b>'+name+'<span>'+q[c]+'°</span><i><span style="width:'+((q[c]-min)*100/(max-min))+'%"></span></i></div>').join('');
 $('#cue').textContent=t.kind+'　·　'+(n<0?'整段循环。选中一拍，查看定格和角度。':!f?'从自然位开始，预留 350 ms。':'过渡 '+f.ms+' ms，停留 '+f.hold+' ms。');
 screen.onload=null;clearTimeout(autoTick);
 if(n===-1){screen.onload=autoState;screen.src=gif(viewKey)+'?run='+(++serial);$('#autoplay').textContent='载入中…'}
 else{screen.src=asset(viewKey);autoState()}
}
function download(t){
 const data={id:t.id,title:t.title,kind:t.kind,unit:'degree',mouth:'M is logical opening, 40 closed and 160 fully open. Existing theatre handles board conversion.',home,peakFrame:t.peak,pose:t.pose,frames:t.frames};
 saveFile(data,t.id+'-'+t.title+'-head');
}
function boardFile(list,name){
 const data={};
 list.forEach(t=>{data[t.id+' '+t.title]={...t.pose,M:200-t.pose.M}});
 saveFile(data,name)
}
function saveFile(data,name){
 const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
 let a=document.createElement('a');a.download=name+'.json';a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),5000)
}
viewer.addEventListener('close',()=>{clearTimeout(autoTick);autoplay=false;viewer.innerHTML='';activeImgs()});
document.addEventListener('visibilitychange',()=>{if(!viewer.open)return;if(document.hidden){clearTimeout(autoTick);autoplay=false;autoState()}});
document.addEventListener('keydown',e=>{
 if(!viewer.open)return;
 if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();nextClip(e.key==='ArrowLeft'?-1:1)}
 if(e.key===' '&&e.target===viewer){e.preventDefault();autoplay=false;showFrame(seek<0?item(viewKey).peak+1:-1)}
});
for(const panel of $$('dialog')){
 panel.addEventListener('click',e=>{if(e.target!==panel)return;const r=panel.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)panel.close()});
 panel.addEventListener('close',activeImgs)
}
let points=0,rounds=[],turn=0;
const game=$('#game');
function shuffle(a){let v=a.slice();for(let i=v.length-1;i>0;i--){let j=Math.floor(Math.random()*(i+1));[v[j],v[i]]=[v[i],v[j]]}return v}
function round(){
 const key=rounds[turn],t=item(key);
 const options=shuffle([key,...shuffle(banks.B.filter(k=>!rounds.includes(k)&&item(k).group!==t.group&&item(k).kind!==t.kind)).slice(0,3)]);
 game.innerHTML=`<div class="titlebar"><h2>猜表情</h2><div class="line"><span class="serial">${turn+1} / 5</span>${closeBtn}</div></div>
 <div class="gamebody"><h3>这段表演的名字是？</h3><img src="${gif(key)}?quiz=${++serial}" alt="待猜表情">
 <div class="choices">${options.map(k=>'<button class="tool" data-pick="'+k+'">'+esc(item(k).title)+'</button>').join('')}</div><div id="result" aria-live="polite">已猜中 ${points} 组</div></div>`;
 $$('[data-pick]').forEach(btn=>btn.onclick=()=>{
  const ok=btn.dataset.pick===key;
  if(ok)points++;
  $$('[data-pick]').forEach(x=>{x.disabled=true;if(x.dataset.pick===key)x.classList.add('hit');else if(x===btn)x.classList.add('miss')});
  $('#result').innerHTML=(ok?'猜对了！':'这段叫「'+esc(t.title)+'」')+'　'+points+' / '+(turn+1)+'　<button class="tool solid" id="continue">'+(turn===4?'再玩一轮':'下一题')+ico('go')+'</button>';
  $('#continue').onclick=()=>{if(++turn===5)startQuiz();else round()}
 })
}
function startQuiz(){if(!game.open)game.showModal();activeImgs();rounds=shuffle(['B101','B002','B007','B041','B051','B060','B005','B045','B056','B441','B421','B481','B161','B008','B009','B221','B027','B105','B164','B001']).slice(0,5);points=0;turn=0;round()}
game.addEventListener('close',()=>game.innerHTML='');$('#quiz').onclick=startQuiz;
$('#help').onclick=()=>{
 $('#guide').innerHTML=`<div class="titlebar"><h2>剧场手册</h2>${closeBtn}</div><article>
 <b>如何看戏</b><p>这里是离线 3D 预演。500 个头部表情、300 组明星参考、40 组梗图、63 个上肢加演版。点击卡片进入逐拍查看，左右方向键换片。“定格”会让列表显示亮相帧。</p>
 <b>自己排一场</b><p>点爱心收藏，打开收藏后点连演。顺序按收藏时间排列，从本页第一组播放到结尾。移除再收藏可以排到最后。离开页面时连演停止。</p>
 <b>实拍和预演</b><p>B001 至 B100 的照片来自此前的实机记录。B101 参考你发来的小熊截图。主库的 903 个 GIF 用原创小熊模型和角度轨迹渲染。另有 17 个实拍回放 GIF，来自之前的录像。实机的绒面、拉线、嘴角行程、速度与预演有差异。动态 JSON 只包含头部，末拍空目标表示归位。工作台定格只导出亮相帧，已按上次实拍参数把 M 换算成原工作台角度。两个文件均不能直接作为驱动板指令。</p>
 <b>静态参考素材</b><p>明星对照选用公开照片和表情包，保留资料页面的标签。通过面部几何特征和手工编排转为小熊动作。参考人物均为静态图，原图未合成或动画化。画面可能带原作者的字幕或水印。部分人物标签和图上人物可能不一致。</p>
 <p>素材来自 Wikimedia Commons 和斗图相关页面，点进对应卡片可看原图、来源与图片地址。原图权利归各自权利人，公开发布前请逐张核实授权、署名和使用条件。<a download href="src/references.tsv">下载参考清单 ↗</a></p></article>`;
 $('#guide').showModal();activeImgs()
};
goTab('B');


const reel=$('#reels');
let archiveTimer,archiveIndex=0,archivePlaying=false;
function archiveView(){
 reel.showModal();activeImgs();archivePlaying=false;archiveIndex=0;clipAt(0)
}
function clipAt(n){
 clearTimeout(archiveTimer);
 archiveIndex=(n+ARCHIVE.length)%ARCHIVE.length;
 const [name,title,dt,other]=ARCHIVE[archiveIndex],src='archive/'+name+'.gif';
 reel.innerHTML=`<div class="titlebar"><div class="line"><h2>实拍回放</h2><span class="stamp">此前录像 · 无声 GIF</span></div>${closeBtn}</div>
 <div class="reelbody"><section><img id="film" alt="${title} 实机演示" src="${src}">
 <div class="between"><h3>${title}</h3><div class="line"><button class="circle" id="earlier" aria-label="上一段">${ico('back')}</button>
 <button id="repeat" class="tool solid">${ico(archivePlaying?'stop':'play')}${archivePlaying?'停止连演':'连续播放'}</button>
 <button class="circle" id="later" aria-label="下一段">${ico('next')}</button></div></div>
 <p class="note">来自之前拍摄的实机录像。与新编动作的机位、角度和节奏可能不同。</p>
 <div class="assets"><a download="${title}.gif" href="${src}">${ico('get')}保存 GIF</a><button data-open="${other}">相近预演 · ${item(other).title} ${ico('go')}</button></div>
 </section><section class="reellist">${ARCHIVE.map(([f,t,d],j)=>'<button class="'+(j===archiveIndex?'now':'')+'" data-clip="'+j+'"><span class="serial">'+('0'+(j+1)).slice(-2)+'</span>'+t+'<span class="time">'+(d/1000).toFixed(1)+' s</span></button>').join('')}</section></div>
 <details id="laughs"><summary>双机位实拍 · 十种笑容</summary>
 <p class="note">每组左图是 Mac 视角，右图是 USB 视角。建议重点比较第 2、4、8 组的嘴角和头部俯仰。<a href="archive/smiles.jpg" target="_blank" rel="noopener">查看原图 ↗</a></p>
 <img src="archive/smiles.jpg" loading="lazy" alt="十种笑容双机位实拍"></details>`;
 $$('[data-clip]').forEach(el=>el.onclick=()=>clipAt(Number(el.dataset.clip)));
 $('#earlier').onclick=()=>clipAt(archiveIndex-1);
 $('#later').onclick=()=>clipAt(archiveIndex+1);
 $('#repeat').onclick=()=>{archivePlaying=!archivePlaying;clipAt(archiveIndex)};
 $('.reellist').scrollTop=Math.max(0,$('.reellist .now').offsetTop-140);
 if(archivePlaying)archiveTimer=setTimeout(()=>{if(reel.open&&!document.hidden){if(archiveIndex===ARCHIVE.length-1){archivePlaying=false;$('#repeat').innerHTML=ico('play')+'连续播放'}else clipAt(archiveIndex+1)}},dt+40);
 reel.scrollTop=0
}
reel.addEventListener('close',()=>{clearTimeout(archiveTimer);reel.innerHTML=''});
document.addEventListener('visibilitychange',()=>{if(reel.open&&document.hidden){archivePlaying=false;clipAt(archiveIndex)}});
