'use strict';

/* =====================================================================
 * Ark Maths · 方舟数学（原型 v0.1）
 * 模块：计算器表达式解析 / 单位换算 / 动点·动角几何画板
 * 纯计算函数均不依赖 DOM，可在 Node 中直接自测（见 test.mjs）
 * ===================================================================== */

/* ============================ 通用工具 ============================ */
const $ = s => document.querySelector(s);
const $$ = s => Array.from(document.querySelectorAll(s));
const round2 = v => Math.round(v * 100) / 100;
const DEG = Math.PI / 180;

function showToast(msg) {
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(showToast._h);
  showToast._h = setTimeout(() => t.classList.remove('show'), 2400);
}

function fmtNum(v) {
  if (typeof v !== 'number' || Number.isNaN(v)) return '错误';
  if (!isFinite(v)) return v > 0 ? '∞' : '-∞';
  if (Math.abs(v) < 1e-12) return '0';
  const a = Math.abs(v);
  if (a >= 1e12 || a < 1e-9) return v.toExponential(6).replace(/\.?0+e/, 'e');
  return String(parseFloat(v.toPrecision(12)));
}

function escapeHtml(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function hexToRgba(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return 'rgba(' + (n >> 16 & 255) + ',' + (n >> 8 & 255) + ',' + (n & 255) + ',' + a + ')';
}

/* JS 模板中用到的 SVG 图标 */
const ICONS = {
  play: '<svg viewBox="0 0 16 16" width="13" height="13" fill="currentColor"><path d="M5.2 3.2v9.6L13.2 8z"></path></svg>',
  pause: '<svg viewBox="0 0 16 16" width="13" height="13" fill="currentColor"><path d="M5 3.5h2.2v9H5zM8.8 3.5H11v9H8.8z"></path></svg>',
  x: '<svg viewBox="0 0 16 16" width="11" height="11" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7"></path></svg>',
};

/* ============================ 计算器 ============================ */
/* 递归下降解析器：支持 + - × ÷ ^ % ( ) 、隐式乘法（2π、3(1+2)）、
 * 常量 π e Ans、后置百分号 50%、√（可不带括号）、函数需带括号 */

function deg2rad(x, env) { return env && env.deg ? x * Math.PI / 180 : x; }
function rad2deg(x, env) { return env && env.deg ? x * 180 / Math.PI : x; }

const calcFunctions = {
  sin:  (a, e) => Math.sin(deg2rad(a[0], e)),
  cos:  (a, e) => Math.cos(deg2rad(a[0], e)),
  tan:  (a, e) => Math.tan(deg2rad(a[0], e)),
  asin: (a, e) => rad2deg(Math.asin(a[0]), e),
  acos: (a, e) => rad2deg(Math.acos(a[0]), e),
  atan: (a, e) => rad2deg(Math.atan(a[0]), e),
  sqrt: a => Math.sqrt(a[0]),
  abs:  a => Math.abs(a[0]),
  ln:   a => Math.log(a[0]),
  log:  a => Math.log10(a[0]),
  exp:  a => Math.exp(a[0]),
  round: a => Math.round(a[0]),
  floor: a => Math.floor(a[0]),
  ceil:  a => Math.ceil(a[0]),
  sign:  a => Math.sign(a[0]),
  min:  a => Math.min.apply(null, a),
  max:  a => Math.max.apply(null, a),
};

function tokenizeCalc(src) {
  const tokens = [];
  let i = 0;
  const n = src.length;
  while (i < n) {
    const c = src[i];
    if (c === ' ' || c === '\t') { i++; continue; }
    if (c === '×') { tokens.push({ t: '*' }); i++; continue; }
    if (c === '÷') { tokens.push({ t: '/' }); i++; continue; }
    if (c === '−') { tokens.push({ t: '-' }); i++; continue; }
    if ((c >= '0' && c <= '9') || c === '.') {
      let j = i;
      while (j < n && ((src[j] >= '0' && src[j] <= '9') || src[j] === '.')) j++;
      const s = src.slice(i, j);
      if (!/^(\d+\.?\d*|\.\d+)$/.test(s)) throw new Error('数字格式错误：“' + s + '”');
      tokens.push({ t: 'num', v: parseFloat(s) });
      i = j; continue;
    }
    if (c === 'π') { tokens.push({ t: 'id', v: 'pi' }); i++; continue; }
    if (c === '√') { tokens.push({ t: 'sqrt' }); i++; continue; }
    if (/[a-zA-Z]/.test(c)) {
      let j = i;
      while (j < n && /[a-zA-Z0-9]/.test(src[j])) j++;
      tokens.push({ t: 'id', v: src.slice(i, j).toLowerCase() });
      i = j; continue;
    }
    if ('+-*/^%(),'.indexOf(c) >= 0) { tokens.push({ t: c }); i++; continue; }
    throw new Error('无法识别的字符：“' + c + '”');
  }
  return tokens;
}

function evalTokens(tokens, env) {
  let pos = 0;
  const peek = () => tokens[pos];
  function expect(t, msg) {
    const tk = peek();
    if (!tk || tk.t !== t) throw new Error(msg);
    pos++;
  }
  function parseExpression() {
    let v = parseTerm();
    while (peek() && (peek().t === '+' || peek().t === '-')) {
      const op = tokens[pos++].t;
      const r = parseTerm();
      v = op === '+' ? v + r : v - r;
    }
    return v;
  }
  function parseTerm() {
    let v = parseUnary();
    for (;;) {
      const tk = peek();
      if (!tk) break;
      if (tk.t === '*' || tk.t === '/') {
        pos++;
        const r = parseUnary();
        v = tk.t === '*' ? v * r : v / r;
      } else if (tk.t === 'num' || tk.t === 'id' || tk.t === '(' || tk.t === 'sqrt') {
        // 隐式乘法：2π、3(1+2)、2√9
        const r = parseUnary();
        v = v * r;
      } else break;
    }
    return v;
  }
  function parseUnary() {
    const tk = peek();
    if (tk && (tk.t === '-' || tk.t === '+')) {
      pos++;
      const v = parseUnary();
      return tk.t === '-' ? -v : v;
    }
    if (tk && tk.t === 'sqrt') {
      pos++;
      return Math.sqrt(parseUnary());
    }
    return parsePower();
  }
  function parsePower() {
    let v = parsePrimary();
    if (peek() && peek().t === '^') {
      pos++;
      v = Math.pow(v, parseUnary()); // 右结合
    }
    while (peek() && peek().t === '%') { pos++; v = v / 100; } // 后置百分号
    return v;
  }
  function parsePrimary() {
    const tk = peek();
    if (!tk) throw new Error('表达式不完整');
    if (tk.t === 'num') { pos++; return tk.v; }
    if (tk.t === '(') {
      pos++;
      const v = parseExpression();
      expect(')', '缺少右括号 “)”');
      return v;
    }
    if (tk.t === 'id') {
      pos++;
      const name = tk.v;
      if (name === 'pi') return Math.PI;
      if (name === 'e') return Math.E;
      if (name === 'ans') return env && typeof env.ans === 'number' ? env.ans : 0;
      const fn = calcFunctions[name];
      if (!fn) throw new Error('未知名称：“' + name + '”');
      if (peek() && peek().t === '(') {
        pos++;
        const args = [parseExpression()];
        while (peek() && peek().t === ',') { pos++; args.push(parseExpression()); }
        expect(')', name + '() 缺少右括号');
        return fn(args, env);
      }
      throw new Error('函数 ' + name + ' 后需要括号，如 ' + name + '(30)');
    }
    throw new Error('意外的符号');
  }
  const v = parseExpression();
  if (pos < tokens.length) throw new Error('表达式存在多余内容');
  return v;
}

function calcExpr(expr, env) {
  const tokens = tokenizeCalc(expr);
  if (!tokens.length) throw new Error('表达式为空');
  return evalTokens(tokens, env || { deg: true, ans: 0 });
}

/* ---------- 计算器 UI ---------- */
const CALC_BUTTONS = [
  { l: 'sin', i: 'sin(', c: 'fn' }, { l: 'cos', i: 'cos(', c: 'fn' }, { l: 'tan', i: 'tan(', c: 'fn' }, { l: 'ln', i: 'ln(', c: 'fn' }, { l: 'log', i: 'log(', c: 'fn' },
  { l: '√', i: '√', c: 'fn' }, { l: '^', i: '^', c: 'fn' }, { l: '(', i: '(' }, { l: ')', i: ')' }, { l: '%', i: '%', c: 'fn' },
  { l: '7', i: '7' }, { l: '8', i: '8' }, { l: '9', i: '9' }, { l: '÷', i: '÷', c: 'op' }, { l: 'C', i: 'C', c: 'danger' },
  { l: '4', i: '4' }, { l: '5', i: '5' }, { l: '6', i: '6' }, { l: '×', i: '×', c: 'op' }, { l: '⌫', i: 'BK', c: 'danger' },
  { l: '1', i: '1' }, { l: '2', i: '2' }, { l: '3', i: '3' }, { l: '−', i: '−', c: 'op' }, { l: 'Ans', i: 'Ans', c: 'fn' },
  { l: '0', i: '0' }, { l: '.', i: '.' }, { l: 'π', i: 'π', c: 'fn' }, { l: '+', i: '+', c: 'op' }, { l: '=', i: '=', c: 'eq' },
];

const calcEnv = { deg: true, ans: 0 };
let calcHistory = [];

function initCalc(els) {
  els.calcGrid.innerHTML = CALC_BUTTONS.map(b =>
    '<button class="kbtn ' + (b.c || '') + '" data-ins="' + escapeHtml(b.i) + '">' + escapeHtml(b.l) + '</button>').join('');

  els.calcGrid.addEventListener('click', e => {
    const btn = e.target.closest('.kbtn');
    if (!btn) return;
    const ins = btn.dataset.ins;
    if (ins === 'C') {
      els.calcInput.value = '';
      els.calcResult.textContent = '0';
      els.calcResult.classList.remove('err');
      els.calcInput.focus();
    } else if (ins === 'BK') {
      backspace(els.calcInput);
    } else if (ins === '=') {
      evaluateCalc(els);
    } else {
      insertAtCaret(els.calcInput, ins);
    }
  });

  els.calcInput.addEventListener('keydown', e => {
    if (e.key === 'Enter') { e.preventDefault(); evaluateCalc(els); }
  });

  els.angleModeBtn.addEventListener('click', () => {
    calcEnv.deg = !calcEnv.deg;
    els.angleModeBtn.textContent = calcEnv.deg ? '角度制 DEG' : '弧度制 RAD';
  });

  els.clearHistory.addEventListener('click', () => { calcHistory = []; renderHistory(els); });

  els.calcHistory.addEventListener('click', e => {
    const it = e.target.closest('[data-hi]');
    if (!it) return;
    const rec = calcHistory[parseInt(it.dataset.hi, 10)];
    if (rec) { els.calcInput.value = rec.expr; els.calcInput.focus(); }
  });

  renderHistory(els);
}

function insertAtCaret(inp, text) {
  const s = inp.selectionStart == null ? inp.value.length : inp.selectionStart;
  const e = inp.selectionEnd == null ? s : inp.selectionEnd;
  inp.value = inp.value.slice(0, s) + text + inp.value.slice(e);
  const np = s + text.length;
  try { inp.setSelectionRange(np, np); } catch (_) {}
  inp.focus();
}

function backspace(inp) {
  const s = inp.selectionStart == null ? inp.value.length : inp.selectionStart;
  const e = inp.selectionEnd == null ? s : inp.selectionEnd;
  if (s === e && s > 0) {
    inp.value = inp.value.slice(0, s - 1) + inp.value.slice(e);
    try { inp.setSelectionRange(s - 1, s - 1); } catch (_) {}
  } else if (s !== e) {
    inp.value = inp.value.slice(0, s) + inp.value.slice(e);
    try { inp.setSelectionRange(s, s); } catch (_) {}
  }
  inp.focus();
}

function evaluateCalc(els) {
  const expr = els.calcInput.value.trim();
  if (!expr) return;
  try {
    const v = calcExpr(expr, calcEnv);
    const res = fmtNum(v);
    els.calcResult.textContent = res;
    els.calcResult.classList.remove('err');
    calcEnv.ans = typeof v === 'number' && isFinite(v) ? v : 0;
    calcHistory.unshift({ expr: expr, res: res });
    if (calcHistory.length > 50) calcHistory.pop();
    renderHistory(els);
  } catch (err) {
    els.calcResult.textContent = '错误：' + err.message;
    els.calcResult.classList.add('err');
  }
}

function renderHistory(els) {
  const h = els.calcHistory;
  if (!calcHistory.length) {
    h.innerHTML = '<div class="empty">暂无记录<br><small>计算结果会自动保存在这里，点击可复用</small></div>';
    return;
  }
  h.innerHTML = calcHistory.map((it, i) =>
    '<div class="history-item" data-hi="' + i + '"><div class="he">' + escapeHtml(it.expr) +
    '</div><div class="hr">= ' + escapeHtml(it.res) + '</div></div>').join('');
}

/* ============================ 单位换算 ============================ */
const UNIT_CATS = [
  { name: '长度', units: [['毫米 mm', 0.001], ['厘米 cm', 0.01], ['分米 dm', 0.1], ['米 m', 1], ['千米 km', 1000], ['英寸 in', 0.0254], ['英尺 ft', 0.3048], ['码 yd', 0.9144], ['英里 mi', 1609.344], ['海里 nmi', 1852], ['里', 500], ['尺', 1 / 3]] },
  { name: '面积', units: [['平方毫米 mm²', 1e-6], ['平方厘米 cm²', 1e-4], ['平方米 m²', 1], ['公顷 ha', 1e4], ['平方千米 km²', 1e6], ['亩', 2000 / 3], ['平方英寸 in²', 6.4516e-4], ['平方英尺 ft²', 0.09290304]] },
  { name: '体积', units: [['毫升 mL', 0.001], ['升 L', 1], ['立方米 m³', 1000], ['立方厘米 cm³', 0.001], ['立方英寸 in³', 0.016387064], ['立方英尺 ft³', 28.316846592], ['加仑(美) gal', 3.785411784]] },
  { name: '质量', units: [['毫克 mg', 1e-6], ['克 g', 0.001], ['千克 kg', 1], ['吨 t', 1000], ['两', 0.05], ['斤', 0.5], ['盎司 oz', 0.028349523125], ['磅 lb', 0.45359237]] },
  { name: '温度', special: 'temp', units: [['摄氏度 °C'], ['华氏度 °F'], ['开尔文 K']] },
  { name: '时间', units: [['毫秒 ms', 0.001], ['秒 s', 1], ['分钟 min', 60], ['小时 h', 3600], ['天 d', 86400], ['周', 604800], ['年(365天)', 31536000]] },
  { name: '速度', units: [['米/秒 m/s', 1], ['千米/时 km/h', 1 / 3.6], ['英里/时 mph', 0.44704], ['节 kn', 0.5144444444444445], ['英尺/秒 ft/s', 0.3048]] },
  { name: '数据', units: [['位 bit', 0.125], ['字节 B', 1], ['KB', 1024], ['MB', 1048576], ['GB', 1073741824], ['TB', 1099511627776]] },
  { name: '角度', units: [['度 °', 1], ['弧度 rad', 180 / Math.PI], ['梯度 gon', 0.9], ['圈 turn', 360]] },
];

function convertUnits(catIdx, fromIdx, toIdx, v) {
  const cat = UNIT_CATS[catIdx];
  if (cat.special === 'temp') {
    let c;
    if (fromIdx === 0) c = v;
    else if (fromIdx === 1) c = (v - 32) * 5 / 9;
    else c = v - 273.15;
    if (toIdx === 0) return c;
    if (toIdx === 1) return c * 9 / 5 + 32;
    return c + 273.15;
  }
  return v * cat.units[fromIdx][1] / cat.units[toIdx][1];
}

/* ---------- 单位换算 UI ---------- */
let convCat = 0, convFromIdx = 0, convToIdx = 0;

function initConvert(els) {
  els.convCats.innerHTML = UNIT_CATS.map((c, i) =>
    '<button class="chip' + (i === 0 ? ' active' : '') + '" data-cat="' + i + '">' + c.name + '</button>').join('');

  els.convCats.addEventListener('click', e => {
    const b = e.target.closest('[data-cat]');
    if (!b) return;
    $$('#convCats .chip').forEach(x => x.classList.toggle('active', x === b));
    setConvCat(els, parseInt(b.dataset.cat, 10));
  });

  els.convFromUnit.addEventListener('change', () => {
    convFromIdx = parseInt(els.convFromUnit.value, 10);
    convConvert(els, true);
  });
  els.convToUnit.addEventListener('change', () => {
    convToIdx = parseInt(els.convToUnit.value, 10);
    convConvert(els, false);
  });
  els.convFromVal.addEventListener('input', () => convConvert(els, true));
  els.convToVal.addEventListener('input', () => convConvert(els, false));

  els.convSwap.addEventListener('click', () => {
    const t = convFromIdx; convFromIdx = convToIdx; convToIdx = t;
    els.convFromUnit.value = String(convFromIdx);
    els.convToUnit.value = String(convToIdx);
    const a = els.convFromVal.value;
    els.convFromVal.value = els.convToVal.value;
    els.convToVal.value = a;
    updateConvNote(els);
  });

  setConvCat(els, 0);
}

function setConvCat(els, i) {
  convCat = i;
  const cat = UNIT_CATS[i];
  els.convFromUnit.innerHTML = cat.units.map((u, idx) => '<option value="' + idx + '">' + u[0] + '</option>').join('');
  els.convToUnit.innerHTML = els.convFromUnit.innerHTML;
  const baseIdx = cat.special === 'temp' ? 0 : cat.units.findIndex(u => u[1] === 1);
  convFromIdx = baseIdx < 0 ? 0 : baseIdx;
  convToIdx = convFromIdx === 0 ? Math.min(1, cat.units.length - 1) : 0;
  els.convFromUnit.value = String(convFromIdx);
  els.convToUnit.value = String(convToIdx);
  els.convFromVal.value = '1';
  convConvert(els, true);
}

function convConvert(els, fromEdited) {
  const src = fromEdited ? els.convFromVal : els.convToVal;
  const dst = fromEdited ? els.convToVal : els.convFromVal;
  const v = parseFloat(src.value);
  if (isNaN(v)) { dst.value = ''; updateConvNote(els); return; }
  dst.value = fmtNum(convertUnits(convCat, convFromIdx, convToIdx, v));
  updateConvNote(els);
}

function updateConvNote(els) {
  const cat = UNIT_CATS[convCat];
  const f = cat.units[convFromIdx][0];
  const t = cat.units[convToIdx][0];
  if (cat.special === 'temp') {
    els.convNote.textContent = f + ' → ' + t + '：按公式换算（°C ↔ °F ↔ K）';
    return;
  }
  els.convNote.textContent =
    '1 ' + f + ' = ' + fmtNum(convertUnits(convCat, convFromIdx, convToIdx, 1)) + ' ' + t +
    '　·　1 ' + t + ' = ' + fmtNum(convertUnits(convCat, convToIdx, convFromIdx, 1)) + ' ' + f;
}

/* ============================ 动点 · 动角 ============================ */
const PT_COLORS = ['#3b82f6', '#f59e0b', '#ef4444', '#22c55e', '#a855f7', '#06b6d4', '#f97316', '#ec4899', '#84cc16', '#14b8a6'];

const geo = {
  objects: [], selectedId: null, tool: 'select',
  dim: 2, ruler: false, snapStep: 0.5,
  simEpoch: 0, trajs: {}, _building: new Set(),
  t: 0, playing: false, speedMult: 1,
  scale: 40, cxw: 0, cyw: 0,           // scale: 每单位像素数；(cxw,cyw): 画布中心的世界坐标
  showGrid: true, showTrail: true, showGuide: true,
  trails: {}, pick: null,
  pointIdx: 0, rayIdx: 0, colorIdx: 0, seq: 0,
};

let els = {};
let gctx = null;
let drag = null;
let canvasW = 0, canvasH = 0;

function uid() { geo.seq++; return 'o' + geo.seq + '_' + Math.floor(Math.random() * 1e4); }
function getById(id) { return geo.objects.find(o => o.id === id) || null; }
function nextColor() { return PT_COLORS[geo.colorIdx++ % PT_COLORS.length]; }
function nextPointName() {
  const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
  const i = geo.pointIdx++;
  return letters[i % 26] + (i >= 26 ? String(Math.floor(i / 26)) : '');
}

function addPoint(x, y, motion) {
  const o = { id: uid(), kind: 'point', name: nextPointName(), color: nextColor(), x: x, y: y, motion: motion || { type: 'static' } };
  geo.objects.push(o);
  afterChange();
  return o;
}

function addRay(cfg) {
  const o = Object.assign({
    id: uid(), kind: 'ray', name: '射线' + (++geo.rayIdx), color: nextColor(),
    vertexType: 'free', vx: 0, vy: 0, pointId: '',
    motion: 'rotate', angle0: 0, omega: 30, amp: 45, period: 4, exprAngle: '',
  }, cfg || {});
  geo.objects.push(o);
  afterChange();
  return o;
}

function deleteObject(id) {
  const i = geo.objects.findIndex(o => o.id === id);
  if (i < 0) return;
  geo.objects.splice(i, 1);
  delete geo.trails[id];
  if (geo.selectedId === id) geo.selectedId = null;
  if (geo.pick && geo.pick.objId === id) { geo.pick = null; updateHint(); }
  afterChange();
}

function clearGeo() {
  geo.objects.length = 0;
  geo.trails = {};
  geo.selectedId = null;
  geo.pointIdx = 0; geo.rayIdx = 0;
  afterChange();
}

function afterChange() { bumpSim(); renderObjList(); renderPropPanel(); }
function selectObject(id) { geo.selectedId = id; renderObjList(); renderPropPanel(); }
function bumpSim() { geo.simEpoch++; geo.trajs = {}; }
function clearTrail(o) { delete geo.trails[o.id]; bumpSim(); }

/* ---------- 线段运动仿真：端点事件 + 遇点变速（纯函数，可自测） ---------- */
/* 到达起点/终点触发端点事件（返回/停止/全局停止）；
 * 遇到某点（可以是动点）触发变速事件：速度改变、方向改变（不变/反向/指向某点）。
 * 固定步长仿真，事件时刻线性内插，位置为精确解。 */

const SIM_DT = 1 / 120;
const ENC_PERP_MAX = 0.35; // 遇点判定的最大垂距

function initSimState(p) {
  const m = p.motion;
  const y0 = geo.dim === 1 ? 0 : p.y;
  const st = {
    pos: { x: p.x, y: y0 },
    dir: { x: 1, y: 0 },
    speed: m.speed || 0,
    stopped: false,
    stopAllAt: null,
    evState: (p.events || []).map(() => ({ done: false })),
  };
  if (m.type === 'segment') {
    const B = { x: m.bx, y: geo.dim === 1 ? 0 : m.by };
    const dx = B.x - st.pos.x, dy = B.y - st.pos.y;
    const L = Math.hypot(dx, dy);
    if (L > 1e-9) st.dir = { x: dx / L, y: dy / L };
  }
  return st;
}

// 在 st 上推进 dt：处理端点事件与遇点变速（事件时刻内插，精确）
function advance(p, st, t0, dt) {
  const m = p.motion;
  let remaining = dt;
  let guard = 0;
  const Ay = geo.dim === 1 ? 0 : p.y;
  const By = geo.dim === 1 ? 0 : m.by;
  const A = { x: p.x, y: Ay };
  const B = { x: m.bx, y: By };
  const dxAB = B.x - A.x, dyAB = B.y - A.y;
  const L = Math.hypot(dxAB, dyAB);
  if (L < 1e-9) { st.stopped = true; return; }
  const ux = dxAB / L, uy = dyAB / L;
  while (remaining > 1e-12 && !st.stopped && guard++ < 60) {
    if (m.type !== 'segment') break;
    if (!(st.speed > 0)) { st.stopped = true; break; }
    const sPrev = (st.pos.x - A.x) * ux + (st.pos.y - A.y) * uy;
    const dirDot = st.dir.x * ux + st.dir.y * uy;
    let bestTau = Infinity, bestKind = null, bestEv = -1;
    if (dirDot > 1e-9) {
      if (sPrev >= L - 1e-9) { bestTau = 0; bestKind = 'endB'; }
      else { const tau = (L - sPrev) / st.speed; if (tau <= remaining + 1e-12) { bestTau = tau; bestKind = 'endB'; } }
    } else if (dirDot < -1e-9) {
      if (sPrev <= 1e-9) { bestTau = 0; bestKind = 'endA'; }
      else { const tau = sPrev / st.speed; if (tau <= remaining + 1e-12) { bestTau = tau; bestKind = 'endA'; } }
    }
    // 遇点变速候选：相对速度法求穿越时刻（目标在步长内近似匀速）
    (p.events || []).forEach((ev, ei) => {
      const es = st.evState[ei];
      if (es.done || !ev.pointId || remaining <= 1e-12) return;
      const target = geo.objects.find(q => q.id === ev.pointId && q.id !== p.id);
      if (!target) return;
      const tp0 = pointPosCtx(target, t0, null);
      const tp1 = pointPosCtx(target, t0 + remaining, null);
      const vTx = (tp1.x - tp0.x) / remaining, vTy = (tp1.y - tp0.y) / remaining;
      const g0 = (tp0.x - st.pos.x) * st.dir.x + (tp0.y - st.pos.y) * st.dir.y;
      const rel = st.speed - (vTx * st.dir.x + vTy * st.dir.y);
      if (!(g0 > 1e-9) || !(rel > 1e-9)) return;
      const tau = g0 / rel;
      if (tau > remaining + 1e-12 || tau >= bestTau) return;
      const fT = Math.min(1, Math.max(0, tau / remaining));
      const px = st.pos.x + st.dir.x * st.speed * tau;
      const py = st.pos.y + st.dir.y * st.speed * tau;
      const tx = tp0.x + (tp1.x - tp0.x) * fT;
      const ty = tp0.y + (tp1.y - tp0.y) * fT;
      const perp = Math.abs((tx - px) * st.dir.y - (ty - py) * st.dir.x);
      if (perp <= ENC_PERP_MAX) { bestTau = tau; bestKind = 'enc'; bestEv = ei; }
      else es.done = true; // 目标不在运动路径附近，事件不生效
    });
    if (bestKind === null) {
      st.pos.x += st.dir.x * st.speed * remaining;
      st.pos.y += st.dir.y * st.speed * remaining;
      remaining = 0;
      break;
    }
    st.pos.x += st.dir.x * st.speed * bestTau;
    st.pos.y += st.dir.y * st.speed * bestTau;
    remaining -= bestTau;
    const tEv = t0 + (dt - remaining);
    if (bestKind === 'endB' || bestKind === 'endA') {
      if (bestKind === 'endB') { st.pos.x = B.x; st.pos.y = By; }
      else { st.pos.x = A.x; st.pos.y = Ay; }
      const evKey = (bestKind === 'endB' ? m.evB : m.evA) || 'turn';
      if (evKey === 'stop') st.stopped = true;
      else if (evKey === 'stopAll') {
        st.stopped = true;
        if (st.stopAllAt === null || tEv < st.stopAllAt) st.stopAllAt = tEv;
      } else { st.dir.x = -st.dir.x; st.dir.y = -st.dir.y; } // 返回
    } else {
      const ev = p.events[bestEv];
      st.evState[bestEv].done = true;
      const speed2 = Number(ev.speed2);
      if (isFinite(speed2) && speed2 >= 0) st.speed = speed2;
      if (!(st.speed > 0)) st.stopped = true;
      if (ev.dir2 === 'reverse') { st.dir.x = -st.dir.x; st.dir.y = -st.dir.y; }
      else if (ev.dir2 === 'toward' && ev.dirPointId) {
        const tgt = geo.objects.find(q => q.id === ev.dirPointId);
        if (tgt) {
          const tp = pointPosCtx(tgt, tEv, null);
          const ddx = tp.x - st.pos.x, ddy = tp.y - st.pos.y;
          const dl = Math.hypot(ddx, ddy);
          if (dl > 1e-9) { st.dir.x = ddx / dl; st.dir.y = ddy / dl; }
        }
      }
    }
  }
}

// 轨迹缓存：按 dt 网格逐步仿真，查询时线性内插
function trajPosOf(p, t) {
  if (geo._building.has(p.id)) {
    const tr = geo.trajs[p.id];
    return tr && tr.arr.length ? tr.arr[tr.arr.length - 1] : { x: p.x, y: geo.dim === 1 ? 0 : p.y };
  }
  geo._building.add(p.id);
  try {
    let tr = geo.trajs[p.id];
    if (!tr || tr.epoch !== geo.simEpoch) {
      tr = { epoch: geo.simEpoch, t: 0, arr: [{ x: p.x, y: geo.dim === 1 ? 0 : p.y }], st: initSimState(p) };
      geo.trajs[p.id] = tr;
    }
    const tSafe = Math.max(0, t);
    const targetLen = Math.ceil(tSafe / SIM_DT - 1e-9) + 1;
    let guard = 0;
    while (tr.arr.length < targetLen && guard++ < 200000) {
      advance(p, tr.st, tr.t, SIM_DT);
      tr.t += SIM_DT;
      tr.arr.push({ x: tr.st.pos.x, y: tr.st.pos.y });
    }
    const i = tSafe / SIM_DT;
    const i0 = Math.floor(i + 1e-9);
    const a = tr.arr[Math.min(i0, tr.arr.length - 1)];
    const b = tr.arr[Math.min(i0 + 1, tr.arr.length - 1)];
    const f = Math.min(1, Math.max(0, i - i0));
    return { x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f };
  } finally {
    geo._building.delete(p.id);
  }
}

// 射线事件的目标方向角（0-360）
function rayEventDir(r, ev) {
  if (!ev) return null;
  if (ev.type === 'angle') return norm360(Number(ev.angle) || 0);
  if (ev.type === 'point') {
    const v = rayVertex(r, 0);
    const dx = ev.x - v.x, dy = ev.y - v.y;
    if (Math.hypot(dx, dy) < 1e-9) return null;
    return norm360(Math.atan2(dy, dx) / DEG);
  }
  return null;
}

// 带变角速度事件的旋转：逐事件精确跳跃
function simulateRay(r, t) {
  const dirs = (r.events || [])
    .map(ev => ({ dir: rayEventDir(r, ev), omega2: Number(ev.omega2) || 0 }));
  let evi = 0, phase = r.angle0, omega = r.omega, tau = 0;
  let guard = 0;
  while (tau < t - 1e-9 && evi < dirs.length && guard++ < 2000) {
    const de = dirs[evi].dir;
    if (de === null) { evi++; continue; }
    if (Math.abs(omega) < 1e-12) break;
    const delta = omega > 0
      ? ((de - phase) % 360 + 360) % 360
      : ((phase - de) % 360 + 360) % 360;
    const dt = delta / Math.abs(omega);
    if (tau + dt >= t - 1e-12) break; // 事件在 t 或恰为 t：新角速度从 t 之后生效
    tau += dt;
    phase = de;
    omega = dirs[evi].omega2;
    evi++;
  }
  return phase + omega * (t - tau);
}

/* ---------- 运动学（纯函数，可自测） ---------- */
function pointPos(p, t) { return pointPosCtx(p, t, null); }

/* 表达式求值：支持 点坐标 B.x / B.y、两点距离 d(A,B)、射线角度 射线1.角、时间 t */
const NAME_RE = '[A-Za-z\\u4e00-\\u9fa5][A-Za-z0-9\\u4e00-\\u9fa5]*';

function makeResolver(t, visiting) {
  return name => {
    if (visiting.has(name)) return null; // 环引用阻断
    const o = geo.objects.find(q => q.name === name);
    if (!o) return null;
    visiting.add(name);
    let out;
    if (o.kind === 'point') {
      const pos = pointPosCtx(o, t, visiting);
      out = { x: pos.x, y: pos.y };
    } else {
      out = { deg: norm360(rayAngleCtx(o, t, visiting)) };
    }
    visiting.delete(name);
    return out;
  };
}

function evalGeomExpr(str, t, resolveName) {
  if (str == null || !String(str).trim()) return NaN;
  let s = String(str);
  s = s.replace(new RegExp('d\\(\\s*(' + NAME_RE + ')\\s*,\\s*(' + NAME_RE + ')\\s*\\)', 'g'), (m0, n1, n2) => {
    const a = resolveName(n1), b = resolveName(n2);
    if (!a || !b || a.deg !== undefined || b.deg !== undefined) return '(0/0)';
    return '(' + Math.hypot(a.x - b.x, a.y - b.y) + ')';
  });
  s = s.replace(new RegExp('(' + NAME_RE + ')\\.(x|y|角)', 'g'), (m0, n1, prop) => {
    const v = resolveName(n1);
    if (!v) return '(0/0)';
    if (prop === '角') return v.deg === undefined ? '(0/0)' : '(' + v.deg + ')';
    return v.x === undefined ? '(0/0)' : '(' + (prop === 'x' ? v.x : v.y) + ')';
  });
  // 裸对象名 = 该点的值（1维即数轴值；2维取横坐标）/ 射线的角度
  s = s.replace(new RegExp('(?<![A-Za-z0-9\\u4e00-\\u9fa5.])(' + NAME_RE + ')(?![A-Za-z0-9\\u4e00-\\u9fa5])', 'g'), (m0, n1) => {
    const v = resolveName(n1);
    if (!v) return m0; // 函数名/常量保持原样
    return '(' + (v.x !== undefined ? v.x : v.deg) + ')';
  });
  s = s.replace(/\bt\b/g, '(' + t + ')');
  try { return calcExpr(s, { deg: true, ans: 0 }); } catch (e) { return NaN; }
}

function pointPosCtx(p, t, visiting) {
  const m = p.motion;
  if (m.type === 'expr') {
    const vs = visiting || new Set();
    vs.add(p.name); // 阻断自引用
    const resolve = makeResolver(t, vs);
    if (geo.dim === 1) {
      const v = evalGeomExpr(m.expr, t, resolve);
      return { x: isFinite(v) ? v : p.x, y: 0 };
    }
    const ex = evalGeomExpr(m.exprX, t, resolve);
    const ey = evalGeomExpr(m.exprY, t, resolve);
    return { x: isFinite(ex) ? ex : p.x, y: isFinite(ey) ? ey : p.y };
  }
  if (m.type === 'segment') return trajPosOf(p, t);
  if (m.type === 'circle') {
    const a = (m.theta0 + m.omega * t) * DEG;
    return { x: m.cx + m.r * Math.cos(a), y: m.cy + m.r * Math.sin(a) };
  }
  return { x: p.x, y: geo.dim === 1 ? 0 : p.y };
}

function rayAngle(r, t) { return rayAngleCtx(r, t, null); }

function rayAngleCtx(r, t, visiting) {
  if (r.motion === 'expr') {
    const vs = visiting || new Set();
    vs.add(r.name);
    const a = evalGeomExpr(r.exprAngle, t, makeResolver(t, vs));
    return isFinite(a) ? a : r.angle0;
  }
  if (r.motion === 'fixed') return r.angle0;
  if (r.motion === 'rotate') {
    if (r.events && r.events.length) return simulateRay(r, t);
    return r.angle0 + r.omega * t;
  }
  if (r.motion === 'swing') return r.angle0 + r.amp * Math.sin(2 * Math.PI * t / (r.period || 4));
  return r.angle0;
}

function norm360(a) { a %= 360; if (a < 0) a += 360; return a; }

function rayVertex(r, t) {
  if (r.vertexType === 'point') {
    const p = geo.objects.find(o => o.id === r.pointId && o.kind === 'point');
    if (p) return pointPos(p, t);
  }
  return { x: r.vx, y: r.vy };
}

function defaultMotion(type, p) {
  if (type === 'segment') return { type: 'segment', bx: round2(p.x + 5), by: geo.dim === 1 ? 0 : round2(p.y), speed: 2, evA: 'turn', evB: 'turn' };
  if (type === 'circle') return { type: 'circle', cx: round2(p.x - 3), cy: geo.dim === 1 ? 0 : round2(p.y), r: 3, omega: 60, theta0: 0 };
  if (type === 'expr') return { type: 'expr', expr: '', exprX: '', exprY: '' };
  return { type: 'static' };
}

/* ---------- 视图变换 ---------- */
function w2s(x, y) { return [canvasW / 2 + (x - geo.cxw) * geo.scale, canvasH / 2 - (y - geo.cyw) * geo.scale]; }
function s2w(sx, sy) { return [geo.cxw + (sx - canvasW / 2) / geo.scale, geo.cyw - (sy - canvasH / 2) / geo.scale]; }
function evPos(e) {
  const r = els.canvas.getBoundingClientRect();
  return [e.clientX - r.left, e.clientY - r.top];
}

/* ---------- 渲染 ---------- */
function fitCanvas() {
  const r = els.wrap.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  els.canvas.width = Math.max(1, Math.round(r.width * dpr));
  els.canvas.height = Math.max(1, Math.round(r.height * dpr));
  gctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  canvasW = els.canvas.width / dpr;
  canvasH = els.canvas.height / dpr;
}

function draw() {
  if (!gctx) return;
  const ctx = gctx;
  ctx.clearRect(0, 0, canvasW, canvasH);
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, canvasW, canvasH);
  if (geo.showGrid) drawGrid(ctx);
  if (geo.showGuide) drawGuides(ctx);
  drawEventMarkers(ctx);
  if (geo.showTrail) drawTrails(ctx);
  drawRays(ctx);
  drawAngleArcs(ctx);
  drawPoints(ctx);
}

