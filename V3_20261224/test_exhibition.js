// node --test test_exhibition.js. Only the clock, DOM and HTTP peer are simulated.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm'),fs=require('node:fs');
const read=file=>fs.readFileSync(__dirname+'/'+file,'utf8');
const html=read('index.html'),scenes=JSON.parse(read('scenes.json'));
const singles=scenes.filter(s=>!s.role),featured=singles.filter(s=>!s.original);
const flush=()=>new Promise(resolve=>setImmediate(resolve));

function element(){
  const listeners={};
  return {
    children:[{}, {before(){},lastChild:{}}],firstElementChild:{style:{}},style:{},dataset:{},
    value:'',selectionStart:0,focus(){},
    classList:{add(){},toggle(){}},setAttribute(){},append(){},querySelector:element,
    getBoundingClientRect:()=>({top:100}),
    addEventListener(type,f){(listeners[type]??=[]).push(f)},
    emit(type,event={}){this['on'+type]?.(event);for(const f of listeners[type]||[])f(event)}
  };
}
async function setup(wakeLock,program=scenes,port='8776'){
  const el=Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(m=>[m[1],element()]));
  el.beats.children=[];
  for(const [,id,body] of html.matchAll(/<select[^>]*\bid="([^"]+)"[^>]*>([\s\S]*?)<\/select>/g)){
    const opts=[...body.matchAll(/<option[^>]*value="([^"]+)"[^>]*>/g)];
    el[id].value=(opts.find(m=>m[0].includes('selected'))||opts[0])?.[1];
  }
  const document={...element(),body:element(),hidden:false,querySelector:element,
    querySelectorAll:()=>[],getElementById:id=>el[id],createElement:element};
  let now=0,serial=0,previous=null;
  const queue=new Map(),previews=[],plays=[],posts=[];
  // Timers and animation frames share one virtual clock. Drain promises after each callback.
  function schedule(fn,ms=0,interval=0){
    queue.set(++serial,{fn,at:now+ms,interval});
    return serial;
  }
  const cancel=id=>queue.delete(id);
  const board={ready:true,busy:false,run:0,castState:'off',asrReady:true,voiceReady:true,customSpeech:true};
  const pending=new Map();
  async function fetch(path,opts){
    const data=JSON.parse(opts.body||'{}');
    if(opts.method==='POST')posts.push(path);
    let reply;
    if(path==='/scenes.json')reply=structuredClone(program);
    else if(path==='/status')reply={...board};
    else if(path==='/play'){
      plays.push(data);
      Object.assign(board,{run:board.run+1,busy:true,success:false,id:data.id,step:0});
      reply={ok:true,run:board.run};
    }else if(path==='/stop'){board.busy=false;reply={ok:true}}
    else throw Error('Unexpected request '+path);
    if(pending.has(path)){const wait=pending.get(path);pending.delete(path);await wait}
    return {ok:true,json:async()=>reply};
  }
  const scope=vm.createContext({...element(),document,fetch,AbortController,location:{port},
    drawBear(face,pose){face.pose=pose},navigator:{wakeLock},
    performance:{now:()=>now},
    setTimeout:schedule,setInterval:(f,ms)=>schedule(f,ms,ms),
    requestAnimationFrame:f=>schedule(()=>f(now),100),cancelAnimationFrame:cancel,
    clearTimeout:cancel,clearInterval:cancel});
  scope.window=scope;
  // This seed would repeat the last shuffle item at the start of round 2.
  vm.runInContext('let seed=23;Math.random=()=>(seed=seed*16807%2147483647)/2147483647',scope);
  for(const [,src,body] of html.matchAll(/<script(?: src="\/([^"]+)")?>([\s\S]*?)<\/script>/g)){
    if(src!=='face.js')vm.runInContext(src?read(src):body,scope,{filename:src||'index.html'});
  }
  const page=vm.runInContext('({buttons,duet,preview:()=>preview})',scope);
  function collect(){
    const job=page.preview();
    if(job && job!==previous)previews.push(job.scene.id);
    previous=job;
  }
  async function advance(ms=0){
    const end=now+ms;
    await flush();collect();
    while(queue.size){
      const [id,event]=[...queue].sort((a,b)=>a[1].at-b[1].at)[0];
      if(event.at>end)break;
      now=event.at;
      if(event.interval)event.at+=event.interval;else cancel(id);
      event.fn();await flush();collect();
    }
    now=end;
  }
  await advance();
  const click=id=>{assert.ok(!el[id].disabled,id+' disabled');el[id].emit('click')};
  const typeLines=(value,caret=value.length)=>{
    Object.assign(el.expoText,{value,selectionStart:caret,selectionEnd:caret});
    el.expoText.emit('input');
  };
  const hide=()=>{document.hidden=true;document.emit('visibilitychange')};
  const escape=()=>scope.emit('keydown',{key:'Escape'});
  return {el,click,typeLines,hide,escape,board,advance,page,plays,previews,posts,leave:()=>scope.emit('pagehide'),
    hold(path){let release;pending.set(path,new Promise(r=>release=r));return release}};
}

