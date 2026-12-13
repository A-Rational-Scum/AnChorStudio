// Ark Maths 逻辑自测：node test.mjs
// 只测纯计算函数（表达式解析 / 单位换算 / 运动学），不涉及 DOM
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');

let ok = 0, fail = 0;
function eq(actual, expect, msg, eps = 1e-9) {
  const pass = typeof expect === 'number' && typeof actual === 'number'
    ? Math.abs(actual - expect) <= eps * Math.max(1, Math.abs(expect))
    : actual === expect;
  if (pass) { ok++; console.log('  ok   ' + msg); }
  else { fail++; console.log('  FAIL ' + msg + '   实际=' + actual + ' 期望=' + expect); }
}

eval(src + '\n;globalThis.__ARK={calcExpr,convertUnits,pointPos,rayAngle,norm360,fmtNum,geo};');
const { calcExpr, convertUnits, pointPos, rayAngle, norm360, fmtNum, geo } = globalThis.__ARK;

console.log('== 计算器 ==');
eq(calcExpr('2^10'), 1024, '2^10');
eq(calcExpr('2+3*4'), 14, '先乘除后加减');
eq(calcExpr('10--2'), 12, '连续负号');
eq(calcExpr('-2^2'), -4, '负号优先级');
eq(calcExpr('sin(30)', { deg: true, ans: 0 }), 0.5, 'sin30° (角度制)');
eq(calcExpr('asin(0.5)', { deg: true, ans: 0 }), 30, 'asin (角度制)');
eq(calcExpr('√9+1'), 4, '√9 不带括号');
eq(calcExpr('2π'), 2 * Math.PI, '隐式乘法 2π');
eq(calcExpr('2(3+4)'), 14, '隐式乘法 2(3+4)');
eq(calcExpr('1/2π'), Math.PI / 2, '1/2π = π/2');
eq(calcExpr('50%*200'), 100, '百分号 50%*200');
eq(calcExpr('max(3,7,5)'), 7, '多参数 max');
eq(calcExpr('Ans+1', { deg: true, ans: 41 }), 42, 'Ans 变量');
eq(calcExpr('√2^2'), 2, '√2^2');
let threw = false;
try { calcExpr('2+*3'); } catch (_) { threw = true; }
eq(threw, true, '非法表达式应报错');
threw = false;
try { calcExpr('(1+2'); } catch (_) { threw = true; }
eq(threw, true, '缺右括号应报错');
eq(fmtNum(0.1 + 0.2), '0.3', '浮点噪声清理');

console.log('== 单位换算 ==');
eq(convertUnits(0, 3, 0, 1), 1000, '1 米 = 1000 毫米');
eq(convertUnits(0, 8, 3, 1), 1609.344, '1 英里 = 1609.344 米');
eq(convertUnits(1, 5, 2, 1), 2000 / 3, '1 亩 ≈ 666.67 m²');
eq(convertUnits(4, 0, 1, 100), 212, '100°C = 212°F');
eq(convertUnits(4, 2, 0, 0), -273.15, '0 K = -273.15 °C');
eq(convertUnits(4, 1, 2, 32), 273.15, '32°F = 273.15 K');
eq(convertUnits(5, 2, 3, 90), 1.5, '90 分钟 = 1.5 小时');
eq(convertUnits(7, 4, 3, 1), 1024, '1 GB = 1024 MB');
eq(convertUnits(8, 0, 1, 180), Math.PI, '180° = π rad');

