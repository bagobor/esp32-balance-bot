// The assembly guide in 3D: every part of the robot as hardware/cad builds
// it, fitted step by step. The parts and the way each one goes on come from
// parts.bin (hardware/cad/asmmesh.py describes the file); the steps' text is
// in index.html. board.html plays the soldering of the board the same way,
// from board.bin (hardware/cad/soldermesh.py): a page names its file in
// <body data-parts>. Drawn with the simulator's renderer. No dependencies.
import { mat, rgb, Renderer } from '../simulator/gl.js';

const $ = (id) => document.getElementById(id);

const PALETTE = {
  sky: rgb('#e6eaee'), floor: rgb('#f6f8f9'), gridFine: rgb('#dde3e8'), gridHeavy: rgb('#b9c3cd'),
  ink: rgb('#14213d'), shadow: rgb('#14213d'),
};
// The colour families of hardware/cad, as the simulator paints them.
const FAMILY = {
  printed: '#f3f5f7', tire: '#22304d', motor: '#33415c', steel: '#b4bec9', pcb: '#1f8a7d', socket: '#22304d',
  module: '#33415c', driver: '#d62828', battery: '#5a6878', strap: '#d62828', black: '#22304d', blue: '#2a5fb0',
  strip: '#e9ebe6', led: '#cfd4d6', terminal: '#3f9b63', fuse: '#d9a25f',
  resistor: '#c8a27a', wire_red: '#d62828', wire_black: '#1b2536', wire_green: '#2f9e5b', wire_blue: '#2a5fb0', xt60: '#f2c230',
};
const RIM = rgb('#ffb703'), SHEET = rgb('#f6f8f9'), SIGNAL = rgb('#ffb703'), FAINT = rgb('#93a0ae');
const FOV = 0.6;              // the renderer's vertical field of view, radians
const STAGE_TIME = 1.15;      // seconds for one stage of a step
const EXPLODE_TIME = 1.8;     // seconds to pull the whole robot apart
// A work that is turned over for some steps (a board and its wires) goes together in two phases:
// the parts go on, then it turns over and the pieces of those steps go on one by one.
const PARTS_TIME = 3.4;       // seconds for the parts of the first phase
const PARTS_STAGGER = 0.62;   // how much of that the last part waits before it starts
const TURN_TIME = 1.5;        // seconds to turn the work over
const WIRE_TIME = 0.3;        // seconds to lay one wire; the next starts when it is down

// Where the camera looks from in each step of the assembly: [target x, y, z], azimuth, elevation,
// distance. A page can say otherwise with <section data-view="x y z azimuth elevation distance">.
// Steps 1 to 4 are done on the bench: only the shelf in hand is shown, lying on the floor.
const VIEWS = [
  { target: [0.0, 0.145, 0], azimuth: 0.78, elevation: 0.30, distance: 1.0 },
  { target: [0.0, 0.012, 0], azimuth: 0.70, elevation: 0.62, distance: 0.25 },
  { target: [0.0, 0.022, 0], azimuth: 0.70, elevation: 0.55, distance: 0.38 },
  { target: [0.0, 0.022, 0], azimuth: 0.70, elevation: 0.48, distance: 0.38 },
  { target: [0.0, 0.016, 0], azimuth: 0.70, elevation: 0.52, distance: 0.38 },
  { target: [0.03, 0.09, -0.01], azimuth: -0.36, elevation: 0.22, distance: 0.70 },     // from the left: the wires
  { target: [0.035, 0.045, 0], azimuth: 0.48, elevation: 0.20, distance: 0.62 },
  { target: [0.0, 0.07, 0], azimuth: 1.12, elevation: 0.22, distance: 0.80 },
];

const ease = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x));
const mix = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];

