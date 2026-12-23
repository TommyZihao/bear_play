'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const sandbox = {window:{}};
vm.runInNewContext(fs.readFileSync(require.resolve('./face.js'),'utf8'),sandbox);
const {mouthRig} = sandbox.window.drawBear;

test('固定视角张嘴时鼻下中缝不移，开口变大，下巴往后收、可见绒边变薄',()=>{
  for (const yaw of [-.6,0,.6]) for(const pitch of [-.4,0,.4]){
    let prev=mouthRig(72,138,40,yaw,pitch);
    for(let m=41;m<=160;m++){
      const face=mouthRig(72,138,m,yaw,pitch);
      assert.deepEqual(face.seam,prev.seam);
      assert.ok(face.hinge[1]>prev.hinge[1]);
      assert.ok(face.retreat>prev.retreat && face.rim<prev.rim && face.rim>0);
      assert.ok((face.hinge[0]-prev.hinge[0])*yaw<=0);
      prev=face;
    }
  }
});
test('嘴角独立，闭嘴允许委屈，张嘴只向上咧',()=>{
  const at=(a,u,m)=>mouthRig(a,u,m,0,0).corners;
  const neutral=at(90,120,40);
  assert.deepEqual(at(40,120,40)[0],neutral[0]);
  assert.deepEqual(at(90,165,40)[1],neutral[1]);
  assert.ok(at(40,120,40)[1].y<neutral[1].y);
  assert.ok(at(90,165,40)[0].y<neutral[0].y);
  assert.ok(at(140,60,40).every(c=>c.lift<0));
  assert.ok(at(140,60,41).every(c=>c.lift===0));
  assert.equal(mouthRig(90,120,0,0,0).jaw,0);
  assert.equal(mouthRig(90,120,190,0,0).jaw,1);
});