test('offline shuffle visits every featured expression once per round',async()=>{
  const {el,click,advance,previews,posts}=await setup();
  assert.equal(el.expoSet.value,'featured');
  assert.equal(el.expoOrder.value,'shuffle');
  assert.equal(el.expoGap.value,'2');
  assert.ok(el.expoWarning.hidden);
  click('expoToggle');
  await advance(198000);
  assert.ok(previews.length>=25);
  assert.match(el.expoStatus.textContent,/第 3 轮/);
  const expected=new Set(featured.map(s=>s.id));
  assert.equal(expected.size,12);
  for(const n of [0,12])assert.deepEqual(new Set(previews.slice(n,n+12)),expected);
  for(const n of [12,24])assert.notEqual(previews[n-1],previews[n]);
  assert.deepEqual(posts,[]);
});

test('sequence loops all 17 singles in display order, never a duet',async()=>{
  const {el,click,advance,page,previews}=await setup();
  el.expoSet.value='all';el.expoSet.emit('change');
  assert.equal(el.expoWarning.hidden,false);
  el.expoOrder.value='sequence';el.expoOrder.emit('change');
  el.expoGap.value='2';el.expoGap.emit('change');
  click('expoToggle');await advance(150000);
  const ids=[...page.buttons.keys()];
  assert.equal(ids.length,17);
  assert.deepEqual(previews.slice(0,18),[...ids,ids[0]]);
});

test('single plays and listening exclude the loop, including during gaps',async()=>{
  const {el,click,advance,page,previews}=await setup();
  page.buttons.get('hello').onclick();
  assert.ok(el.expoToggle.disabled);
  await advance(4200);
  page.duet.listening=true;
  await advance(1500);
  assert.ok(el.expoToggle.disabled);
  page.duet.listening=false;
  await advance(1500);
  click('expoToggle');await advance();
  const duration=page.preview().scene.duration;
  await advance(duration+1000);
  assert.equal(page.preview(),null);
  assert.match(el.expoStatus.textContent,/秒后播放/);
  assert.ok(el.listen.disabled && el.real.disabled && page.buttons.get('hello').disabled);
  click('expoToggle');await advance(30000);
  assert.equal(previews.length,2);
  assert.ok(!el.listen.disabled && !page.buttons.get('hello').disabled);
});

test('Escape, hiding and leaving the page cancel pending previews',async()=>{
  for(const action of ['escape','hide','leave']){
    const t=await setup();
    t.click('expoToggle');await t.advance(300);
    t[action]();await t.advance(30000);
    assert.equal(t.page.preview(),null);
    assert.equal(t.previews.length,1);
    assert.deepEqual(t.posts,[]);
  }
});

test('screen wake lock belongs only to its round-trip session, including late grants',async()=>{
  for(const delayed of [true,false]){
    let grant,released=0;
    const t=await setup({request:()=>new Promise(resolve=>{grant=()=>resolve({release:async()=>released++})})});
    t.click('expoToggle');
    if(!delayed)grant();
    await t.advance(500);
    assert.equal(released,0);
    t.hide();
    if(delayed)grant();
    await t.advance(1000);
    assert.equal(released,1);
  }
});