// ----------------------------------------------------------------- the parts
async function loadParts(renderer) {
  const name = document.body.dataset.parts || 'parts.bin';
  const response = await fetch(name);
  if (!response.ok) throw new Error(`${name}: ${response.status}`);
  const file = await response.arrayBuffer();
  const view = new DataView(file);
  if (file.byteLength < 8 || view.getUint32(0, true) !== 0x31414242) throw new Error(`${name} is not a parts file`);
  const start = 8 + view.getUint32(4, true);
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(file, 8, start - 8)));
  const paint = { ...FAMILY, ...head.colors };
  const pieces = head.pieces.map((p) => ({
    ...p, meshes: [], min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity], at: [0, 0, 0], shown: false,
    turn: 0,            // radians about the upright line through swing.pivot: a motor on its way in
    laid: 1,            // how much of a wire is drawn, 0..1
    busy: new Set([p.step, ...p.moves.map((move) => move[0])]),     // the steps in which it is handled
  }));
  head.meshes.forEach((mesh, n) => {
    let at = start + mesh.at;
    const take = (Type, count) => {
      const block = new Type(file, at, count);
      at += Math.ceil(block.byteLength / 4) * 4;
      return block;
    };
    const Index = mesh.wide ? Uint32Array : Uint16Array;
    const points = take(Int16Array, 3 * mesh.vertices), normals = take(Int8Array, 3 * mesh.vertices);
    const corners = take(Index, 3 * mesh.triangles), ends = take(Index, 2 * mesh.edges);
    const tris = new Float32Array(6 * corners.length), lines = new Float32Array(3 * ends.length);
    corners.forEach((v, i) => {
      for (let k = 0; k < 3; k++) {
        tris[6 * i + k] = points[3 * v + k] * head.unit;
        tris[6 * i + 3 + k] = normals[3 * v + k] / 127;
      }
    });
    ends.forEach((v, i) => { for (let k = 0; k < 3; k++) lines[3 * i + k] = points[3 * v + k] * head.unit; });
    const piece = pieces[mesh.piece];
    for (let i = 0; i < points.length; i++) {
      const v = points[i] * head.unit, k = i % 3;
      if (v < piece.min[k]) piece.min[k] = v;
      if (v > piece.max[k]) piece.max[k] = v;
    }
    const shape = `mesh${n}`;
    renderer.shape(shape, { tris, lines });
    // The wheels are printed in their own colour, as in the simulator.
    const rim = piece.name.startsWith('wheel') && mesh.family === 'printed';
    piece.meshes.push({ shape, tris, tube: !!mesh.tube, color: rim ? RIM : rgb(paint[mesh.family] || paint.printed) });
  });
  return { bench: head.bench || [], steps: head.steps, pivot: head.pivot || [0, 0, 0], pieces };
}

