// No camera, network or robot. Exercise the page's real click and send handlers.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const page=fs.readFileSync(__dirname+'/ui.html','utf8');
const range=(a,b)=>page.slice(page.indexOf(a),page.indexOf(b,page.indexOf(a)));
const script=range('let clickedTicket','let renewing')+
 range('async function send(','async function frames(')+
 range('function clickAfterCalibration(', 'for(const axis of ');
async function test(mode){
 const sent=[],el={err:{},autoLive:{checked:true},live:{click(){this.onclick()}}};
 let s={mode,cfg:{mirror:true},active:false,camera:true,opened:true,ready:false,calibrated:true,autoTicket:'first'};
 const ctx={state:{mode},document:{hidden:false},key:'test',tab:'test',AbortSignal,$:id=>el[id],
  show(status){ctx.state=status;el.live.disabled=!status.ready&&!status.active},
  fetch:async (path,opts)=>{
   const {op,data}=JSON.parse(opts.body);
   if(op!=='beat')sent.push([op,data]);
   return {status:200,json:async()=>({...s})};
  }};
 vm.runInNewContext(script,ctx);
 const beat=async()=>{await ctx.send('beat');await new Promise(resolve=>setImmediate(resolve))};
 for(let i=0;i<100;i++)await beat();
 assert.equal(sent.length,0);
 s.ready=true;
 ctx.document.hidden=true;await beat();ctx.document.hidden=false;
 el.autoLive.checked=false;await beat();el.autoLive.checked=true;
 assert.equal(sent.length,0);
 await beat();await beat();
 s.active=true;await beat();s.active=false;await beat();
 assert.deepEqual(sent,[['live','first']]);
 s.autoTicket='second';await beat();await beat();
 assert.deepEqual(sent,[['live','first'],['live','second']]);
 s.autoTicket=null;await beat();await el.live.onclick();
 assert.deepEqual(sent.at(-1),['live',null]);
 console.log(mode,'OK');
}
Promise.all(['arms','ears'].map(test)).catch(e=>{console.error(e);process.exitCode=1});