function drawGrid(ctx) {
  const scale = geo.scale;
  const topLeft = s2w(0, 0);
  const botRight = s2w(canvasW, canvasH);
  const wx0 = topLeft[0], wy0 = botRight[1], wx1 = botRight[0], wy1 = topLeft[1];
  const step = scale >= 16 ? 1 : scale >= 7 ? 5 : scale >= 2.5 ? 10 : 50;
  const o = w2s(0, 0);
  const ax = o[0], ay = o[1];

  ctx.lineWidth = 1;
  ctx.strokeStyle = 'rgba(60,60,67,0.09)';
  ctx.beginPath();
  for (let x = Math.ceil(wx0 / step) * step; x <= wx1; x += step) {
    const sx = Math.round(w2s(x, 0)[0]) + 0.5;
    ctx.moveTo(sx, 0); ctx.lineTo(sx, canvasH);
  }
  for (let y = Math.ceil(wy0 / step) * step; y <= wy1; y += step) {
    const sy = Math.round(w2s(0, y)[1]) + 0.5;
    ctx.moveTo(0, sy); ctx.lineTo(canvasW, sy);
  }
  ctx.stroke();

  ctx.strokeStyle = 'rgba(60,60,67,0.35)';
  ctx.beginPath();
  if (ax >= 0 && ax <= canvasW) { ctx.moveTo(ax, 0); ctx.lineTo(ax, canvasH); }
  if (ay >= 0 && ay <= canvasH) { ctx.moveTo(0, ay); ctx.lineTo(canvasW, ay); }
  ctx.stroke();

  if (scale * step >= 28) {
    ctx.fillStyle = 'rgba(110,110,125,0.8)';
    ctx.font = '10px Consolas, monospace';
    ctx.textAlign = 'center'; ctx.textBaseline = 'top';
    for (let x = Math.ceil(wx0 / step) * step; x <= wx1; x += step) {
      if (Math.abs(x) < 1e-9) continue;
      ctx.fillText(String(round2(x)), w2s(x, 0)[0], Math.min(Math.max(ay + 3, 3), canvasH - 14));
    }
    ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    for (let y = Math.ceil(wy0 / step) * step; y <= wy1; y += step) {
      if (Math.abs(y) < 1e-9) continue;
      ctx.fillText(String(round2(y)), Math.min(Math.max(ax - 4, 26), canvasW - 4), w2s(0, y)[1]);
    }
  }
}