// ---------------------------------------------------------------------- main
async function main() {
  const canvas = $('view');
  let renderer;
  try {
    renderer = new Renderer(canvas, PALETTE);
  } catch (error) {
    $('failure-text').textContent = `This page draws with WebGL, which this browser does not offer here. ${error.message}`;
    $('failure').classList.add('show');
    $('where-title').textContent = '';
    return;
  }
  const model = await loadParts(renderer);
  const pieces = model.pieces, bench = model.bench, pivot = model.pivot;
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // The two boards can take a different number of steps, and of stages in a step.
  const lastOf = (board) => (model.steps ? model.steps[board].count : bench.length - 1);
  const stagesOf = (board) => {
    const out = [1];
    for (let s = 1; s <= lastOf(board); s++) {
      let n = 0;
      for (const p of pieces) {
        if (p.variant !== '' && p.variant !== board) continue;
        for (const move of p.moves) if (move[0] === s) n = Math.max(n, move[1] + 1);
        if (p.step !== s) continue;
        if (p.pop !== undefined) n = Math.max(n, p.pop + 1);
        if (p.grow !== undefined) n = Math.max(n, p.grow + 1);
        if (p.swing) n = Math.max(n, p.swing.stage + 2);
      }
      out.push(Math.max(1, n));
    }
    return out;
  };
  const counts = { A: stagesOf('A'), B: stagesOf('B') };
  const stages = () => counts[state.board];
  const lastStep = () => lastOf(state.board);
  // A step in which the work lies turned over, about its long axis: the solder side of a board.
  const flips = (step) => (model.steps && model.steps[state.board].flip.includes(step) ? 1 : 0);
  const fits = (p) => p.variant === '' || p.variant === state.board;
  // How the overview of a board plays, if it has steps that turn the work over: `slot` is the
  // turn of each piece of those steps, `rank` (0..1) how late each other part goes on, and
  // `parts` and `turn` are where, from 0 (apart) to 1 (together), the first phase and the turn end.
  const overviewOf = (board) => {
    const flip = model.steps ? model.steps[board].flip : [];
    const mine = pieces.filter((p) => p.variant === '' || p.variant === board);
    const late = mine.filter((p) => flip.includes(p.step));
    if (!late.length) return null;
    const key = (p) => p.step * 100 + (p.moves.length ? p.moves[0][1] : 0);
    const early = mine.filter((p) => !flip.includes(p.step) && p.explode.some((v) => v !== 0));
    const keys = [...new Set(early.map(key))].sort((a, b) => a - b);
    const total = PARTS_TIME + TURN_TIME + late.length * WIRE_TIME;
    return {
      slot: new Map(late.map((p, i) => [p, i])),
      rank: new Map(early.map((p) => [p, keys.length > 1 ? keys.indexOf(key(p)) / (keys.length - 1) : 0])),
      count: late.length, total, parts: PARTS_TIME / total, turn: (PARTS_TIME + TURN_TIME) / total,
    };
  };
  const overviews = { A: overviewOf('A'), B: overviewOf('B') };
  const overview = () => (state.step === 0 ? overviews[state.board] : null);
  // How far along the last phase is, counted in pieces: piece i is laid from i to i + 1.
  const wiring = (ov) => ((1 - state.t - ov.turn) / (1 - ov.turn)) * ov.count;
  // What a step shows: on the bench the shelf in hand, on the robot all that is on it so far.
  const inStep = (p, step) => fits(p) && (step === 0 || (p.step <= step && (!bench[step] || p.group === bench[step])));
  // How high the work must stand to rest on the floor, turned over by `over` (0..1).
  const liftFor = (step, over = flips(step)) => {
    let low = Infinity;
    const c = Math.cos(Math.PI * over), s = Math.sin(Math.PI * over);
    for (const p of pieces) {
      if (!inStep(p, step)) continue;
      if (!over) { low = Math.min(low, p.min[1]); continue; }
      for (const x of [p.min[0], p.max[0]]) {
        for (const y of [p.min[1], p.max[1]]) low = Math.min(low, s * (x - pivot[0]) + c * (y - pivot[1]) + pivot[1]);
      }
    }
    return -low;
  };

  const query = new URLSearchParams(location.search);
  const board = (query.get('board') || '').toUpperCase() === 'B' ? 'B' : 'A';
  const state = {
    step: Math.max(0, Math.min(lastOf(board), parseInt(query.get('step'), 10) || 0)),
    board,
    t: 1,               // step 0: how far apart the robot is; other steps: how far the step has gone
    playing: 0,         // 0, or the direction t moves in
    dir: 0,             // step 0: the direction it last played in
    wait: 0,            // seconds before a step starts to play
    fade: true,
  };
  const sections = [...document.querySelectorAll('.step')];
  const sectionOf = (step) => sections.find((s) => +s.dataset.step === step && (!s.dataset.variant || s.dataset.variant === state.board));
  const viewOf = (step) => {
    const own = sectionOf(step).dataset.view;
    if (!own) return VIEWS[step];
    const [x, y, z, azimuth, elevation, distance] = own.trim().split(/\s+/).map(Number);
    return { target: [x, y, z], azimuth, elevation, distance };
  };
  const camera = { ...viewOf(state.step), target: [...viewOf(state.step).target] };
  let goal = null;                              // the view the camera is easing to
  let turned = flips(state.step);               // how far a step has the work turned over, 0..1
  // The overview turns the work over by its slider, between its two phases.
  const phase = () => { const ov = overview(); return ov ? ease((1 - state.t - ov.parts) / (ov.turn - ov.parts)) : 0; };
  const over = () => Math.max(turned, phase());
  let lift = liftFor(state.step);
  let hover = -1, hoverLabel = null, pinned = null;

  // ------------------------------------------------------------ the picture
  const scope = () => pieces.filter((p) => fits(p) && (state.step === 0 || p.step === state.step));

  function place() {
    const step = state.step, n = stages()[step], x = state.t * n;
    for (const p of pieces) {
      p.shown = inStep(p, step);
      p.at[0] = p.at[1] = p.at[2] = 0;
      p.turn = 0; p.laid = 1;
      if (!p.shown) continue;
      const ov = overview(), loose = 1 - ease(2 * turned);   // nothing comes off a work that still hangs face down
      if (ov) {
        if (ov.slot.has(p)) p.laid = Math.max(0, Math.min(1, wiring(ov) - ov.slot.get(p)));
        else if (ov.rank.has(p)) {
          const k = 1 - ease(((1 - state.t) / ov.parts - ov.rank.get(p) * PARTS_STAGGER) / (1 - PARTS_STAGGER));
          for (let i = 0; i < 3; i++) p.at[i] = p.explode[i] * k * loose;
        }
      } else if (step === 0) {
        const k = ease(state.t) * loose;
        for (let i = 0; i < 3; i++) p.at[i] = p.explode[i] * k;
        if (p.grow !== undefined) p.laid = 1 - ease(3 * state.t);       // the wires come off first
      } else {
        const own = p.step === step;
        if (own && p.pop !== undefined && x <= p.pop) { p.shown = false; continue; }
        if (own && p.grow !== undefined) p.laid = Math.max(0, Math.min(1, x - p.grow));
        for (const [at, stage, dx, dy, dz] of p.moves) {
          if (at !== step) continue;
          const left = 1 - ease(x - stage);
          p.at[0] += dx * left; p.at[1] += dy * left; p.at[2] += dz * left;
        }
        if (own && p.swing) {                   // a motor: in at an angle, shaft first, then swung straight
          const w = p.swing;
          if (w.stage > 0 && x <= w.stage) { p.shown = false; continue; }      // it would wait in the other one's way
          const back = (a) => w.corner * Math.tan(Math.abs(a)) + w.slack * Math.abs(a / w.angle);
          p.turn = w.angle * (1 - ease(x - w.stage - 1));
          const away = back(p.turn) + (w.far - back(w.angle)) * (1 - ease(x - w.stage));
          const c = Math.cos(p.turn), s = Math.sin(p.turn);
          p.at[0] += (c * w.axis[0] + s * w.axis[2]) * away;
          p.at[1] += w.axis[1] * away;
          p.at[2] += (c * w.axis[2] - s * w.axis[0]) * away;
        }
      }
      if (p.laid <= 0) p.shown = false;
    }
  }

  // Where the whole work stands: on the floor, and turned over in a step that asks for it.
  function root() {
    const up = mat.translate(0, lift, 0), by = over();
    if (!by) return up;
    const [x, y, z] = pivot;
    return mat.chain(up, mat.translate(x, y, z), mat.rotateZ(Math.PI * by), mat.translate(-x, -y, -z));
  }

  function lit() {
    if (hover >= 0) return (p, i) => i === hover;
    const label = hoverLabel || pinned;
    if (!label) return null;
    const step = state.step;
    return (p) => p.label === label && (step === 0 || p.step === step);
  }

  function draw() {
    place();
    const marked = lit(), base = root();
    pieces.forEach((p, i) => {
      if (!p.shown) return;
      let model = mat.multiply(base, mat.translate(p.at[0], p.at[1], p.at[2]));
      if (p.turn) {
        const [x, y, z] = p.swing.pivot;
        model = mat.chain(model, mat.translate(x, y, z), mat.rotateY(p.turn), mat.translate(-x, -y, -z));
      }
      const old = state.fade && state.step > 0 && !p.busy.has(state.step);
      for (const mesh of p.meshes) {
        if (!mesh.tube && p.laid < (p.after || 0)) continue;       // a plug goes on when its wires are there
        let color = mesh.color, ink = null;
        if (marked) {
          if (marked(p, i)) color = mix(color, SIGNAL, 0.22);
          else { color = mix(color, SHEET, 0.72); ink = FAINT; }
        } else if (old) { color = mix(color, SHEET, 0.55); ink = FAINT; }
        renderer.solid(mesh.shape, model, color, { ink, part: mesh.tube ? p.laid : 1 });
      }
    });
    renderer.render(camera);
  }

  let raf = 0, last = 0;
  const invalidate = () => { if (!raf) raf = requestAnimationFrame(frame); };
  function frame(now) {
    raf = 0;
    const dt = last ? Math.min(0.1, (now - last) / 1000) : 0.016;
    let busy = false;
    if (state.wait > 0) { state.wait -= dt; busy = true; }
    else if (state.playing) {
      const whole = state.step ? stages()[state.step] * STAGE_TIME : overview() ? overview().total : EXPLODE_TIME;
      state.t += state.playing * dt / whole;
      if (state.t >= 1 || state.t <= 0) { state.t = Math.max(0, Math.min(1, state.t)); state.playing = 0; }
      busy = true;
      syncProgress();
    }
    const k = 1 - Math.exp(-dt * 5.5);
    if (goal) {
      let far = 0;
      for (const key of ['azimuth', 'elevation', 'distance']) {
        camera[key] += (goal[key] - camera[key]) * k;
        far = Math.max(far, Math.abs(goal[key] - camera[key]));
      }
      for (let i = 0; i < 3; i++) {
        camera.target[i] += (goal.target[i] - camera.target[i]) * k;
        far = Math.max(far, Math.abs(goal.target[i] - camera.target[i]));
      }
      if (far < 0.0015) goal = null;
      busy = true;
    }
    const want = flips(state.step);
    if (Math.abs(want - turned) > 0.002) { turned += (want - turned) * k; busy = true; } else turned = want;
    const by = over(), high = liftFor(state.step, by);
    if (Math.abs(high - lift) > 1e-5) { lift += (high - lift) * k; busy = true; } else lift = high;
    if (by > 0 && by < 1) lift = Math.max(lift, high);          // never through the floor on its way over
    draw();
    last = busy ? now : 0;
    if (busy) invalidate();
  }

  function look(view, at) {
    const to = { ...view, target: [...view.target] };
    if (at || calm) { Object.assign(camera, to); goal = null; return; }
    const turn = 2 * Math.PI;                   // the short way round, however often the user has turned the model
    camera.azimuth -= turn * Math.round((camera.azimuth - to.azimuth) / turn);
    camera.elevation -= turn * Math.round((camera.elevation - to.elevation) / turn);
    goal = to;
  }

  // ------------------------------------------------------------- the panel
  const subs = () => {
    const items = [...sectionOf(state.step).querySelectorAll('.subs > li')]
      .filter((li) => !li.dataset.variant || li.dataset.variant === state.board);
    let from = 0;
    return items.map((li) => {
      const span = parseInt(li.dataset.stages || '1', 10), entry = { li, from, to: from + span };
      from += span;
      return entry;
    });
  };

  // Step 0: the way the play button would go, -1 together or 1 apart: on after a pause, and to
  // the far end from where the slider was put by hand.
  const heading = () => (state.t >= 1 ? -1 : state.t <= 0 ? 1 : state.dir || (state.t > 0.5 ? -1 : 1));
  // What a two-phase overview is at, for the line under the title.
  const doing = () => {
    const ov = overview(), u = 1 - state.t;
    if (!ov || u <= 0) return '';
    if (u < ov.parts) return 'the parts go on';
    if (u < ov.turn) return 'the board turns over';
    if (u >= 1) return 'solder side up';
    return `wire ${Math.max(1, Math.min(ov.count, Math.floor(wiring(ov)) + 1))} of ${ov.count}`;
  };

  // The slider runs left to right as things go together, in a step and in the overview alike. The
  // overview keeps t as how far apart the parts are, so there the slider shows the rest of it.
  const onSlider = (t) => (state.step ? t : 1 - t);

  function syncProgress() {
    const step = state.step, n = stages()[step], x = state.t * n;
    $('progress').value = Math.round(onSlider(state.t) * 1000);
    const list = step ? subs() : [];
    list.forEach((sub) => {
      const done = x >= sub.to - 1e-6;
      sub.li.classList.toggle('done', done);
      sub.li.classList.toggle('now', !done && x >= sub.from - 1e-6);
    });
    const open = list.findIndex((sub) => x < sub.to - 1e-6);
    const play = $('play');
    if (step === 0) play.textContent = state.playing ? 'Pause' : heading() < 0 ? 'Put together' : 'Take apart';
    else play.textContent = state.playing || state.wait > 0 ? 'Pause' : state.t >= 1 ? 'Replay' : 'Play';
    $('where-sub').textContent = step === 0
      ? [`${scope().length} parts`, document.body.dataset.note, doing()].filter(Boolean).join(' · ')
      : `Step ${step} of ${lastStep()} · ${open < 0 ? 'done' : `${open + 1} of ${list.length}`}`;
  }

  function syncParts() {
    const rows = new Map();
    for (const p of scope()) {
      const row = rows.get(p.label) || { count: 0, kind: p.kind };
      row.count += 1;
      rows.set(p.label, row);
    }
    const list = $('parts');
    list.textContent = '';
    const order = { printed: 0, vitamin: 1, wire: 2, fastener: 3 };      // what you print, what you buy, then the screws
    for (const [label, row] of [...rows].sort((p, q) => order[p[1].kind] - order[q[1].kind])) {
      const li = document.createElement('li'), name = document.createElement('span'), count = document.createElement('b');
      name.textContent = label;
      if (row.kind === 'printed') { const tag = document.createElement('small'); tag.textContent = 'printed'; name.append(tag); }
      count.textContent = `× ${row.count}`;
      li.dataset.label = label;
      li.tabIndex = 0;
      li.append(name, count);
      list.append(li);
    }
    $('parts-title').textContent = state.step ? 'Parts in this step' : 'All the parts, by kind';
    syncLit();
  }

  function syncLit() {
    const label = hover >= 0 ? pieces[hover].label : hoverLabel || pinned;
    for (const li of $('parts').children) li.classList.toggle('lit', li.dataset.label === label);
  }

  function sync() {
    const step = state.step;
    document.querySelectorAll('#steps button').forEach((b) => {
      if (+b.dataset.step === step) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
    });
    document.querySelectorAll('#board button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.board === state.board)));
    document.querySelectorAll('[data-variant]').forEach((el) => { el.hidden = el.dataset.variant !== state.board; });
    sections.forEach((section) => { section.hidden = section !== sectionOf(step); });
    $('where-title').textContent = sectionOf(step).dataset.title;
    $('prev').disabled = step === 0;
    $('next').disabled = step === lastStep();
    $('progress').setAttribute('aria-label', step ? 'How far this step has gone' : 'How far the parts are put together');
    const ticks = $('ticks');
    ticks.textContent = '';
    const marks = [];
    for (let i = 1; i < stages()[step]; i++) marks.push(i / stages()[step]);
    if (overview()) marks.push(overview().parts, overview().turn);              // where its phases meet
    for (const at of marks) {
      const tick = document.createElement('i');
      tick.style.left = `${100 * at}%`;
      ticks.append(tick);
    }
    const next = new URLSearchParams();
    if (step) next.set('step', step);
    if (state.board === 'B') next.set('board', 'b');
    const search = next.toString();
    history.replaceState(null, '', location.pathname + (search ? `?${search}` : '') + location.hash);
    syncParts();
    syncProgress();
  }

  function go(step, { at = false } = {}) {
    step = Math.max(0, Math.min(lastStep(), step));
    turned = over();                            // an overview left turned over turns back from there
    state.step = step;
    hover = -1; hoverLabel = null; pinned = null;
    hideTip();
    if (step === 0) { state.t = 1; state.playing = 0; state.wait = 0; state.dir = 0; }
    else { state.t = 0; state.playing = calm || at ? 0 : 1; state.wait = calm || at ? 0 : 0.55; }
    if (at || calm) { turned = flips(step); lift = liftFor(step); }
    look(viewOf(step), at);
    sync();
    invalidate();
  }

  function play() {
    if (state.playing || state.wait > 0) { state.playing = 0; state.wait = 0; }
    else if (state.step === 0) state.playing = state.dir = heading();
    else { if (state.t >= 1) state.t = 0; state.playing = 1; }
    syncProgress();
    invalidate();
  }

  $('prev').addEventListener('click', () => go(state.step - 1));
  $('next').addEventListener('click', () => go(state.step + 1));
  $('play').addEventListener('click', play);
  $('progress').addEventListener('input', (e) => {
    state.t = onSlider(e.target.value / 1000); state.playing = 0; state.wait = 0; state.dir = 0;
    syncProgress();
    invalidate();
  });
  document.querySelectorAll('#steps button').forEach((b) => b.addEventListener('click', () => go(+b.dataset.step)));
  // The other board: the same step where it has one, its last step otherwise.
  function pickBoard(which) {
    which = which === 'B' ? 'B' : 'A';
    if (which !== state.board && overviews.A !== overviews.B && state.step === 0) {       // they go together differently
      turned = over();
      state.t = 1; state.playing = 0; state.dir = 0;
    }
    state.board = which;
    hover = -1;
    if (state.step > lastStep()) { go(lastStep()); return; }
    state.t = Math.min(state.t, 1);
    look(viewOf(state.step));
    sync();
    invalidate();
  }
  document.querySelectorAll('#board button').forEach((b) => b.addEventListener('click', () => pickBoard(b.dataset.board)));
  $('fade').addEventListener('change', (e) => { state.fade = e.target.checked; invalidate(); });
  sections.forEach((section) => section.addEventListener('click', (e) => {
    const li = e.target.closest('.subs > li');
    if (!li || e.target.closest('a')) return;
    const sub = subs().find((entry) => entry.li === li);
    state.t = sub.from / stages()[state.step];
    state.playing = 1; state.wait = 0;
    syncProgress();
    invalidate();
  }));

  document.querySelectorAll('.subs > li').forEach((li) => {
    li.tabIndex = 0;
    li.setAttribute('role', 'button');
    li.addEventListener('keydown', (e) => {
      if (e.target === li && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); li.click(); }
    });
  });

  const parts = $('parts');
  const rowOf = (e) => e.target.closest('li');
  parts.addEventListener('pointerover', (e) => { const li = rowOf(e); hoverLabel = li ? li.dataset.label : null; syncLit(); invalidate(); });
  parts.addEventListener('pointerleave', () => { hoverLabel = null; syncLit(); invalidate(); });
  const pin = (li) => { pinned = pinned === li.dataset.label ? null : li.dataset.label; syncLit(); invalidate(); };
  parts.addEventListener('click', (e) => { const li = rowOf(e); if (li) pin(li); });
  parts.addEventListener('keydown', (e) => {
    const li = rowOf(e);
    if (li && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); pin(li); }
  });

  window.addEventListener('keydown', (e) => {
    const tag = e.target.tagName;
    if (e.altKey || e.ctrlKey || e.metaKey || tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA') return;
    if (e.key === 'ArrowRight') go(state.step + 1);
    else if (e.key === 'ArrowLeft') go(state.step - 1);
    else if (e.key === ' ' && tag !== 'BUTTON' && tag !== 'A' && tag !== 'LI') { e.preventDefault(); play(); }
  });

  // ------------------------------------------------- pointing at a part
  function pick(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    const nx = ((clientX - rect.left) / rect.width) * 2 - 1, ny = 1 - ((clientY - rect.top) / rect.height) * 2;
    const ce = Math.cos(camera.elevation), t = camera.target;
    const eye = [
      t[0] + camera.distance * ce * Math.cos(camera.azimuth),
      t[1] + camera.distance * Math.sin(camera.elevation),
      t[2] + camera.distance * ce * Math.sin(camera.azimuth),
    ];
    const unit = (v) => { const l = Math.hypot(v[0], v[1], v[2]); return [v[0] / l, v[1] / l, v[2] / l]; };
    const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    const f = unit([t[0] - eye[0], t[1] - eye[1], t[2] - eye[2]]), r = unit(cross(f, [0, ce < 0 ? -1 : 1, 0])), u = cross(r, f);
    const th = Math.tan(FOV / 2), ax = nx * th * (rect.width / rect.height), ay = ny * th;
    const ray = unit([f[0] + r[0] * ax + u[0] * ay, f[1] + r[1] * ax + u[1] * ay, f[2] + r[2] * ax + u[2] * ay]);
    place();
    let from = [eye[0], eye[1] - lift, eye[2]], way = ray;                           // the ray in the work's frame
    const by = over();
    if (by) {
      const c = Math.cos(Math.PI * by), s = Math.sin(Math.PI * by);
      const back = (v) => [c * v[0] + s * v[1], c * v[1] - s * v[0], v[2]];
      from = back(from.map((v, i) => v - pivot[i])).map((v, i) => v + pivot[i]);
      way = back(ray);
    }
    let best = Infinity, found = -1;
    pieces.forEach((p, n) => {
      if (!p.shown) return;
      let o = [from[0] - p.at[0], from[1] - p.at[1], from[2] - p.at[2]], d = way;    // and in the piece's own
      if (p.turn) {
        const c = Math.cos(p.turn), s = Math.sin(p.turn), [x, y, z] = p.swing.pivot;
        const back = (v) => [c * v[0] - s * v[2], v[1], s * v[0] + c * v[2]];
        o = back([o[0] - x, o[1] - y, o[2] - z]);
        o = [o[0] + x, o[1] + y, o[2] + z];
        d = back(way);
      }
      let near = 0, far = best;
      for (let i = 0; i < 3; i++) {                                           // its box first
        const a = (p.min[i] - o[i]) / d[i], b = (p.max[i] - o[i]) / d[i];
        near = Math.max(near, Math.min(a, b)); far = Math.min(far, Math.max(a, b));
      }
      if (near > far) return;
      for (const { tris, tube } of p.meshes) {
        if (!tube && p.laid < (p.after || 0)) continue;
        const end = tube ? 18 * Math.floor((tris.length / 18) * p.laid) : tris.length;
        for (let i = 0; i < end; i += 18) {
          const e1x = tris[i + 6] - tris[i], e1y = tris[i + 7] - tris[i + 1], e1z = tris[i + 8] - tris[i + 2];
          const e2x = tris[i + 12] - tris[i], e2y = tris[i + 13] - tris[i + 1], e2z = tris[i + 14] - tris[i + 2];
          const px = d[1] * e2z - d[2] * e2y, py = d[2] * e2x - d[0] * e2z, pz = d[0] * e2y - d[1] * e2x;
          const det = e1x * px + e1y * py + e1z * pz;
          if (det > -1e-12 && det < 1e-12) continue;
          const sx = o[0] - tris[i], sy = o[1] - tris[i + 1], sz = o[2] - tris[i + 2];
          const bu = (sx * px + sy * py + sz * pz) / det;
          if (bu < 0 || bu > 1) continue;
          const qx = sy * e1z - sz * e1y, qy = sz * e1x - sx * e1z, qz = sx * e1y - sy * e1x;
          const bv = (d[0] * qx + d[1] * qy + d[2] * qz) / det;
          if (bv < 0 || bu + bv > 1) continue;
          const hit = (e2x * qx + e2y * qy + e2z * qz) / det;
          if (hit > 0.001 && hit < best) { best = hit; found = n; }
        }
      }
    });
    return found;
  }

  const tip = $('tip');
  function hideTip() { tip.hidden = true; }
  function showTip(n, clientX, clientY) {
    const p = pieces[n], rect = canvas.getBoundingClientRect();
    tip.textContent = p.label;
    const note = p.note || (p.kind === 'printed' ? 'printed' : state.step > 0 && p.step < state.step ? `from step ${p.step}` : '');
    if (note) { const small = document.createElement('small'); small.textContent = note; tip.append(small); }
    tip.hidden = false;
    const x = Math.min(rect.width - tip.offsetWidth - 8, Math.max(8, clientX - rect.left + 14));
    const y = Math.max(8, clientY - rect.top - tip.offsetHeight - 10);
    tip.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
  }
  function point(clientX, clientY) {
    const n = pick(clientX, clientY);
    if (n !== hover) { hover = n; syncLit(); invalidate(); }
    if (n >= 0) showTip(n, clientX, clientY); else hideTip();
  }

  // ------------------------------------------------------ turning the model
  const pointers = new Map();
  let pinch = 0, moved = 0, pointed = 0;
  canvas.addEventListener('pointerdown', (e) => {
    canvas.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, [e.clientX, e.clientY]);
    pinch = 0; moved = 0;
  });
  canvas.addEventListener('pointermove', (e) => {
    const was = pointers.get(e.pointerId);
    if (!was) {
      if (e.pointerType === 'mouse' && e.timeStamp - pointed > 30) { pointed = e.timeStamp; point(e.clientX, e.clientY); }
      return;
    }
    moved += Math.abs(e.clientX - was[0]) + Math.abs(e.clientY - was[1]);
    if (moved > 5) {
      goal = null;
      canvas.classList.add('turning');
      if (hover >= 0) { hover = -1; syncLit(); }
      hideTip();
    }
    if (pointers.size === 1 && moved > 5) {
      // The model turns every way: under the floor, and on over the top. Head down, left and
      // right swap, so that the model still follows the finger.
      const dy = (e.clientY - was[1]) * 0.006;
      camera.azimuth += (e.clientX - was[0]) * 0.008 * (Math.cos(camera.elevation) < 0 ? -1 : 1);
      camera.elevation += dy;
      if (Math.abs(Math.cos(camera.elevation)) < 0.02) camera.elevation += Math.sign(dy || 1) * 0.04;      // not straight down the pole
    }
    pointers.set(e.pointerId, [e.clientX, e.clientY]);
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()], apart = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (pinch) camera.distance = Math.max(0.18, Math.min(2.5, camera.distance * (pinch / apart)));
      pinch = apart;
    }
    invalidate();
  });
  const release = (e) => {
    if (!pointers.has(e.pointerId)) return;
    pointers.delete(e.pointerId);
    pinch = 0;
    canvas.classList.remove('turning');
    if (e.type === 'pointerup' && moved <= 5) point(e.clientX, e.clientY);      // a tap names the part
  };
  canvas.addEventListener('pointerup', release);
  canvas.addEventListener('pointercancel', release);
  canvas.addEventListener('pointerleave', () => { if (!pointers.size && hover >= 0) { hover = -1; syncLit(); hideTip(); invalidate(); } });
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    goal = null;
    camera.distance = Math.max(0.18, Math.min(2.5, camera.distance * Math.exp(e.deltaY * 0.0012)));
    hideTip();
    invalidate();
  }, { passive: false });
  canvas.addEventListener('dblclick', () => { look(viewOf(state.step)); invalidate(); });
  new ResizeObserver(invalidate).observe(canvas);

  go(state.step, { at: true });
  if (state.step > 0 && !calm) { state.playing = 1; state.wait = 0.4; invalidate(); }

  // For tests and for trying things from the console.
  window.__asm = {
    state, pieces, camera, go, play, pick, draw,
    get stages() { return stages(); },
    set(t) { state.t = Math.max(0, Math.min(1, t)); state.playing = 0; state.wait = 0; turned = flips(state.step); lift = liftFor(state.step, over()); syncProgress(); draw(); },
    board(which) { pickBoard(which); turned = flips(state.step); lift = liftFor(state.step, over()); goal = null; Object.assign(camera, viewOf(state.step), { target: [...viewOf(state.step).target] }); draw(); },
    subs: () => subs().map(({ from, to }) => [from, to]),
  };
}

main().catch((error) => {
  $('failure-text').textContent = `The parts could not be loaded: ${error.message}`;
  $('failure').classList.add('show');
  $('where-title').textContent = '';
});
