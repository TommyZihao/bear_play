// One active microphone per page. The recognizer returns text and a decision, never a motion.
const duet={token:null,turn:0,epoch:0,listening:false,performing:false,stream:null,processor:null,heartbeat:null,next:null};
const scripts={
 ma:{name:'马国成上堂',bear:'马国成',credits:'你演传令官、同僚和人群，小熊演马国成。原声含粗口。',ids:['ma_in','ma_cheer','ma_tom','ma_call','ma_end'],beats:['传唤','鼓劲','提气','甩辫','起哄','指骂','喝彩']},
 kx:{name:'大清第一巴图鲁',bear:'康熙',credits:'你分饰弘历和王爷，小熊演康熙。轮到你时，按角色念出提示。',ids:['kx_first','kx_ask','kx_mercy','kx_stop','kx_hunt','kx_right','kx_why','kx_hero'],beats:['插话','问话','慈悲','喝止','考问','是非','追问','封赏']}
};
let playbill=scripts.ma,scriptIds=playbill.ids;
function chooseShow(key){
 if(busy() || duet.token)return;
 endDuet('看到「正在听」后念台词。',true);
 playbill=scripts[key];scriptIds=playbill.ids;
 for(const id in scripts)$(id+'Show').setAttribute('aria-pressed',id===key);
 $('showTitle').textContent=playbill.name;
 $('credits').textContent=playbill.credits;
 $('beats').replaceChildren(...playbill.beats.map(b=>{const n=document.createElement('span');n.textContent=b;return n}));
 $('beats').setAttribute('aria-label',playbill.beats.length+'段戏');
 resetView();controls();
}
for(const id in scripts)$(id+'Show').onclick=()=>chooseShow(id);
function cueView(){
  for(const id in scripts)$(id+'Show').disabled=busy()||!!duet.token;
  const s=scenes.get(scriptIds[duet.turn]);
  const reaction=duet.performing && !!s?.original;
  const beat=playbill===scripts.ma?[1,2,3,5,7][duet.turn]+(reaction?1:0):duet.turn+1;
  $('cueNo').textContent=s ? beat+' / '+playbill.beats.length+'　'+(reaction?playbill.bear:s.role) : '全场结束';
  [...$('beats').children].forEach((el,i)=>el.classList.toggle('current',i+1===beat));
  if(!reaction)$('cueLine').textContent=s ? '「'+s.cue+'」' : '谢幕！再来一遍？';
  $('shortCue').textContent=reaction?'小熊表演中，麦克风已关闭':s?'也可以说「'+s.short+'」':'';
  if(!live || !info?.upperAvailable)$('arms').checked=false;
  $('arms').disabled=!live || !info?.upperAvailable || busy() || !!duet.token;
  if(playbill!==scripts.ma || ![0,1].includes(duet.turn) || !$('arms').checked || !info?.stepsAvailable)$('steps').checked=false;
  $('steps').disabled=playbill!==scripts.ma || ![0,1].includes(duet.turn) || $('arms').disabled || !$('arms').checked || !info?.stepsAvailable;
  $('listen').textContent=duet.listening?'停止收音':duet.performing?'小熊接戏中':!s?'再演一次':duet.turn?'继续接戏':'开麦搭戏';
  $('listen').disabled=!duet.listening && (busy() || !info?.asrReady || !scenes.size || !!duet.next);
  $('rewind').disabled=!!(own || preview || stopping || info?.busy);
}
function micOff(){
  clearInterval(duet.heartbeat);duet.heartbeat=null;
  if(duet.mute){duet.mute.disconnect();duet.mute=null}
  if(duet.processor){
    duet.processor.onaudioprocess=null;
    duet.processor.disconnect();
    duet.processor=null;
  }
  duet.stream?.getTracks().forEach(t=>t.stop());
  duet.stream=null;
}
function endDuet(note,reset=false,release=true){
  const token=duet.token;duet.token=null;
  if(token && release)api('/release',{token},8500).catch(()=>notice('请检查候场状态',true));
  duet.epoch++;
  micOff();
  clearTimeout(duet.next);
  duet.next=null;duet.listening=false;duet.performing=false;
  if(reset)duet.turn=0;
  if(note)$('heard').textContent=note;
}
function encodePCM(frames,rate){
  const ratio=rate/16000, len=Math.floor(frames.length/ratio);
  const bytes=new DataView(new ArrayBuffer(len*2));
  for(let i=0;i<len;i++){
    const a=Math.floor(i*ratio),b=Math.floor((i+1)*ratio);
    let value=0;
    for(let j=a;j<b;j++)value+=frames[j];
    bytes.setInt16(i*2,Math.round(Math.max(-1,Math.min(1,value/(b-a)))*32767),true);
  }
  let str='',u=new Uint8Array(bytes.buffer);
  for(let i=0;i<u.length;i+=8192)str+=String.fromCharCode(...u.subarray(i,i+8192));
  return btoa(str);
}
async function listenCue(){
  if(duet.listening){endDuet('已停止收音，当前台词保留。');controls();return}
  if(busy() || document.hidden || !info?.asrReady)return;
  const session=++duet.epoch, modeAtStart=live;
  if(duet.turn>=scriptIds.length)duet.turn=0;
  const id=scriptIds[duet.turn];
  duet.listening=true;controls();
  $('heard').textContent='正在打开麦克风…';
  try{
    ctx ||= new AudioContext();
    await ctx.resume();
    if(session!==duet.epoch)return;
    if(live && !duet.token){
      const token=crypto.randomUUID().replaceAll('-','');
      duet.token=token;
      $('heard').textContent='小熊上场准备中，整场只准备一次…';
      const ack=await api('/reserve',{id,token,arms:$('arms').checked,steps:$('steps').checked},4500);
      if(!ack.ok){duet.token=null;throw Error(ack.error||'未能候场')}
      const deadline=performance.now()+48000;
      while(true){
        if(session!==duet.epoch){api('/release',{token},8500).catch(()=>{});return}
        const state=await api('/status');
        if(state.castState==='waiting')break;
        if(!state.castState || state.castState==='off' || performance.now()>deadline)throw Error(state.message||'候场超时');
        await new Promise(r=>setTimeout(r,135));
      }
    }
    if(session!==duet.epoch)return;
    if(modeAtStart!==live || document.hidden){endDuet('已暂停。');controls();return}
    const stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true},video:false});
    if(session!==duet.epoch){stream.getTracks().forEach(t=>t.stop());return}
    duet.stream=stream;
    const source=ctx.createMediaStreamSource(stream);
    const node=duet.processor=ctx.createScriptProcessor(1024,1,1);
    const rate=ctx.sampleRate, gap=scenes.get(id).cue.length>15 ? .46 : .28;
    // Ring buffer, one request in flight. Keep capturing while the RK decodes.
    const ring=new Float32Array(Math.round(rate*3.6));
    let n=0, first=0, last=0, voiced=0, sent=-1, pending=false, candidate=null, done=false;
    let floor=.000003, failures=0, noiseIndex=0;
    const noise=new Float32Array(Math.ceil(rate*1.6/1024));
    const active=()=>!done && duet.listening && session===duet.epoch && !document.hidden;
    const halt=note=>{if(active()){endDuet(note);controls()}};
    $('heard').textContent='正在听 · 想好了就说，停顿或说错都可以接着说。';
    stream.getAudioTracks()[0].onended=()=>halt('麦克风已断开。');
    if(live){
      const renew=async()=>{
        if(!active())return;
        try {
          const r=await api('/listening',{id,token:duet.token},4200);
          if(!r.ok)halt('候场已结束，点击继续接戏。');
        }catch{if(active()&&!healthy)halt('连接已断开。')}
      };
      duet.heartbeat=setInterval(renew,5000);
      renew();
    }
    const commit=async()=>{
      if(!active() || candidate!==last || n-last<rate*gap)return;
      if(modeAtStart!==live || !healthy || info?.busy || stopping){
        halt('控制状态已变化，请重新接戏。');return;
      }
      done=true;micOff();
      duet.listening=false;duet.performing=true;
      $('heard').textContent='对上了！轮到'+playbill.bear+'。';
      await start(id);
      if(session===duet.epoch && !own && !preview){
        endDuet('本幕未启动，请重试。');controls();
      }
    };
    const decode=async()=>{
      const stamp=sent=last;
      pending=true;
      const end=Math.min(n,last+Math.round(.10*rate));
      const from=Math.max(0,first-Math.round(.13*rate),n-ring.length);
      const speech=new Float32Array(end-from);
      for(let i=from;i<end;i++)speech[i-from]=ring[i%ring.length];
      try{
        const r=await api('/recognize',{id,token:duet.token,pcm:encodePCM(speech,rate)},9000);
        if(!active())return;
        if(r.error)throw Error(r.error);
        failures=0;
        // If the actor continued, discard the old hypothesis and listen for
        // the next ending. Never authorize a response from a stale clip.
        if(last===stamp && r.matched){candidate=stamp;await commit()}
      }catch{
        if(active() && ++failures>=3)halt('识别服务连接中断，请检查 Q1。');
      }finally{pending=false}
    };
    node.onaudioprocess=e=>{
      if(!active())return;
      const frame=e.inputBuffer.getChannelData(0);
      let energy=0;
      for(const x of frame){energy+=x*x;ring[n++%ring.length]=x}
      energy/=frame.length;
      // Estimate sustained stage noise from quiet frames, not speech peaks.
      noise[noiseIndex++%noise.length]=energy;
      if(noiseIndex>=noise.length && noiseIndex%12===0){
        floor=noise.slice().sort()[Math.floor(noise.length*.12)];
      }
      const gate=Math.max(.000018,Math.min(.0012,floor*4));
      if(energy>gate){
        if(!voiced || n-last>rate*.72){first=n-frame.length;voiced=0}
        voiced+=frame.length;last=n;candidate=null;
      }
      if(candidate!==null){commit();return}
      // Decode during the silence window. A short hesitation never ends a turn.
      if(!pending && last!==sent && voiced>=.11*rate && n-last>=.12*rate)decode();
    };
    const mute=duet.mute=ctx.createGain();mute.gain.value=0;
    source.connect(node);node.connect(mute);mute.connect(ctx.destination);

  }catch(e){if(session===duet.epoch){endDuet(e.name==='NotAllowedError'?'请允许此网站使用麦克风。':(e.message||'开麦失败'));controls()}}
}
function afterCue(job,ok){
  if(!job.scene.role || !duet.performing)return;
  duet.performing=false;
  if(!ok){endDuet('本幕未完成，重新念这句即可。');return}
  duet.turn++;
  if(duet.turn===scriptIds.length){endDuet('全场结束，麦克风已关闭。',false,false);return}
  $('heard').textContent='准备下一句，看到「正在听」再开口。';
  const session=duet.epoch,modeAtEnd=live;
  duet.next=setTimeout(()=>{
    duet.next=null;
    if(session!==duet.epoch)return;
    if(live!==modeAtEnd || document.hidden || !healthy || info?.busy){endDuet('已暂停。');controls();return}
    listenCue();
  },100);
}
$('arms').onchange=cueView;
$('listen').onclick=listenCue;
$('rewind').onclick=()=>{endDuet('已回到第一幕。',true);controls()};
document.addEventListener('visibilitychange',()=>{
  if(document.hidden && (duet.listening || duet.next)){endDuet('已关闭收音。');controls()}
});