function drawGuides(ctx) {
  ctx.lineWidth = 1;
  for (const o of geo.objects) {
    if (o.kind !== 'point') continue;
    const m = o.motion;
    if (m.type === 'static') continue;
    ctx.strokeStyle = 'rgba(60,60,67,0.30)';
    ctx.setLineDash([6, 5]);
    if (m.type === 'segment') {
      const a = w2s(o.x, o.y), b = w2s(m.bx, m.by);
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
      ctx.setLineDash([]);
    } else if (m.type === 'circle') {
      const c = w2s(m.cx, m.cy);
      ctx.beginPath(); ctx.arc(c[0], c[1], Math.max(1, m.r * geo.scale), 0, Math.PI * 2); ctx.stroke();
      ctx.setLineDash([]);
    }
  }
}

function trimNum(v) { const n = Number(v); return isFinite(n) ? String(round2(n)) : String(v); }

/* 画布上的变速节点标记：点事件画菱形节点，射线事件画方向刻度 */
function drawEventMarkers(ctx) {
  for (const o of geo.objects) {
    if (o.kind === 'point' && o.motion.type === 'segment' && o.events && o.events.length) {
      for (const ev of o.events) {
        const tgt = geo.objects.find(q => q.id === ev.pointId);
        if (!tgt) continue;
        const tp = pointPos(tgt, geo.t);
        const w = w2s(tp.x, tp.y);
        ctx.save();
        ctx.translate(w[0], w[1]);
        ctx.rotate(Math.PI / 4);
        ctx.fillStyle = '#ffffff';
        ctx.strokeStyle = o.color;
        ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.rect(-4.5, -4.5, 9, 9); ctx.fill(); ctx.stroke();
        ctx.restore();
        const dirTxt = ev.dir2 === 'reverse' ? ' 反向' : (ev.dir2 === 'toward' ? ' 转向' : '');
        ctx.fillStyle = o.color;
        ctx.font = '10px ui-monospace, Consolas, monospace';
        ctx.textAlign = 'left'; ctx.textBaseline = 'top';
        ctx.fillText('v→' + trimNum(ev.speed2) + dirTxt, w[0] + 10, w[1] + 12);
      }
    } else if (o.kind === 'ray' && o.motion === 'rotate' && o.events && o.events.length) {
      const v = rayVertex(o, 0);
      const vs = w2s(v.x, v.y);
      for (const ev of o.events) {
        const de = rayEventDir(o, ev);
        if (de === null) continue;
        const dx = Math.cos(de * DEG), dy = -Math.sin(de * DEG);
        const px = -dy, py = dx;
        ctx.strokeStyle = o.color;
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(vs[0] + dx * 40, vs[1] + dy * 40);
        ctx.lineTo(vs[0] + dx * 54, vs[1] + dy * 54);
        ctx.stroke();
        ctx.fillStyle = o.color;
        ctx.font = '10px ui-monospace, Consolas, monospace';
        ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
        ctx.fillText('ω→' + trimNum(ev.omega2), vs[0] + dx * 60 + px * -14, vs[1] + dy * 60 + py * -14);
      }
    }
  }
}