async function onStage(){
  const t=await setup();
  t.click('real');t.click('soft');t.el.sound.value='mute';
  t.click('expoToggle');await t.advance(1000);
  assert.equal(t.plays.length,1);
  return t;
}
test('live mode requires a successful matching run, then a full gap',async()=>{
  const {board,advance,plays,posts,escape}=await onStage();
  await advance(14000);
  assert.equal(plays.length,1);
  Object.assign(board,{busy:false,success:true});
  await advance(1999);assert.equal(plays.length,1);
  await advance(131);assert.equal(plays.length,2);
  for(const p of plays){
    assert.ok(featured.some(s=>s.id===p.id));
    assert.equal(p.sound,false);assert.equal(p.strength,75);
  }
  escape();await advance(30000);
  assert.deepEqual(posts,['/play','/play','/stop']);
});

test('failure, wrong run, disconnect or background never auto-resume',async()=>{
  const finished={busy:false,success:true};
  for(const status of [{...finished,success:false},{...finished,run:99},{...finished,id:'ma_in'},{unreachable:true},null]){
    const t=await onStage();
    if(status)Object.assign(t.board,status);else t.hide();
    await t.advance(2000);
    Object.assign(t.board,{busy:false,success:true,unreachable:false});
    await t.advance(30000);
    assert.equal(t.plays.length,1);
    assert.equal(t.previews.length,0);
    if(!status||status.unreachable)assert.ok(t.posts.includes('/stop'));
  }
});

test('a live gap never issues global stop or preempts another show',async()=>{
  for(const action of ['cancel','reserve','new-run','hide','leave','disconnect']){
    const t=await onStage();
    Object.assign(t.board,{busy:false,success:true});
    await t.advance(1500);
    if(action==='cancel')t.click('expoToggle');
    if(action==='reserve')t.board.castState='waiting';
    if(action==='new-run')t.board.run++;
    if(action==='hide')t.hide();
    if(action==='leave')t.leave();
    if(action==='disconnect')t.board.unreachable=true;
    await t.advance(10000);
    assert.deepEqual(t.posts,['/play'],action);
  }
});

test('late readiness or play acknowledgements cannot restart a cancelled loop',async()=>{
  for(const path of ['/status','/play']){
    const t=await setup();
    t.click('real');
    const release=t.hold(path);
    t.click('expoToggle');await t.advance(50);
    assert.deepEqual(t.posts,path==='/status'?[]:['/play']);
    t.click('expoToggle');release();
    await t.advance(15000);
    assert.deepEqual(t.posts,path==='/status'?[]:['/play','/stop']);
    assert.equal(t.previews.length,0);
    assert.ok(!t.el.expoToggle.disabled);
  }
});

test('offline speech previews only the caret line and preserves the original subtitles',async()=>{
  // Supply timed subtitles so a stale scene.subs would overwrite the line on the first frame.
  const program=scenes.map(s=>s.id==='hello'?{...s,subs:[[0,'原字幕']]}:s);
  const t=await setup(undefined,program);
  const lines='第一句\n  欢迎来玩！  \n最后一句';
  t.typeLines(lines,lines.indexOf('来'));
  t.click('expoSay');await t.advance(300);
  assert.deepEqual(t.previews,['hello']);
  assert.equal(t.page.preview().scene.line,'欢迎来玩！');
  assert.ok(!t.page.preview().scene.subs?.length);
  assert.match(t.el.subtitle.textContent,/欢迎来玩！/);
  await t.advance(20000);
  assert.deepEqual(t.previews,['hello']);
  t.page.buttons.get('hello').onclick();await t.advance(300);
  assert.equal(t.el.subtitle.textContent,'原字幕');
  assert.deepEqual(t.posts,[]);
});

test('one-off live speech accepts 100 Unicode characters and rejects an oversized line',async()=>{
  const t=await setup();
  t.click('real');
  const line='🐻'.repeat(100);
  t.typeLines(line+'！');
  assert.ok(t.el.expoSay.disabled && t.el.expoToggle.disabled);
  t.typeLines('第一行\n'+line);
  t.click('expoSay');await t.advance(300);
  assert.equal(t.plays.length,1);
  const play=t.plays[0];
  assert.equal(play.id,'hello');
  assert.equal(play.text,line);
  assert.equal(play.sound,true);
  Object.assign(t.board,{busy:false,success:true});
  await t.advance(20000);
  assert.deepEqual(t.posts,['/play']);
});

