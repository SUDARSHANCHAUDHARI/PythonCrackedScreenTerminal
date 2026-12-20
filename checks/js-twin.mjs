import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
process.on('uncaughtException', (e) => { console.error(e); process.exit(2); });

const page = '../../ThreeJS/ThreeJSCrackedScreen/index.html';
let src;
try { src = readFileSync(page, 'utf8'); } catch (e) { console.error(`cannot read ${page}: ${e.message}`); process.exit(2); }
const cut = (name) => {
  const m = src.match(new RegExp(`function ${name}\\([\\s\\S]*?\\n}\\n`));
  if (!m) throw new Error(`${name} missing from page`);
  return m[0];
};
let code;
try { code = cut('polyArea') + cut('crackImpact') + cut('classifyGesture'); }
catch (e) { console.error(e.message); process.exit(2); }
const control = process.argv.includes('--control');
const funcs = new Function(`${code};return {polyArea,crackImpact,classifyGesture}`)();
const seeded = (seed) => { let a=seed>>>0; return () => { a=(a+0x6d2b79f5)>>>0; let t=a; t=Math.imul(t^(t>>>15),t|1); t^=t+Math.imul(t^(t>>>7),t|61); return ((t^(t>>>14))>>>0)/4294967296; }; };
const python = spawnSync('python3', ['-B','crackedscreen.py','--dump-crack'], {encoding:'utf8'});
if (python.error || python.status !== 0) { console.error(python.stderr || 'Python dump failed'); process.exit(2); }
const got = python.stdout.trim().split('\n').map(JSON.parse);
const within = (x,y) => { const d=Math.abs(x-y), rel=d/Math.max(Math.abs(x),Math.abs(y),1e-300), TOL=1e-9; return (Number.isNaN(x) && Number.isNaN(y)) || d <= TOL || rel <= TOL; };
let failures=0, values=0;
function compare(a,b,path) {
  if (typeof a==='number' && typeof b==='number') { values++; if (!within(a,b)) { if (failures<8) console.error(`${path}: ${a} != ${b}`); failures++; } return; }
  if (Array.isArray(a) && Array.isArray(b)) { if(a.length!==b.length){failures++;return;} for(let i=0;i<a.length;i++)compare(a[i],b[i],`${path}[${i}]`); return; }
  if (a && b && typeof a==='object' && typeof b==='object') { const ak=Object.keys(a),bk=Object.keys(b); if(ak.join('|')!==bk.join('|')){failures++;return;} for(const k of ak)compare(a[k],b[k],`${path}.${k}`); return; }
  if(a!==b){if(failures<8)console.error(`${path}: ${a} != ${b}`);failures++;}
}
for(let i=0;i<3;i++) {
  const spread=[.4,1,1.6][i], rand=seeded(123);
  const py=got[i], js=funcs.crackImpact(278.3+(control?1e-5:0),931.2,860,spread,rand);
  if(py.spread!==spread){failures++;continue;}
  compare(js, {cells:py.cells,lines:py.lines,outline:py.outline,ringR:py.ringR},`spread ${spread}`);
}
for(const [[dx,dy,ms],want] of [[[3,2,120],'tap'],[[-120,10,200],'next'],[[120,-8,200],'prev'],[[30,140,200],'none'],[[2,1,900],'none']]) if(funcs.classifyGesture(dx,dy,ms)!==want) failures++;
if(failures){console.error(`twin differs: ${failures} mismatches, ${values} numeric values`);process.exit(1);}
console.log(`twin ok: 3 crack cases, 5 gestures, ${values} numeric values within 1e-9`);