function drawTrails(ctx) {
  for (const o of geo.objects) {
    if (o.kind !== 'point') continue;
    const tr = geo.trails[o.id];
    if (!tr || tr.length < 2) continue;
    ctx.strokeStyle = hexToRgba(o.color, 0.45);
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    tr.forEach((pt, i) => {
      const s = w2s(pt.x, pt.y);
      if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]);
    });
    ctx.stroke();
  }
}

function drawRays(ctx) {
  const L = Math.hypot(canvasW, canvasH) + 80;
  for (const r of geo.objects) {
    if (r.kind !== 'ray') continue;
    const v = rayVertex(r, geo.t);
    const a = rayAngle(r, geo.t) * DEG;
    const dx = Math.cos(a), dy = -Math.sin(a);
    const vs = w2s(v.x, v.y);
    const vx = vs[0], vy = vs[1];
    ctx.strokeStyle = r.color;
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(vx, vy); ctx.lineTo(vx + dx * L, vy + dy * L); ctx.stroke();
    // 箭头
    const bx = vx + dx * L - dx * 14, by = vy + dy * L - dy * 14;
    const px = -dy, py = dx;
    ctx.fillStyle = r.color;
    ctx.beginPath();
    ctx.moveTo(vx + dx * L, vy + dy * L);
    ctx.lineTo(bx + px * 5, by + py * 5);
    ctx.lineTo(bx - px * 5, by - py * 5);
    ctx.closePath(); ctx.fill();
    // 名称
    ctx.font = '12px sans-serif';
    ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
    ctx.fillStyle = r.color;
    ctx.fillText(r.name, vx + dx * 60 - dy * 12, vy + dy * 60 + dx * 12);
    // 顶点
    ctx.fillStyle = 'rgba(29,29,31,0.55)';
    ctx.beginPath(); ctx.arc(vx, vy, 2.5, 0, Math.PI * 2); ctx.fill();
  }
}

