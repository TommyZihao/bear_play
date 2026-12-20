// Run with node test_listening.js. No real microphone or robot connection.
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const elements={}, $=id=>elements[id]??={};
let responses=[],calls=0,starts=0,stops=0,streamCount=0,hold=null;
const track={stop:()=>stops++};
const ctx={sampleRate:48000,resume:async()=>{},createMediaStreamSource:()=>({connect(){}}),
 createScriptProcessor:()=>({disconnect(){},connect(){}}),createGain:()=>({gain:{},connect(){},disconnect(){}})};
const scope={$,ctx,performance,live:true,info:{asrReady:true,castState:'waiting'},healthy:true,stopping:false,
 document:{addEventListener(){},hidden:false},crypto:{randomUUID:()=>'a'.repeat(32)},
 scenes:new Map([['ma_in',{cue:'等到观众说完长台词之后再轮到小熊开口'}]]),
 navigator:{mediaDevices:{getUserMedia:async()=>{streamCount++;return {getTracks:()=>[track],getAudioTracks:()=>[track]}}}},
 btoa:s=>Buffer.from(s,'binary').toString('base64'),clearTimeout,clearInterval,setInterval:()=>1,
 controls(){},busy:()=>false,notice(){},own:null,preview:null,
 start:async id=>{assert.equal(id,'ma_in');starts++;scope.own={}},
 api:async(path,q)=>{
  if(path==='/status')return {castState:'waiting'};
  if(path==='/recognize'){
   calls++;
   assert.ok(Buffer.from(q.pcm,'base64').length<=115200);
   return responses.shift();
  }
  return {ok:true};
 }};
vm.createContext(scope);
vm.runInContext(fs.readFileSync(__dirname+'/dialogue.js','utf8')+';this.duet=duet;',scope);
const tick=()=>new Promise(r=>setImmediate(r));
async function audio(ms,value=0){
 const frame=new Float32Array(1024).fill(value);
 for(let i=0;i<ms*48/1024;i++){
  scope.duet.processor?.onaudioprocess({inputBuffer:{getChannelData:()=>frame}});
  await tick();
 }
}
(async()=>{
 await scope.listenCue();
 await audio(35000);
 assert.equal(calls,0);assert.ok(scope.duet.listening);
 responses.push({text:'嗯',matched:false},{text:'别的台词',matched:false});
 for(let i=0;i<2;i++){await audio(400,.09);await audio(930)}
 assert.equal(calls,2);assert.equal(stops,0);assert.equal(streamCount,1);
 assert.match($('heard').textContent,/正在听/);
 responses.push(new Promise(resolve=>hold=resolve),{matched:true});
 await audio(700,.11);await audio(180);await audio(300,.11);
 hold({matched:true});await tick();assert.equal(starts,0);
 await audio(240);assert.equal(starts,0);
 await audio(480);assert.equal(starts,1);assert.equal(stops,1);
 assert.equal(calls,4);
 scope.own=null;scope.endDuet();await scope.listenCue();
 responses.push(new Promise(resolve=>hold=resolve));
 await audio(500,.08);await audio(180);await scope.listenCue();
 hold({matched:true});await tick();
 assert.equal(starts,1);assert.equal(stops,2);
 await scope.listenCue();
 responses.push({matched:false},{matched:true});
 await audio(3500,.008);
 await audio(800,.085);await audio(650,.008);
 assert.equal(starts,2);assert.equal(stops,3);
 console.log('PASS 35s silence, filler, wrong cue, resumed speech, one reply, stop with late result');
})().catch(e=>{console.error(e);process.exitCode=1});
