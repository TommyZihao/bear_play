'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const sandbox = {window:{}};
vm.runInNewContext(fs.readFileSync(require.resolve('./face.js'),'utf8'),sandbox);
const {curve,rig} = sandbox.window.drawBear.brow;

test('内眉只在竖直滑轨上升降，外旋钮不带动滑块',()=>{
  for (let outer=30;outer<=170;outer++) {
    let last=Infinity;
    for (let inner=50;inner<=140;inner++) {
      const [x,y]=curve(inner,outer)[0];
      assert.equal(x,rig.railX);
      assert.equal(y,curve(inner,100)[0][1]);
      assert.ok(y<last);
      last=y;
    }
  }
});

test('眉尾夹点保持固定半径，眉条末端切线随旋钮转动',()=>{
  let last=-Infinity;
  for (let outer=30;outer<=170;outer++){
    const [,[x1],[x2,y2],[x3,y3]]=curve(100,outer);
    const dx=rig.pivotX-x3, dy=rig.pivotY-y3;
    assert.ok(Math.abs(Math.hypot(dx,dy)-rig.radius)<1e-8);
    assert.ok(Math.abs(dx*(y3-y2)-dy*(x3-x2))<1e-8);
    assert.ok(y3>last);
    assert.ok(rig.railX<x1 && x1<x2 && x2<x3);
    assert.deepEqual(curve(50,outer)[3],curve(140,outer)[3]);
    last=y3;
  }
});

test('眉头固定时，眉条中点相对两端连线可上拱、平直、下弯',()=>{
  function bend(outer) {
    const [a,b,c,d]=curve(100,outer);
    const [x,y]=a.map((_,i)=>(a[i]+3*b[i]+3*c[i]+d[i])/8);
    return y-a[1]-(x-a[0])*(d[1]-a[1])/(d[0]-a[0]);
  }
  assert.equal(bend(100),0);
  assert.ok(bend(30)<-5);
  assert.ok(bend(170)>5);
});