function drawAngleArcs(ctx) {
  const groups = {};
  for (const r of geo.objects) {
    if (r.kind !== 'ray') continue;
    const v = rayVertex(r, geo.t);
    const key = r.vertexType === 'point'
      ? 'P:' + (r.pointId || '')
      : 'C:' + v.x.toFixed(2) + ',' + v.y.toFixed(2);
    (groups[key] = groups[key] || []).push({ v: v, a: norm360(rayAngle(r, geo.t)) });
  }
  for (const key in groups) {
    const arr = groups[key];
    if (arr.length < 2) continue;
    arr.sort((m, n) => m.a - n.a);
    const vs = w2s(arr[0].v.x, arr[0].v.y);
    const vx = vs[0], vy = vs[1];
    for (let i = 0; i < arr.length - 1; i++) {
      const a1 = arr[i].a, a2 = arr[i + 1].a;
      const d = a2 - a1;
      if (d < 0.5) continue;
      ctx.strokeStyle = 'rgba(217,119,6,0.85)';
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.arc(vx, vy, 30, -a1 * DEG, -a2 * DEG, true);
      ctx.stroke();
      const am = (a1 + a2) / 2 * DEG;
      ctx.fillStyle = '#b45309';
      ctx.font = '11px Consolas, monospace';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(d.toFixed(1) + '°', vx + Math.cos(am) * 48, vy - Math.sin(am) * 48);
    }
    ctx.fillStyle = 'rgba(217,119,6,0.9)';
    ctx.beginPath(); ctx.arc(vx, vy, 3, 0, Math.PI * 2); ctx.fill();
  }
}

function drawPoints(ctx) {
  for (const p of geo.objects) {
    if (p.kind !== 'point') continue;
    const pos = pointPos(p, geo.t);
    const s = w2s(pos.x, pos.y);
    const sx = s[0], sy = s[1];
    if (sx < -30 || sx > canvasW + 30 || sy < -30 || sy > canvasH + 30) continue;
    const sel = p.id === geo.selectedId;
    if (sel) {
      ctx.strokeStyle = hexToRgba(p.color, 0.9);
      ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(sx, sy, 11, 0, Math.PI * 2); ctx.stroke();
    }
    ctx.fillStyle = p.color;
    ctx.beginPath(); ctx.arc(sx, sy, 6, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,0.95)';
    ctx.lineWidth = 1.5; ctx.stroke();
    ctx.fillStyle = '#1d1d1f';
    ctx.font = 'bold 12px sans-serif';
    ctx.textAlign = 'left'; ctx.textBaseline = 'bottom';
    ctx.fillText(p.name, sx + 8, sy - 6);
  }
}

/* ---------- 主循环 ---------- */
let lastTs = null;
function loop(ts) {
  requestAnimationFrame(loop);
  if (!els.tabGeo) return;
  const dt = lastTs == null ? 0 : Math.min((ts - lastTs) / 1000, 0.1);
  lastTs = ts;
  if (!els.tabGeo.classList.contains('active')) return;
  if (geo.playing) {
    geo.t += dt * geo.speedMult;
    // 先构建轨迹，再检查「全局停止」端点事件
    for (const o of geo.objects) {
      if (o.kind === 'point' && o.motion.type === 'segment') pointPos(o, geo.t);
    }
    let capT = null;
    for (const o of geo.objects) {
      if (o.kind !== 'point' || o.motion.type !== 'segment') continue;
      const tr = geo.trajs[o.id];
      if (tr && tr.st && tr.st.stopAllAt != null && geo.t >= tr.st.stopAllAt - 1e-9) {
        capT = capT === null ? tr.st.stopAllAt : Math.min(capT, tr.st.stopAllAt);
      }
    }
    if (capT !== null) {
      geo.t = capT;
      togglePlay();
      showToast('全局停止：动点到达设定端点（t = ' + capT.toFixed(2) + ' s）');
    }
    recordTrails();
    els.geoTime.textContent = 't = ' + geo.t.toFixed(2) + ' s';
  }
  updateLiveReadout();
  draw();
}

function recordTrails() {
  for (const p of geo.objects) {
    if (p.kind !== 'point' || p.motion.type === 'static') continue;
    const pos = pointPos(p, geo.t);
    const tr = geo.trails[p.id] = geo.trails[p.id] || [];
    const last = tr[tr.length - 1];
    if (!last || Math.hypot(pos.x - last.x, pos.y - last.y) > 0.02) {
      tr.push({ x: pos.x, y: pos.y });
      if (tr.length > 1500) tr.shift();
    }
  }
}

function updateLiveReadout() {
  const el = document.getElementById('liveReadout');
  if (!el) return;
  const o = getById(geo.selectedId);
  if (!o) { el.textContent = ''; return; }
  if (o.kind === 'point') {
    const p = pointPos(o, geo.t);
    el.textContent = '当前位置 (' + p.x.toFixed(2) + ', ' + p.y.toFixed(2) + ')';
  } else {
    el.textContent = '当前方向角 θ = ' + norm360(rayAngle(o, geo.t)).toFixed(1) + '°';
  }
}

/* ---------- 交互 ---------- */
function setTool(t) {
  geo.tool = t;
  $$('.geo-toolbar [data-tool]').forEach(b => b.classList.toggle('active', b.dataset.tool === t));
  els.canvas.style.cursor = t === 'select' ? 'default' : 'crosshair';
}

function updateHint(text) {
  if (text) {
    els.geoHint.textContent = text;
    els.geoHint.style.display = 'block';
  } else {
    els.geoHint.style.display = 'none';
  }
}

function setDim(d) {
  if (geo.dim === d) return;
  geo.dim = d;
  if (d === 1) {
    for (const o of geo.objects) {
      if (o.kind !== 'point') continue;
      o.y = 0;
      if (o.motion.type === 'segment') o.motion.by = 0;
    }
  }
  bumpSim();
  els.dim1Btn.classList.toggle('active', d === 1);
  els.dim2Btn.classList.toggle('active', d === 2);
  afterChange();
  showToast(d === 1 ? '1 维（数轴）模式：点沿横轴运动' : '2 维（平面）模式');
}

function togglePlay() {
  geo.playing = !geo.playing;
  if (els.playLabel) els.playLabel.textContent = geo.playing ? '暂停' : '播放';
  if (els.playIcon) els.playIcon.innerHTML = geo.playing ? ICONS.pause : ICONS.play;
  els.playBtn.classList.toggle('active', geo.playing);
}

function resetTime() {
  geo.t = 0;
  geo.trails = {};
  geo.trajs = {};
  els.geoTime.textContent = 't = 0.00 s';
}

function updateZoomLabel() {
  els.zoomLabel.textContent = Math.round(geo.scale / 40 * 100) + '%';
}

function zoomBy(f) {
  geo.scale = Math.min(200, Math.max(4, geo.scale * f));
  updateZoomLabel();
}

