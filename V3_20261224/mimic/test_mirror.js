// Mirror UI regression without any device access.
const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm');
const src=fs.readFileSync(__dirname+'/ui.html','utf8').split('<script>')[1].split('</script>')[0];
const data=JSON.parse(require('node:child_process').execFileSync(process.env.PYTHON || (fs.existsSync(__dirname+'/.venv/bin/python') ? __dirname+'/.venv/bin/python' : 'python3'),['-c',
 'from app import Studio;import json;print(json.dumps(Studio().issue("a","mode","arms")))'],{cwd:__dirname}));
let el={},ops=[];
assert.ok(!src.includes("$('legend')"));

function get(id){
 return el[id] ||= {style:{},classList:{toggle(k,v){this[k]=v}},parentNode:{style:{}},firstElementChild:{style:{}},
   setAttribute(k,v){this[k]=v},removeAttribute(){},querySelector(k){return get(id+k)}};
}
const ctx={crypto:{randomUUID:()=> 'test'},document:{getElementById:get,addEventListener(){}},window:{addEventListener(){}},
 AbortSignal,setInterval(){},fetch:async(_,opts)=>{
  const {op,data:cfg,autoLive}=JSON.parse(opts.body);
  ops.push(op);
  if(op==='preview')assert.equal(autoLive,true);
  if(op==='settings')data.cfg=cfg;
  else assert.ok(['preview','beat','close'].includes(op));
  return {status:200,json:async()=>data};
 }};
get('autoLive').checked=true;
vm.runInNewContext(src,ctx);
setImmediate(async()=>{
 assert.deepEqual(ops,['preview']);
 await ctx.beat();await el.close.onclick();await ctx.beat();
 assert.deepEqual(ops,['preview','beat','close','beat']);
 ctx.show(data);assert.equal(el.err.textContent,'');
 Object.assign(el.preview,{clientWidth:960,clientHeight:540});
 el.thumbMark.offsetWidth=60;
 el.thumbMark.style.setProperty=function(k,v){this[k]=v};
 el.selfie.checked=true;
 const accepted={mode:"ears",camera:true,opened:true,thumbPoint:[.25,.5,16/9],thumb:45,face:true};
 vm.runInNewContext('loading=true',ctx);
 ctx.show({...data,...accepted});
 assert.equal(el.thumbMark.hidden,false);
 assert.equal(el.thumbMark.style.left,'720px');
 assert.equal(el.thumbMark.style['--fill'],'45%');
 assert.match(el.steps.textContent,/保持手势/);
 el.selfie.checked=false;
 ctx.show({...data,...accepted,thumb:0,thumbOK:true,gestureCal:true,calibrating:true});
 assert.equal(el.thumbMark.style.left,'240px');
 assert.equal(el.thumbIcon.textContent,'✓');
 assert.match(el.steps.textContent,/点赞成功/);
 ctx.show({...data,...accepted,thumb:0,thumbOK:false,active:true});
 assert.equal(el.thumbMark.hidden,true);
 ctx.show(data);

 assert.equal(el.swapSides.checked,false);
 assert.equal(el.waist.checked,true);assert.equal(el.high.checked,true);
 el.selfie.checked=false;el.selfie.onchange();assert.equal(el.preview.classList.original,true);
 assert.equal(data.cfg.mirror,false);
 el.swapSides.checked=true;await el.swapSides.onchange();assert.equal(data.cfg.mirror,true);
 assert.equal(el.preview.classList.original,true);
 el.selfie.checked=true;el.selfie.onchange();assert.equal(el.preview.classList.original,false);
 assert.equal(data.cfg.mirror,true);
 el.swapSides.checked=false;await el.swapSides.onchange();assert.equal(data.cfg.mirror,false);
 data.active=true;ctx.show(data);
 assert.ok(el.swapSides.disabled);
 el.selfie.checked=false;el.selfie.onchange();assert.equal(el.preview.classList.original,true);
 data.linkHold=true;ctx.show(data);assert.match(el.status.textContent,/网络波动/);
 data.active=false;data.robot='上肢中止 · 网络心跳中断';ctx.show(data);
 assert.equal(el.status.textContent,'已断开');
 data.robot='上肢中止 · 请让小熊站稳，双臂自然下垂';ctx.show(data);
 assert.match(el.status.textContent,/上次启动/);
 for(const [warm,label] of [['mode','站立模式'],['rest','双臂和腰部'],['feedback','读取'],['settling','确认'],['ready','小熊就绪']]){
  ctx.show({...data,warm,opened:true,camera:true,face:true,calibrated:true,ready:true});
  assert.ok(el.status.textContent.includes(label));
  assert.equal(el.live.disabled,warm!=='ready');
  assert.ok(!el.steps.textContent.includes('站稳'));
 }
 data.robot='未连接';data.opened=true;
 for(const [warm,label] of [['loading','正在连接小熊'],['ready','小熊就绪'],['offline','小熊未连接']]){
  ctx.show({...data,warm});assert.ok(el.status.textContent.includes(label));
 }
 data.robot='连接失败，请检查板端服务及 SSH';
 ctx.show({...data,warm:'offline',camera:true,face:true});
 assert.match(el.status.textContent,/自动重试/);
 assert.match(el.steps.textContent,/双臂自然下垂/);
 ctx.show({...data,warm:'ready',camera:true,face:true,autoPending:true});
 assert.match(el.status.textContent,/双臂下垂/);
 assert.ok(!el.line.textContent.includes('失败'));
 const recovering={...data,robot:'上肢中止 · 网络心跳中断',recovering:true,autoPending:true,calibrated:true,face:true,camera:true};
 ctx.show({...recovering,warm:'offline'});
 assert.match(el.status.textContent,/校准已保留.*重连/);
 ctx.show({...recovering,warm:'mode'});
 assert.match(el.status.textContent,/站立模式/);
 ctx.show({...recovering,warm:'ready'});
 assert.match(el.status.textContent,/双臂下垂.*自动续跟/);
 assert.match(el.steps.textContent,/双手入镜/);
 ctx.show({...recovering,warm:'ready',ready:true});
 assert.match(el.steps.textContent,/恢复跟随/);
 const calibrating={...data,camera:true,face:true,calibrating:true,calHint:'请轻轻闭嘴'};
 ctx.show({...calibrating,progress:0});
 assert.equal(el.steps.textContent,'请轻轻闭嘴');
 ctx.show({...calibrating,progress:48});
 assert.equal(el.steps.textContent,'请轻轻闭嘴 · 校准 48%');
 ctx.show({...calibrating,progress:55,calHint:''});
 assert.equal(el.steps.textContent,'校准 55%');
 const v={...data,active:true,face:true,camera:true,robot:'实机跟随',linkHold:false,
   quality:['full','full'],paws:{l:false,r:true},cfg:{...data.cfg,mirror:false}};
 ctx.show(v);assert.match(el.steps.textContent,/右掌 · 已识别/);
 ctx.show({...v,pawAck:{K:true}});assert.match(el.steps.textContent,/右掌 · 已下发/);
 ctx.show({...v,cfg:{...v.cfg,mirror:true},pawAck:{K:true}});assert.match(el.steps.textContent,/左掌 · 已识别/);
 ctx.show({...v,pawAck:{I:true,K:true},paws:{l:true,r:true}});assert.match(el.steps.textContent,/双掌 · 已下发/);
 console.log('Independent preview and joint switches OK');
});
