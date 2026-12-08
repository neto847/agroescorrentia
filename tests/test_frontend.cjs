// Node smoke tests: real JS code, mocked DOM/Canvas. Not a browser test.
const test=require('node:test'), assert=require('node:assert/strict'), vm=require('node:vm'), fs=require('node:fs');
const code=fs.readFileSync('static/app.js','utf8').replace(/\nboot\(\);\s*$/,'');
function env(){
 const elements=new Map(); const calls={rect:0,fill:0,stroke:0};
 const ctx={clearRect(){},fillRect(...args){assert(args.every(Number.isFinite));calls.rect++},beginPath(){},moveTo(...args){assert(args.every(Number.isFinite))},lineTo(...args){assert(args.every(Number.isFinite))},closePath(){},fill(){calls.fill++},stroke(){calls.stroke++}};
 function el(s){if(!elements.has(s))elements.set(s,{value:'',checked:true,width:640,height:430,textContent:'',addEventListener(){},getContext(){return ctx}});return elements.get(s)}
 for(const [s,v] of Object.entries({'#layer':'elevation','#rotation':'-35','#tilt':'42','#zoom':'100'}))el(s).value=v;
 const sandbox={document:{querySelector:el},sessionStorage:{getItem(){return ''}},console};vm.createContext(sandbox);vm.runInContext(code,sandbox);return {sandbox,el,calls,run:s=>vm.runInContext(s,sandbox)};
}
test('escaping user strings and color palette',()=>{const e=env();assert.equal(e.run(`esc('<script>&"')`),'&lt;script&gt;&amp;&quot;');for(const t of [-1,0,.5,1,2])assert.match(e.run(`palette(${t})`),/^rgb\(\d+,\d+,\d+\)$/)});
test('raster and 3D projection on every layer and rotation',()=>{const e=env();e.sandbox.result={elevation:[[10,9],[8,7]],direction:[[[1,1],[1,1]],[[1,1],[-1,-1]]]};for(const layer of ['slope','accumulation','flow_m3','flood','erosion','depressions'])e.sandbox.result[layer]=[[0,1],[2,3]];for(const layer of Object.keys(e.sandbox.result).filter(x=>x!=='direction')){e.el('#layer').value=layer;for(const a of [-180,0,180]){e.el('#rotation').value=String(a);e.run('drawMaps(result)');assert(e.el('#range').textContent.includes('→'));}}assert.equal(e.calls.rect,84);assert.equal(e.calls.fill,21)});
test('flat terrain and maximum dimensions produce finite coordinates',()=>{const e=env();const n=256;let z=Array.from({length:n},()=>Array(n).fill(100));e.sandbox.result={elevation:z,direction:Array.from({length:n},()=>Array.from({length:n},()=>[-1,-1]))};e.run('drawMaps(result)');assert.equal(e.calls.rect,n*n);assert(e.calls.fill>0)});