function hitPoint(sx, sy) {
  let best = null, bd = 12;
  for (const p of geo.objects) {
    if (p.kind !== 'point') continue;
    const pos = pointPos(p, geo.t);
    const s = w2s(pos.x, pos.y);
    const d = Math.hypot(s[0] - sx, s[1] - sy);
    if (d < bd) { bd = d; best = p; }
  }
  return best;
}

function onCanvasDown(e) {
  e.preventDefault();
  const sp = evPos(e);
  const wp = s2w(sp[0], sp[1]);
  if (geo.pick) { applyPick(wp[0], wp[1]); return; }
  if (geo.tool === 'addPoint') {
    const s = snapW(wp);
    const p = addPoint(round2(s[0]), round2(s[1]));
    selectObject(p.id);
    setTool('select');
    return;
  }
  if (geo.tool === 'addRay') {
    const s = snapW(wp);
    const r = addRay({ vertexType: 'free', vx: round2(s[0]), vy: round2(s[1]), motion: 'rotate', angle0: 0, omega: 30 });
    selectObject(r.id);
    setTool('select');
    return;
  }
  const hit = hitPoint(sp[0], sp[1]);
  if (hit) {
    selectObject(hit.id);
    if (hit.motion.type === 'static') drag = { type: 'point', id: hit.id };
    else showToast('该点由轨迹驱动：请在右侧「属性」面板调整轨迹参数');
  } else {
    drag = { type: 'pan', sx: sp[0], sy: sp[1], cx0: geo.cxw, cy0: geo.cyw };
  }
}

function onCanvasMove(e) {
  if (!drag) return;
  const sp = evPos(e);
  const wp = s2w(sp[0], sp[1]);
  if (drag.type === 'point') {
    const p = getById(drag.id);
    if (p && p.motion.type === 'static') {
      p.x = round2(snapV(wp[0]));
      p.y = geo.dim === 1 ? 0 : round2(snapV(wp[1]));
      bumpSim();
    }
  } else if (drag.type === 'pan') {
    geo.cxw = drag.cx0 - (sp[0] - drag.sx) / geo.scale;
    geo.cyw = drag.cy0 + (sp[1] - drag.sy) / geo.scale;
  }
}

function onWheel(e) {
  e.preventDefault();
  const sp = evPos(e);
  const k = e.deltaY < 0 ? 1.12 : 1 / 1.12;
  const ns = Math.min(200, Math.max(4, geo.scale * k));
  const wp = s2w(sp[0], sp[1]);
  geo.scale = ns;
  geo.cxw = wp[0] - (sp[0] - canvasW / 2) / ns;
  geo.cyw = wp[1] + (sp[1] - canvasH / 2) / ns;
  updateZoomLabel();
}

function onKeyDown(e) {
  const ae = document.activeElement;
  const tag = ae ? ae.tagName : '';
  const typing = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
  if (e.key === 'Escape' && geo.pick) { geo.pick = null; updateHint(); return; }
  if (!els.tabGeo || !els.tabGeo.classList.contains('active') || typing) return;
  if (e.code === 'Space') { e.preventDefault(); togglePlay(); }
  else if (e.key === 'Delete' && geo.selectedId) { deleteObject(geo.selectedId); }
}

function nearestPointWorld(wx, wy, maxD) {
  let best = null, bp = null, bd = maxD;
  for (const q of geo.objects) {
    if (q.kind !== 'point') continue;
    const pos = pointPos(q, geo.t);
    const d = Math.hypot(wx - pos.x, wy - pos.y);
    if (d < bd) { bd = d; best = pos; bp = q; }
  }
  return bp ? { p: bp, x: best.x, y: best.y } : null;
}

function snapV(v) { return geo.ruler ? Math.round(v / geo.snapStep) * geo.snapStep : v; }
function snapW(wp) {
  const x = snapV(wp[0]);
  const y = geo.dim === 1 ? 0 : snapV(wp[1]);
  return [x, y];
}

function applyPick(wx, wy) {
  const spec = geo.pick;
  geo.pick = null;
  updateHint();

  // 变速事件目标：拾取已有的点（记录其 id，可以是动点）
  if (spec.mode === 'evPoint') {
    const o = getById(spec.objId);
    const ev = o && o.events ? o.events[spec.ev] : null;
    if (!ev) return;
    const hit = nearestPointWorld(wx, wy, 16 / geo.scale);
    if (!hit) { showToast('请点击一个已有的点（可先用「添加点」创建）'); return; }
    ev.pointId = hit.p.id;
    clearTrail(o);
    afterChange();
    return;
  }

  // 常规拾取：吸附最近的点
  let px = round2(wx), py = round2(wy), snapped = false;
  const near = nearestPointWorld(wx, wy, 12 / geo.scale);
  if (near) { px = round2(near.x); py = round2(near.y); snapped = true; }
  px = snapV(px);
  py = geo.dim === 1 ? 0 : snapV(py);

  const o = getById(spec.objId);
  if (!o) return;
  if (spec.mode === 'r') {
    const m = o.motion;
    m.r = round2(Math.hypot(px - m.cx, py - m.cy));
  } else if (spec.path === 'motion.b') {
    o.motion.bx = px; o.motion.by = py;
  } else if (spec.path === 'motion.c') {
    o.motion.cx = px; o.motion.cy = py;
  } else if (spec.path === 'vertex') {
    o.vx = px; o.vy = py;
  }
  clearTrail(o);
  afterChange();
  if (snapped) showToast('已吸附到最近的点');
}

/* ---------- 属性面板 ---------- */
function onPropInput(e) {
  const el = e.target;
  const o = getById(geo.selectedId);
  if (!o) return;
  if (el.dataset.bindwp !== undefined) {
    const parts = el.dataset.bindwp.split('.');
    const idx = parseInt(parts[0], 10);
    if (o.motion.pts && o.motion.pts[idx]) o.motion.pts[idx][parts[1]] = Number(el.value) || 0;
    clearTrail(o);
    renderObjList();
    return;
  }
  if (el.dataset.bindEv !== undefined) {
    const parts = el.dataset.bindEv.split('.');
    const idx = parseInt(parts[0], 10);
    if (o.events && o.events[idx]) {
      const key = parts[1];
      const cur = o.events[idx][key];
      o.events[idx][key] = typeof cur === 'number' ? (Number(el.value) || 0) : el.value;
      clearTrail(o);
      renderObjList();
      if (key === 'dir2') renderPropPanel();
    }
    return;
  }
  if (el.dataset.evtype !== undefined) {
    const idx = parseInt(el.dataset.evtype, 10);
    if (o.events && o.events[idx]) {
      o.events[idx] = rebuildEvent(o, idx, el.value);
      clearTrail(o);
      renderObjList();
      renderPropPanel();
    }
    return;
  }
  const b = el.dataset.bind;
  if (!b) return;
  if (b === 'motion.type') {          // 点：切换运动类型 → 重建默认参数
    o.motion = defaultMotion(el.value, o);
    clearTrail(o);
    afterChange();
    return;
  }
  if (b === 'motion') {               // 射线：切换运动方式
    o.motion = el.value;
    clearTrail(o);
    renderObjList();
    renderPropPanel();
    return;
  }
  if (b === 'vertexType') {           // 射线：顶点类型（'free' 或点 id）
    if (el.value === 'free') o.vertexType = 'free';
    else { o.vertexType = 'point'; o.pointId = el.value; }
    renderObjList();
    renderPropPanel();
    return;
  }
  setByPath(o, b, el.value);
  clearTrail(o);
  renderObjList();
}

function onPropClick(e) {
  const del = e.target.closest('[data-delwp]');
  if (del) {
    const o = getById(geo.selectedId);
    const i = parseInt(del.dataset.delwp, 10);
    if (o && o.motion.pts) { o.motion.pts.splice(i, 1); clearTrail(o); afterChange(); }
    return;
  }
  const add = e.target.closest('[data-addev]');
  if (add) {
    const o = getById(geo.selectedId);
    if (o) {
      o.events = o.events || [];
      o.events.push(o.kind === 'point' ? defaultPointEvent(o) : defaultRayEvent(o));
      clearTrail(o);
      afterChange();
    }
    return;
  }
  const delev = e.target.closest('[data-delev]');
  if (delev) {
    const o = getById(geo.selectedId);
    const i = parseInt(delev.dataset.delev, 10);
    if (o && o.events) { o.events.splice(i, 1); clearTrail(o); afterChange(); }
    return;
  }
  const dirBtn = e.target.closest('[data-dir]');
  if (dirBtn) {
    const o = getById(geo.selectedId);
    if (o && o.motion.type === 'segment') {
      const m = o.motion;
      const mid = (o.x + m.bx) / 2;
      const half = Math.abs(m.bx - o.x) / 2;
      o.x = round2(dirBtn.dataset.dir === 'right' ? mid - half : mid + half);
      m.bx = round2(dirBtn.dataset.dir === 'right' ? mid + half : mid - half);
      clearTrail(o);
      afterChange();
    }
    return;
  }
  const pk = e.target.closest('[data-pick]');
  if (pk) {
    const v = pk.dataset.pick;
    const spec = { objId: geo.selectedId };
    if (v === 'motion.r') spec.mode = 'r';
    else if (v.indexOf('evPoint:') === 0) { spec.mode = 'evPoint'; spec.ev = parseInt(v.slice(8), 10); }
    else { spec.mode = 'xy'; spec.path = v; }
    geo.pick = spec;
    updateHint(spec.mode === 'evPoint'
      ? '请点击画布上已有的点（可先用「添加点」创建）· Esc 取消'
      : '请在画布上点击选取位置（自动吸附最近的点）· Esc 取消');
  }
}

function setByPath(o, path, val) {
  const parts = path.split('.');
  let tgt = o;
  for (let i = 0; i < parts.length - 1; i++) tgt = tgt[parts[i]];
  const key = parts[parts.length - 1];
  tgt[key] = typeof tgt[key] === 'number' ? (Number(val) || 0) : val;
}

function numRow(label, bind, val, unit) {
  return '<div class="prop-row"><label>' + label + (unit ? '<small>' + unit + '</small>' : '') +
    '</label><input type="text" inputmode="decimal" data-bind="' + bind + '" value="' + val + '"></div>';
}

/* ---------- 变速事件 UI ---------- */
const ENDEV_OPTS = [['turn', '返回'], ['stop', '停止'], ['stopAll', '全局停止']];