console.log('== 动点（线段/圆周） ==');
const circ = { id: 'c1', kind: 'point', name: 'C', x: 1, y: 0, motion: { type: 'circle', cx: 0, cy: 0, r: 1, omega: 90, theta0: 0 }, events: [] };
let p = pointPos(circ, 1); eq(p.x, 0, '圆周 t=1s → x≈0'); eq(p.y, 1, '圆周 t=1s → y≈1（逆时针）');
const segB = { id: 's1', kind: 'point', name: 'S1', x: 0, y: 0, motion: { type: 'segment', bx: 6, by: 0, speed: 1, evA: 'turn', evB: 'turn' }, events: [] };
p = pointPos(segB, 2); eq(p.x, 2, '线段 t=2 → x=2'); eq(p.y, 0, '线段 t=2 → y=0');
p = pointPos(segB, 8); eq(p.x, 4, '到达终点返回 t=8 → x=4');
p = pointPos(segB, 15); eq(p.x, 3, '第二周期 t=15 → x=3');
const segS = { id: 's2', kind: 'point', name: 'S2', x: 0, y: 0, motion: { type: 'segment', bx: 6, by: 0, speed: 1, evA: 'turn', evB: 'stop' }, events: [] };
p = pointPos(segS, 5); eq(p.x, 5, '未到终点 t=5 → x=5');
p = pointPos(segS, 10); eq(p.x, 6, '终点事件=停止 t=10 → 停在 6');
const segAll = { id: 's3', kind: 'point', name: 'S3', x: 0, y: 0, motion: { type: 'segment', bx: 6, by: 0, speed: 1, evA: 'turn', evB: 'stopAll' }, events: [] };
pointPos(segAll, 10);
eq(geo.trajs['s3'].st.stopAllAt, 6, '全局停止触发时刻 t=6', 1e-6);
p = pointPos(segAll, 10); eq(p.x, 6, '全局停止后停在终点');

console.log('== 动角 ==');
const rot = { motion: 'rotate', angle0: 0, omega: 20 };
eq(rayAngle(rot, 3), 60, '旋转射线 t=3 → 60°');
eq(norm360(rayAngle(rot, 21)), 60, '角度归一化 420° → 60°');
eq(norm360(-90), 270, 'norm360(-90) = 270');
const sw = { motion: 'swing', angle0: 10, amp: 45, period: 4 };
eq(rayAngle(sw, 1), 55, '摆动 t=T/4 → 中心+幅度');
const fixed = { motion: 'fixed', angle0: 60 };
eq(rayAngle(fixed, 100), 60, '固定射线角度不变');

console.log('== 遇点变速 ==');
geo.objects.length = 0;
const Mv = { id: 'm', kind: 'point', name: 'M', x: 2, y: 0, motion: { type: 'static' }, events: [] };
const Av = { id: 'a', kind: 'point', name: 'A', x: 0, y: 0, motion: { type: 'segment', bx: 6, by: 0, speed: 1, evA: 'turn', evB: 'turn' }, events: [{ id: 'e1', pointId: 'm', speed2: 3, dir2: 'keep', dirPointId: '' }] };
geo.objects.push(Mv, Av);
p = pointPos(Av, 3); eq(p.x, 5, '遇 M 变速 v=3：t=3 → x=5');
p = pointPos(Av, 4); eq(p.x, 4, '到终点返回：t=4 → x=4');
Av.events[0].speed2 = 1; Av.events[0].dir2 = 'reverse';
geo.trajs = {};
p = pointPos(Av, 3); eq(p.x, 1, '遇 M 反向 v=1：t=3 → x=1');
p = pointPos(Av, 5); eq(p.x, 1, '回起点返回后 t=5 → x=1');
// 目标点是动点
geo.objects.length = 0; geo.trajs = {};
const Mv2 = { id: 'm2', kind: 'point', name: 'M', x: 2, y: 0, motion: { type: 'segment', bx: 5, by: 0, speed: 0.5, evA: 'turn', evB: 'turn' }, events: [] };
const Av2 = { id: 'a2', kind: 'point', name: 'A', x: 0, y: 0, motion: { type: 'segment', bx: 6, by: 0, speed: 2, evA: 'turn', evB: 'turn' }, events: [{ id: 'e1', pointId: 'm2', speed2: 1, dir2: 'keep', dirPointId: '' }] };
geo.objects.push(Mv2, Av2);
p = pointPos(Av2, 4 / 3); eq(p.x, 8 / 3, '追上动点 M：t=4/3 → x=8/3', 1e-6);
p = pointPos(Av2, 2); eq(p.x, 10 / 3, '变速 v=1 后继续：t=2 → x=10/3', 1e-6);