test('missing voice capabilities or mute block custom speech but allow a blank exhibition',async()=>{
  for(const setting of ['voiceReady','customSpeech','mute']){
    const t=await setup();
    if(setting==='mute'){t.el.sound.value='mute';t.el.sound.emit('change')}
    else delete t.board[setting];
    await t.advance(1500);
    t.click('real');t.typeLines('你好');
    assert.ok(t.el.expoSay.disabled && t.el.expoToggle.disabled,setting);
    t.typeLines('  \n　 \n');
    assert.ok(t.el.expoSay.disabled);
    t.click('expoToggle');await t.advance(300);
    assert.equal(t.plays.length,1);
    assert.ok(!('text' in t.plays[0]));
    assert.equal(t.plays[0].sound,setting!=='mute');
  }
});

async function nextLiveItem(t){
  Object.assign(t.board,{busy:false,success:true});
  await t.advance(5500);
}
test('live speech cycles trimmed nonempty lines independently of shuffled expressions',async()=>{
  const t=await setup();
  t.click('real');
  t.typeLines('  欢迎光临  \n　\n  请看我的眉毛！\n');
  t.click('expoToggle');await t.advance(300);
  await nextLiveItem(t);await nextLiveItem(t);
  assert.deepEqual(t.plays.map(p=>p.text),['欢迎光临','请看我的眉毛！','欢迎光临']);
  assert.ok(t.plays.every(p=>p.sound===true));
  assert.equal(new Set(t.plays.map(p=>p.id)).size,3);
});

test('editing a running exhibition applies the submitted lines from the next expression',async()=>{
  const t=await setup();
  t.click('real');t.typeLines('原台词');
  t.click('expoToggle');await t.advance(300);
  t.click('expoEdit');
  assert.equal(t.el.expoSay.textContent,'下段使用');
  t.typeLines('新台词\n接下来');
  t.click('expoSay');await t.advance(300);
  assert.deepEqual(t.posts,['/play']);
  assert.match(t.el.subtitle.textContent,/原台词/);
  await nextLiveItem(t);await nextLiveItem(t);
  assert.deepEqual(t.plays.map(p=>p.text),['原台词','新台词','接下来']);
});

test('voice loss between expressions stops speech without playing fallback audio or auto-resuming',async()=>{
  for(const key of ['voiceReady','customSpeech']){
    const t=await setup();
    t.click('real');t.typeLines('欢迎来玩！');
    t.click('expoToggle');await t.advance(300);
    Object.assign(t.board,{busy:false,success:true});
    await t.advance(1900);
    t.board[key]=false;
    await t.advance(1500);
    assert.match(t.el.expoStatus.textContent,/已停止/);
    t.board[key]=true;
    await t.advance(20000);
    assert.deepEqual(t.posts,['/play']);
  }
});

test('cancel keeps the original sequence and clearing the script restores default lines',async()=>{
  const t=await setup();
  t.click('real');t.typeLines('第一句\n第二句');
  t.click('expoToggle');await t.advance(300);
  t.click('expoEdit');t.typeLines('未提交的修改');
  await nextLiveItem(t);
  assert.deepEqual(t.plays.map(p=>p.text),['第一句','第二句']);
  t.click('expoEdit');
  assert.equal(t.el.expoText.value,'第一句\n第二句');
  assert.ok(t.el.expoSpeech.hidden);
  await nextLiveItem(t);
  assert.equal(t.plays[2].text,'第一句');
  t.click('expoEdit');t.typeLines('');
  assert.equal(t.el.expoSay.textContent,'恢复原台词');
  t.click('expoSay');
  await nextLiveItem(t);
  const play=t.plays[3];
  assert.ok(!('text' in play));
  assert.equal(play.sound,true);
  assert.ok(t.el.subtitle.textContent.includes(singles.find(s=>s.id===play.id).line));
});