function defaultPointEvent(p) {
  return { id: uid(), pointId: '', speed2: round2((p.motion.speed || 2) / 2), dir2: 'keep', dirPointId: '' };
}

function defaultRayEvent(r) {
  return { id: uid(), type: 'angle', angle: round2(norm360(r.angle0) + 90), omega2: round2((r.omega || 30) / 2) };
}

function rebuildEvent(o, i, type) {
  const old = (o.events && o.events[i]) || {};
  const keepW = old.omega2 != null ? old.omega2 : round2((o.omega || 30) / 2);
  if (type === 'point') {
    const v = rayVertex(o, 0);
    const a = (norm360(o.angle0) + 90) * DEG;
    return { id: uid(), type: 'point', x: round2(v.x + Math.cos(a) * 3), y: round2(v.y + Math.sin(a) * 3), omega2: keepW };
  }
  return { id: uid(), type: 'angle', angle: round2(norm360(o.angle0) + 90), omega2: keepW };
}

function pointSelect(bind, val, others) {
  return '<select class="ev-type" data-bind-ev="' + bind + '">' +
    '<option value=""' + (!val ? ' selected' : '') + '>未选择</option>' +
    others.map(q => '<option value="' + q.id + '"' + (q.id === val ? ' selected' : '') + '>点 ' + q.name + '</option>').join('') +
    '</select>';
}

function pointEventsHtml(p) {
  const evs = p.events || [];
  const others = geo.objects.filter(q => q.kind === 'point' && q.id !== p.id);
  let html = '<div class="ev-head"><span>变速事件</span><button class="mini-btn accent" data-addev="1">＋ 添加</button></div>';
  if (!evs.length) {
    html += '<div class="ev-hint">动点到达所选点的位置时，速度与方向改变。目标点可以直接选动点。</div>';
    return html;
  }
  html += '<div class="ev-list">';
  evs.forEach((ev, i) => {
    const dirSel = '<select class="ev-type" data-bind-ev="' + i + '.dir2">' +
      '<option value="keep"' + (ev.dir2 === 'keep' ? ' selected' : '') + '>不变</option>' +
      '<option value="reverse"' + (ev.dir2 === 'reverse' ? ' selected' : '') + '>反向</option>' +
      '<option value="toward"' + (ev.dir2 === 'toward' ? ' selected' : '') + '>指向某点</option>' +
      '</select>';
    html += '<div class="ev-item">' +
      '<div class="ev-row"><span class="ev-label">遇到</span>' + pointSelect(i + '.pointId', ev.pointId, others) +
      '<button class="mini-btn" data-pick="evPoint:' + i + '">拾取</button>' +
      '<span class="spacer-sm"></span><button class="del" data-delev="' + i + '" title="删除">' + ICONS.x + '</button></div>' +
      '<div class="ev-row"><span class="ev-label">速度变为</span>' +
      '<input type="text" inputmode="decimal" class="ev-num" data-bind-ev="' + i + '.speed2" value="' + ev.speed2 + '">' +
      '<span class="ev-label">单位/秒</span></div>' +
      '<div class="ev-row"><span class="ev-label">方向</span>' + dirSel +
      (ev.dir2 === 'toward' ? pointSelect(i + '.dirPointId', ev.dirPointId, others) : '') +
      (!ev.pointId ? '<span class="ev-warn">未选择目标点</span>' : '') +
      '</div></div>';
  });
  html += '</div>';
  return html;
}

function rayEventsHtml(r) {
  const evs = r.events || [];
  let html = '<div class="ev-head"><span>变速事件</span><button class="mini-btn accent" data-addev="1">＋ 添加</button></div>';
  if (!evs.length) {
    html += '<div class="ev-hint">添加后，射线转到目标方向时角速度自动改变。</div>';
    return html;
  }
  html += '<div class="ev-list">';
  evs.forEach((ev, i) => {
    const targetHtml = ev.type === 'angle'
      ? '<span class="ev-label">角度</span>' +
        '<input type="text" inputmode="decimal" class="ev-num" data-bind-ev="' + i + '.angle" value="' + ev.angle + '">' +
        '<span class="ev-label">°</span>'
      : '<span class="ev-target">点方向 (' + ev.x + ', ' + ev.y + ')</span>' +
        '<button class="mini-btn" data-pick="evPoint:' + i + '">拾取</button>';
    html += '<div class="ev-item">' +
      '<div class="ev-row"><select class="ev-type" data-evtype="' + i + '">' +
      '<option value="point"' + (ev.type === 'point' ? ' selected' : '') + '>转向某点方向</option>' +
      '<option value="angle"' + (ev.type === 'angle' ? ' selected' : '') + '>转到指定角度</option>' +
      '</select><span class="spacer-sm"></span><button class="del" data-delev="' + i + '" title="删除">' + ICONS.x + '</button></div>' +
      '<div class="ev-row">' + targetHtml + '</div>' +
      '<div class="ev-row"><span class="ev-label">角速度变为</span>' +
      '<input type="text" inputmode="decimal" class="ev-num" data-bind-ev="' + i + '.omega2" value="' + ev.omega2 + '">' +
      '<span class="ev-label">°/s</span></div></div>';
  });
  html += '</div>';
  return html;
}

function xyRow(label, bx, by, vx, vy, pickPath) {
  return '<div class="prop-row"><label>' + label + '</label><span class="xy">' +
    '<input type="text" inputmode="decimal" data-bind="' + bx + '" value="' + vx + '">' +
    '<input type="text" inputmode="decimal" data-bind="' + by + '" value="' + vy + '">' +
    (pickPath ? '<button class="mini-btn" data-pick="' + pickPath + '">拾取</button>' : '') +
    '</span></div>';
}

function rowSelect(label, bind, opts, val) {
  return '<div class="prop-row"><label>' + label + '</label><select data-bind="' + bind + '">' +
    opts.map(o => '<option value="' + escapeHtml(String(o[0])) + '"' +
      (String(o[0]) === String(val) ? ' selected' : '') + '>' + o[1] + '</option>').join('') +
    '</select></div>';
}

function renderPropPanel() {
  const panel = els.propPanel;
  const o = getById(geo.selectedId);
  if (!o) {
    panel.innerHTML = '<div class="empty">未选中对象<br><small>点击画布中的点，或在「对象」列表中选择</small></div>';
    return;
  }
  if (o.kind === 'point') {
    const m = o.motion;
    let html = '<div class="prop-title"><span class="dot" style="background:' + o.color + '"></span>点 ' + o.name + '</div>';
    html += '<div class="live" id="liveReadout"></div>';
    const typeOpts = geo.dim === 1
      ? [['static', '静止'], ['segment', '线段运动'], ['expr', '表达式定位']]
      : [['static', '静止'], ['segment', '线段运动'], ['circle', '圆周运动'], ['expr', '表达式定位']];
    html += rowSelect('运动类型', 'motion.type', typeOpts, m.type);
    if (m.type === 'segment') {
      if (geo.dim === 1) {
        html += numRow('起点值', 'x', o.x, '');
        html += numRow('终点值', 'motion.bx', m.bx, '');
        html += '<div class="prop-row"><label>快速方向</label><span class="xy">' +
          '<button class="mini-btn" data-dir="left">← 向左</button>' +
          '<button class="mini-btn" data-dir="right">向右 →</button></span></div>';
      } else {
        html += xyRow('起点 (x, y)', 'x', 'y', o.x, o.y, null);
        html += xyRow('终点 (x, y)', 'motion.bx', 'motion.by', m.bx, m.by, 'motion.b');
      }
      html += numRow('速度', 'motion.speed', m.speed, '单位/秒');
      html += rowSelect('到达终点后', 'motion.evB', ENDEV_OPTS, m.evB);
      html += rowSelect('到达起点后', 'motion.evA', ENDEV_OPTS, m.evA);
      html += pointEventsHtml(o);
    } else if (m.type === 'circle') {
      html += xyRow('圆心 O', 'motion.cx', 'motion.cy', m.cx, m.cy, 'motion.c');
      html += '<div class="prop-row"><label>半径 r</label><span class="xy">' +
        '<input type="text" inputmode="decimal" data-bind="motion.r" value="' + m.r + '">' +
        '<button class="mini-btn" data-pick="motion.r">拾取</button></span></div>';
      html += numRow('角速度 ω', 'motion.omega', m.omega, '°/s（负=顺时针）');
      html += numRow('初始角 θ0', 'motion.theta0', m.theta0, '°');
    } else if (m.type === 'expr') {
      if (geo.dim === 1) {
        html += '<div class="prop-row"><label>值表达式<small>如 B/2、2*t+1</small></label><input type="text" spellcheck="false" data-bind="motion.expr" value="' + escapeHtml(m.expr || '') + '"></div>';
        html += numRow('缺省值', 'x', o.x, '');
        html += '<div class="ev-hint">可用：B（点 B 的值）· d(A,B)（两点距离）· t（时间/秒）· π e · sin cos sqrt…</div>';
      } else {
        html += '<div class="prop-row"><label>X 表达式<small>如 B.x/2</small></label><input type="text" spellcheck="false" data-bind="motion.exprX" value="' + escapeHtml(m.exprX || '') + '"></div>';
        html += '<div class="prop-row"><label>Y 表达式<small>如 B.y/2</small></label><input type="text" spellcheck="false" data-bind="motion.exprY" value="' + escapeHtml(m.exprY || '') + '"></div>';
        html += xyRow('缺省位置', 'x', 'y', o.x, o.y, null);
        html += '<div class="ev-hint">可用：B（B 的横坐标）· B.x、B.y · d(A,B) · t · π e · sin cos sqrt…</div>';
      }
    } else {
      html += geo.dim === 1 ? numRow('值', 'x', o.x, '') : xyRow('位置 (x, y)', 'x', 'y', o.x, o.y, null);
    }
    panel.innerHTML = html;
  } else {
    let html = '<div class="prop-title"><span class="dot" style="background:' + o.color + '"></span>' + o.name + '</div>';
    html += '<div class="live" id="liveReadout"></div>';
    const pointOpts = [['free', '自由位置']].concat(
      geo.objects.filter(p => p.kind === 'point').map(p => [p.id, '点 ' + p.name]));
    html += rowSelect('顶点', 'vertexType', pointOpts, o.vertexType === 'point' ? o.pointId : 'free');
    if (o.vertexType === 'free') {
      html += xyRow('顶点 (x, y)', 'vx', 'vy', o.vx, o.vy, 'vertex');
    }
    html += rowSelect('运动方式', 'motion', [
      ['fixed', '固定方向'], ['rotate', '匀速旋转'], ['swing', '往复摆动'], ['expr', '表达式定向'],
    ], o.motion);
    html += numRow('初始角', 'angle0', o.angle0, '°');
    if (o.motion === 'rotate') {
      html += numRow('角速度 ω', 'omega', o.omega, '°/s（负=顺时针）');
      html += rayEventsHtml(o);
    }
    if (o.motion === 'expr') {
      html += '<div class="prop-row"><label>角度表达式<small>输出角度 °，如 30+10*t</small></label><input type="text" spellcheck="false" data-bind="exprAngle" value="' + escapeHtml(o.exprAngle || '') + '"></div>';
      html += numRow('缺省角度', 'angle0', o.angle0, '°');
      html += '<div class="ev-hint">可用：t（时间/秒）· B.x、B.y（点坐标）· 射线1.角（其他射线当前角度）· d(A,B)</div>';
    }
    if (o.motion === 'swing') {
      html += numRow('摆动幅度', 'amp', o.amp, '°');
      html += numRow('周期 T', 'period', o.period, '秒');
    }
    panel.innerHTML = html;
  }
}