console.log('== 变速事件（动角） ==');
const rotEv = { motion: 'rotate', angle0: 0, omega: 10, events: [{ id: 'e3', type: 'angle', angle: 90, omega2: 30 }] };
eq(rayAngle(rotEv, 5), 50, '射线事件前 t=5 → 50°');
eq(rayAngle(rotEv, 9), 90, '射线 t=9 恰转到 90°');
eq(rayAngle(rotEv, 12), 180, '变角速度后 t=12 → 90+30×3=180°');
const rotPt = { vertexType: 'free', vx: 0, vy: 0, motion: 'rotate', angle0: 0, omega: 10, events: [{ id: 'e5', type: 'point', x: 0, y: 5, omega2: 20 }] };
eq(rayAngle(rotPt, 5), 50, '点方向事件（90°方向）事件前 t=5 → 50°');
eq(rayAngle(rotPt, 10), 110, '点方向事件后 t=10 → 90+20=110°');

console.log('== 表达式 ==');
geo.objects.length = 0; geo.trajs = {};
const Bp = { id: 'b', kind: 'point', name: 'B', x: 4, y: 2, motion: { type: 'segment', bx: 8, by: 2, speed: 1, evA: 'turn', evB: 'turn' }, events: [] };
const Ap = { id: 'a', kind: 'point', name: 'A', x: 0, y: 0, motion: { type: 'expr', expr: 'B/2', exprX: 'B.x/2', exprY: 'B.y/2' } };
const Pp = { id: 'pp', kind: 'point', name: 'P', x: 3, y: 4, motion: { type: 'static' }, events: [] };
const Qp = { id: 'qq', kind: 'point', name: 'Q', x: 0, y: 0, motion: { type: 'static' }, events: [] };
const Rp = { id: 'rr', kind: 'point', name: 'R', x: 0, y: 0, motion: { type: 'expr', exprX: 'd(P,Q)', exprY: '2*t+1' } };
geo.objects.push(Bp, Ap, Pp, Qp, Rp);
p = pointPos(Ap, 0); eq(p.x, 2, 'A.x = B.x/2'); eq(p.y, 1, 'A.y = B.y/2');
p = pointPos(Ap, 2); eq(p.x, 3, 'B 移动后 A 实时跟随 x'); eq(p.y, 1, 'B 移动后 A 实时跟随 y');
p = pointPos(Rp, 2); eq(p.x, 5, 'd(P,Q)=5'); eq(p.y, 5, 'y = 2*t+1 at t=2');
// 1 维：裸点名 = 数轴值
geo.dim = 1;
const Ap1 = { id: 'a1', kind: 'point', name: 'A1', x: 0, y: 0, motion: { type: 'expr', expr: 'B/2' } };
geo.objects.push(Ap1);
p = pointPos(Ap1, 2); eq(p.x, 3, '1维：A1 = B/2'); eq(p.y, 0, '1维 y 恒为 0');
geo.dim = 2;
const rayE = { id: 'r1', kind: 'ray', name: '射线1', vertexType: 'free', vx: 0, vy: 0, motion: 'expr', exprAngle: '30+10*t', angle0: 0, omega: 0, events: [] };
geo.objects.push(rayE);
eq(rayAngle(rayE, 2), 50, '射线角度表达式 30+10*t');
rayE.exprAngle = 'P.x*10';
eq(rayAngle(rayE, 0), 30, '射线角度引用点坐标 P.x*10');
const rayRef = { id: 'r2', kind: 'ray', name: '射线2', vertexType: 'free', vx: 0, vy: 0, motion: 'expr', exprAngle: '射线1.角/2', angle0: 0, omega: 0, events: [] };
geo.objects.push(rayRef);
eq(rayAngle(rayRef, 3), 15, '射线2 = 射线1.角/2（30/2）');

console.log('');
console.log('通过 ' + ok + ' 项，失败 ' + fail + ' 项');
if (fail > 0) process.exit(1);