test('long speech keeps mirroring the mouth after the last frame until the board finishes',async()=>{
  const t=await setup();
  const line='大家好，欢迎来到展台。'.repeat(8);
  t.click('real');t.typeLines(line+'\n第二句');
  t.click('expoToggle');await t.advance(300);
  const {frames}=singles.find(s=>s.id===t.plays[0].id);
  const duration=frames.reduce((sum,f)=>sum+f.ms+f.hold,0);
  Object.assign(t.board,{step:frames.length-1,stepMs:duration,mouth:48});
  await t.advance(duration+5500);
  assert.equal(t.el.face.pose.M,48);
  t.board.mouth=10;
  await t.advance(300);
  assert.equal(t.el.face.pose.M,40); // Clamp out-of-range telemetry.
  assert.ok(t.el.subtitle.textContent.includes(line));
  assert.equal(t.plays.length,1);
  await nextLiveItem(t);
  assert.equal(t.plays[1].text,'第二句');
});

test('18776 defaults to live, idles until a click, and supports preview without hardware',async()=>{
  const {el,click,advance,plays,previews,posts}=await setup(undefined,scenes,'18776');
  await advance(3000);
  assert.deepEqual(posts,[]);
  assert.equal(el.expoSay.textContent,'说这句');
  click('offline'); click('expoToggle'); await advance(20000);
  assert.ok(previews.length>=2);
  assert.deepEqual(posts,[]);
});
test('18776 starts a custom script with a head-only scene',async()=>{
  const {typeLines,click,advance,plays}=await setup(undefined,scenes,'18776');
  typeLines('欢迎来到展台！');
  click('expoToggle');await advance(100);
  assert.equal(plays.length,1);
  assert.equal(plays[0].text,'欢迎来到展台！');
  assert.ok(featured.some(s=>s.id===plays[0].id));
});

test('编排的 2.2 秒张嘴不能被第一条 M160 回执抢到终点',async()=>{
  const data=structuredClone(scenes), wave=data.find(s=>s.id==='wave');
  wave.jaw='scene';
  wave.frames[0]={ms:2200,hold:340,targets:{M:160,A:72,U:138}};
  const t=await setup(undefined,data,'18776');
  t.page.buttons.get('wave').onclick();
  await t.advance(1);
  Object.assign(t.board,{step:0,stepMs:0,mouth:160});
  await t.advance(1100);
  const {M,A,U}=t.el.face.pose;
  assert.ok(M>80 && M<115 && A>72 && A<90 && U>120 && U<138);
  await t.advance(1250);
  assert.equal(t.el.face.pose.M,160);
});

test('配音口型沿两次指令之间的行程移动，同值回执不重启行程',async()=>{
  const t=await setup(undefined,scenes,'18776');
  Object.assign(t.board,{stepMs:0,mouth:40});
  t.page.buttons.get('hello').onclick();
  await t.advance(300);
  assert.equal(t.el.face.pose.M,40);
  t.board.mouth=50;
  const seen=[];
  for(let n=0;n<8;n++){await t.advance(50);seen.push(t.el.face.pose.M)}
  assert.ok(seen.some(m=>m>40 && m<50));
  assert.equal(seen.at(-1),50);
});

test('展会配音按默认 2 秒和手选 5 秒切段，回正期间不显示正在播放',async()=>{
  for(const seconds of [2,5]){
    const t=await setup(undefined,scenes,'18776');
    t.board.expoAudio=12;
    if(seconds===5)t.el.expoGap.value='5';
    t.click('expoToggle');await t.advance(10);
    assert.equal(t.plays[0].expo,true);
    t.board.step=-1;await t.advance(130);
    // Normally the first returned step is -1. Simulate it on the next request.
    Object.assign(t.board,{busy:false,success:true});
    await t.advance(120);
    assert.match(t.el.expoStatus.textContent,new RegExp(seconds+' 秒后播放'));
    await t.advance(seconds*1000-1);assert.equal(t.plays.length,1);
    const release=t.hold('/play');
    await t.advance(1);assert.equal(t.plays.length,2);
    assert.match(t.el.expoStatus.textContent,/正在回正/);
    release();await t.advance(150);
    assert.match(t.el.expoStatus.textContent,/正在播放/);
  }
});