/* ---------- 对象列表 ---------- */
function modeLabel(m) {
  return { bounce: '往返', loop: '循环', pingpong: '往返', cycle: '循环', once: '单次' }[m] || m;
}

function evSuffix(o) { return o.events && o.events.length ? ' ·变速' + o.events.length : ''; }

function describe(o) {
  if (o.kind === 'point') {
    const m = o.motion;
    if (m.type === 'static') return '静止';
    if (m.type === 'segment') return '线段 v=' + m.speed + evSuffix(o);
    if (m.type === 'circle') return '圆周 r=' + m.r + ' ω=' + m.omega + '°/s';
    if (m.type === 'expr') return '表达式';
  } else {
    if (o.motion === 'fixed') return '固定 ' + o.angle0 + '°';
    if (o.motion === 'rotate') return '旋转 ω=' + o.omega + '°/s' + evSuffix(o);
    if (o.motion === 'swing') return '摆动 ±' + o.amp + '° T=' + o.period + 's';
    if (o.motion === 'expr') return '表达式';
  }
  return '';
}

function renderObjList() {
  const list = els.objList;
  if (!geo.objects.length) {
    list.innerHTML = '<div class="empty">暂无对象<br><small>用上方工具添加点 / 射线，或点击「载入示例」</small></div>';
    els.objCount.textContent = '';
    return;
  }
  const pts = geo.objects.filter(o => o.kind === 'point');
  const rays = geo.objects.filter(o => o.kind === 'ray');
  const mk = o => {
    const item = document.createElement('div');
    item.className = 'obj-item' + (o.id === geo.selectedId ? ' selected' : '');
    item.dataset.id = o.id;
    item.innerHTML = '<span class="dot" style="background:' + o.color + '"></span>' +
      '<span class="obj-name">' + o.name + '</span>' +
      '<span class="obj-desc">' + describe(o) + '</span>' +
      '<button class="del" data-del="' + o.id + '" title="删除">' + ICONS.x + '</button>';
    return item;
  };
  list.innerHTML = '';
  if (pts.length) {
    const h = document.createElement('div');
    h.className = 'group-h'; h.textContent = '点';
    list.appendChild(h);
    pts.forEach(p => list.appendChild(mk(p)));
  }
  if (rays.length) {
    const h = document.createElement('div');
    h.className = 'group-h'; h.textContent = '射线';
    list.appendChild(h);
    rays.forEach(r => list.appendChild(mk(r)));
  }
  els.objCount.textContent = geo.objects.length + ' 个';
}

/* ---------- 示例 ---------- */
function loadDemo(silent) {
  clearGeo();
  const A = addPoint(0, 0);
  A.motion = { type: 'segment', bx: 6, by: 0, speed: 1.2, evA: 'turn', evB: 'turn' };
  const M = addPoint(3, 0);
  A.events = [{ id: uid(), pointId: M.id, speed2: 2.4, dir2: 'keep', dirPointId: '' }]; // 遇到点 B 后变速
  const C = addPoint(3.5, 3);
  C.motion = { type: 'circle', cx: 1, cy: 3, r: 2.5, omega: 45, theta0: 0 };
  const E = addPoint(0, 0);
  E.motion = { type: 'expr', expr: 'A/2', exprX: 'A.x/2', exprY: '0' }; // E 的值恒为 A 的一半
  addRay({ vertexType: 'free', vx: 0, vy: 0, motion: 'fixed', angle0: 0 });
  const R = addRay({ vertexType: 'free', vx: 0, vy: 0, motion: 'rotate', angle0: 0, omega: 20 });
  R.events = [{ id: uid(), type: 'angle', angle: 120, omega2: 45 }]; // 转过 120° 后角速度改变
  addRay({ vertexType: 'free', vx: 0, vy: 0, motion: 'fixed', angle0: 60 });
  geo.selectedId = null;
  afterChange();
  if (!silent) showToast('示例已载入：A 遇到点 B 变速 · E = A/2 实时跟随 · 圆周 · 射线转过 120° 变角速度');
}

/* ---------- 几何初始化 ---------- */
function initGeo() {
  $$('.geo-toolbar [data-tool]').forEach(btn =>
    btn.addEventListener('click', () => setTool(btn.dataset.tool)));

  els.playBtn.addEventListener('click', togglePlay);
  els.resetBtn.addEventListener('click', resetTime);
  els.speedSel.addEventListener('change', () => { geo.speedMult = parseFloat(els.speedSel.value) || 1; });
  els.chkGrid.addEventListener('change', () => { geo.showGrid = els.chkGrid.checked; });
  els.chkTrail.addEventListener('change', () => { geo.showTrail = els.chkTrail.checked; });
  els.chkGuide.addEventListener('change', () => { geo.showGuide = els.chkGuide.checked; });
  els.dim1Btn.addEventListener('click', () => setDim(1));
  els.dim2Btn.addEventListener('click', () => setDim(2));
  els.chkRuler.addEventListener('change', () => { geo.ruler = els.chkRuler.checked; });
  els.snapStepSel.addEventListener('change', () => { geo.snapStep = parseFloat(els.snapStepSel.value) || 0.5; });

  els.zoomIn.addEventListener('click', () => zoomBy(1.25));
  els.zoomOut.addEventListener('click', () => zoomBy(0.8));
  els.zoomReset.addEventListener('click', () => { geo.scale = 40; geo.cxw = 0; geo.cyw = 0; updateZoomLabel(); });

  els.demoBtn.addEventListener('click', () => loadDemo(false));
  els.clearGeoBtn.addEventListener('click', () => { clearGeo(); showToast('画布已清空'); });

  els.objList.addEventListener('click', e => {
    const del = e.target.closest('[data-del]');
    if (del) { deleteObject(del.dataset.del); return; }
    const item = e.target.closest('.obj-item');
    if (item) selectObject(item.dataset.id);
  });

  els.propPanel.addEventListener('input', onPropInput);
  els.propPanel.addEventListener('change', onPropInput);
  els.propPanel.addEventListener('click', onPropClick);

  els.canvas.addEventListener('mousedown', onCanvasDown);
  els.canvas.addEventListener('mousemove', e => {
    const sp = evPos(e);
    const wp = s2w(sp[0], sp[1]);
    const rx = geo.ruler ? snapV(wp[0]) : wp[0];
    const ry = geo.dim === 1 ? 0 : (geo.ruler ? snapV(wp[1]) : wp[1]);
    els.geoCoords.textContent = 'x = ' + rx.toFixed(2) + '    y = ' + ry.toFixed(2);
  });
  els.canvas.addEventListener('mouseleave', () => { if (!drag) els.geoCoords.textContent = ''; });
  window.addEventListener('mousemove', onCanvasMove);
  window.addEventListener('mouseup', () => { drag = null; });
  els.canvas.addEventListener('wheel', onWheel, { passive: false });
  document.addEventListener('keydown', onKeyDown);

  new ResizeObserver(fitCanvas).observe(els.wrap);
  fitCanvas();
  setTool('select');
  renderObjList();
  renderPropPanel();
}

/* ============================ 页面初始化 ============================ */
function init() {
  els = {
    tabs: $('#tabs'),
    calcInput: $('#calcInput'), calcResult: $('#calcResult'),
    angleModeBtn: $('#angleModeBtn'), calcGrid: $('#calcGrid'),
    calcHistory: $('#calcHistory'), clearHistory: $('#clearHistory'),
    convCats: $('#convCats'), convFromVal: $('#convFromVal'), convFromUnit: $('#convFromUnit'),
    convToVal: $('#convToVal'), convToUnit: $('#convToUnit'),
    convSwap: $('#convSwap'), convNote: $('#convNote'),
    tabGeo: $('#tab-geo'),
    canvas: $('#geoCanvas'), wrap: $('#geoCanvasWrap'),
    geoHint: $('#geoHint'), geoCoords: $('#geoCoords'), geoTime: $('#geoTime'),
    playBtn: $('#playBtn'), playIcon: $('#playIcon'), playLabel: $('#playLabel'),
    resetBtn: $('#resetBtn'), speedSel: $('#speedSel'),
    chkGrid: $('#chkGrid'), chkTrail: $('#chkTrail'), chkGuide: $('#chkGuide'),
    zoomIn: $('#zoomIn'), zoomOut: $('#zoomOut'), zoomReset: $('#zoomReset'), zoomLabel: $('#zoomLabel'),
    dim1Btn: $('#dim1Btn'), dim2Btn: $('#dim2Btn'), chkRuler: $('#chkRuler'), snapStepSel: $('#snapStepSel'),
    demoBtn: $('#demoBtn'), clearGeoBtn: $('#clearGeoBtn'),
    objList: $('#objList'), objCount: $('#objCount'), propPanel: $('#propPanel'),
  };
  gctx = els.canvas.getContext('2d');

  els.tabs.addEventListener('click', e => {
    const btn = e.target.closest('.tab');
    if (!btn) return;
    $$('.tab').forEach(b => b.classList.toggle('active', b === btn));
    $$('.tab-page').forEach(p => p.classList.toggle('active', p.id === 'tab-' + btn.dataset.tab));
  });

  initCalc(els);
  initConvert(els);
  initGeo();
  requestAnimationFrame(loop);

  loadDemo(true);
  showToast('已载入示例场景：点击「播放」观察动点与动角');
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
}
