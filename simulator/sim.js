// Balance bot simulator.
//
// balance_core.wasm holds the controller that runs on the robot (core/src) and
// a physics model of the robot (core/sim), built by core/wasm/build.sh. This
// file steps that simulation, draws it and wires up the controls.
import { Renderer, mat, rgb } from './gl.js';

const $ = (id) => document.getElementById(id);

// Indices into the array returned by bb_state() (see core/wasm/api.cpp).
const S = {
  time: 0, pitch: 1, pitchRate: 2, x: 3, y: 4, yaw: 5, wheelLeft: 6, wheelRight: 7,
  stalled: 10, effort: 11, sensedPitch: 12, targetPitch: 13, sensedSpeed: 14, speedTarget: 15, state: 16,
  speed: 17, armed: 18,
};
const DEG = 180 / Math.PI;

// ----------------------------------------------------------------- the model
async function loadCore() {
  const response = await fetch('balance_core.wasm');
  if (!response.ok) throw new Error(`Could not load balance_core.wasm (HTTP ${response.status}).`);
  const module = await WebAssembly.compile(await response.arrayBuffer());
  // The module is built to need nothing from the host; if a future build
  // imports something, give it harmless stand-ins rather than failing to load.
  const imports = {};
  for (const imp of WebAssembly.Module.imports(module)) {
    if (imp.kind === 'function') (imports[imp.module] ??= {})[imp.name] = () => 0;
  }
  const { exports } = await WebAssembly.instantiate(module, imports);
  if (exports._initialize) exports._initialize();
  return exports;
}

function cString(core, pointer) {
  const bytes = new Uint8Array(core.memory.buffer);
  let end = pointer;
  while (bytes[end]) end++;
  return new TextDecoder().decode(bytes.subarray(pointer, end));
}

// Both parameter tables (controller and robot) as plain objects.
function readTable(core, prefix) {
  const table = [];
  for (let i = 0; i < core[`${prefix}_count`](); i++) {
    table.push({
      index: i,
      name: cString(core, core[`${prefix}_name`](i)),
      min: core[`${prefix}_min`](i),
      max: core[`${prefix}_max`](i),
      def: core[`${prefix}_default`](i),
      get: () => core[`${prefix}_get`](i),
      set: (v) => core[`${prefix}_set`](i, v),
    });
  }
  return table;
}

// ------------------------------------------------------------- slider panel
function format(v) {
  const a = Math.abs(v);
  if (a === 0) return '0';
  return a >= 100 ? v.toFixed(0) : a >= 10 ? v.toFixed(1) : a >= 1 ? v.toFixed(2) : a >= 0.01 ? v.toFixed(3) : v.toExponential(1);
}

function addSlider(parent, { id, label, unit = '', hint = '', min, max, value, def, onInput }) {
  const box = document.createElement('div');
  box.className = 'param';
  box.innerHTML = `<div class="row"><label for="s-${id}"></label><span><output></output><button class="undo" type="button">reset</button></span></div>` +
    (hint ? '<p></p>' : '') + `<input type="range" id="s-${id}">`;
  box.querySelector('label').textContent = label;
  if (hint) box.querySelector('p').textContent = hint;
  const input = box.querySelector('input'), out = box.querySelector('output'), undo = box.querySelector('.undo');
  input.min = min; input.max = max; input.step = (max - min) / 500; input.value = value;
  const show = (v) => {
    out.innerHTML = format(v) + (unit ? `<small>${unit}</small>` : '');
    box.classList.toggle('changed', Math.abs(v - def) > (max - min) / 1000);
  };
  show(value);
  input.addEventListener('input', () => { show(+input.value); onInput(+input.value); });
  undo.addEventListener('click', () => { input.value = def; show(def); onInput(def); });
  undo.setAttribute('aria-label', `Reset ${label}`);
  parent.appendChild(box);
  // Shows a value that was changed from elsewhere (the remote).
  return (v) => { input.value = v; show(v); };
}

const CONTROLLER_GROUPS = [
  ['Balance', [
    ['kp_angle', 'Stiffness', '', 'How hard the wheels chase a lean. Too low: slow sway. Too high: a fast shake.'],
    ['kd_angle', 'Damping', '', 'Calms the sway. Too high amplifies sensor noise.'],
    ['angle_trim', 'Balance point', 'rad', 'Where the robot believes upright is. Wrong by a little and it creeps.'],
  ]],
  ['Speed hold', [
    ['kp_speed', 'Speed correction', '', 'How strongly it leans to reach the speed asked for.'],
    ['ki_speed', 'Position hold', '', 'Pulls it back to its spot after a push.'],
    ['accel_ff', 'Lean into acceleration', '', 'Lean added while speeding up or braking.'],
    ['max_tilt', 'Lean limit', 'rad', ''],
  ]],
  ['Driving', [
    ['max_speed', 'Top speed', 'm/s', ''],
    ['max_yaw_rate', 'Turn rate', 'rad/s', ''],
    ['accel_limit', 'Acceleration', 'm/s²', ''],
  ]],
];
const ROBOT_GROUPS = [
  ['Body', [
    ['body_mass', 'Body weight', 'kg', 'Everything except the wheels.'],
    ['com_height', 'Centre of mass above the axle', 'm', 'Mount the battery higher to raise it. A tall robot falls more slowly but needs more wheel travel to catch.'],
    ['wheel_radius', 'Wheel radius', 'm', ''],
    ['track_width', 'Distance between wheels', 'm', ''],
  ]],
  ['Motors', [
    ['motor_torque', 'Motor torque', 'N·m', 'What one motor can deliver before it skips steps. Set by the driver current limit.'],
    ['motor_corner_speed', 'Speed where torque fades', 'rad/s', 'Higher with a higher battery voltage.'],
  ]],
  ['Sensor', [
    ['gyro_noise', 'Gyro noise', 'rad/s', ''],
    ['accel_noise', 'Accelerometer noise', 'g', 'Motor vibration shows up here.'],
    ['gyro_bias', 'Gyro drift', 'rad/s', 'An uncalibrated gyro. The filter learns it within a few seconds.'],
  ]],
];
// Geometry belongs to the robot: the controller copies follow the robot's.
const LINKED = ['wheel_radius', 'track_width'];

function buildPanel(parent, table, groups, prefix, extra) {
  const byName = new Map(table.map((p) => [p.name, p]));
  const listed = new Set();
  const sliders = new Map();   // name -> function that shows a new value
  const add = (into, name, label, unit, hint) => {
    const p = byName.get(name);
    if (!p) return;
    listed.add(name);
    sliders.set(name, addSlider(into, {
      id: `${prefix}-${name}`, label, unit, hint, min: p.min, max: p.max, value: p.get(), def: p.def,
      onInput: (v) => { p.set(v); if (extra) extra(name, v); },
    }));
  };
  for (const [title, items] of groups) {
    const h = document.createElement('h3');
    h.textContent = title;
    parent.appendChild(h);
    for (const [name, label, unit, hint] of items) add(parent, name, label, unit, hint);
  }
  const rest = table.filter((p) => !listed.has(p.name) && !(prefix === 'c' && LINKED.includes(p.name)));
  if (rest.length) {
    const d = document.createElement('details');
    d.innerHTML = '<summary>Everything else</summary>';
    for (const p of rest) add(d, p.name, p.name.replace(/_/g, ' '), '', '');
    parent.appendChild(d);
  }
  return sliders;
}

// --------------------------------------------------------------------- plots
class Plot {
  constructor(canvas, { span, floor = null, series }) {
    this.canvas = canvas; this.span = span; this.floor = floor; this.series = series;
  }
  // samples: array of rows, row[0] = time; window = seconds shown.
  draw(samples, window) {
    const c = this.canvas, dpr = Math.min(devicePixelRatio || 1, 2);
    const w = Math.round(c.clientWidth * dpr), h = Math.round(c.clientHeight * dpr);
    if (!w || !h) return;
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    const g = c.getContext('2d');
    g.clearRect(0, 0, w, h);
    if (!samples.length) return;
    const t1 = samples[samples.length - 1][0], t0 = t1 - window;
    let lo = this.floor ?? -this.span, hi = this.span;
    for (const row of samples) {
      if (row[0] < t0) continue;
      for (const s of this.series) { const v = row[s.column]; if (v > hi) hi = v; if (v < lo && this.floor === null) lo = v; }
    }
    const pad = 5 * dpr, x = (t) => ((t - t0) / window) * w, y = (v) => h - pad - ((v - lo) / (hi - lo)) * (h - 2 * pad);

    g.lineWidth = dpr;
    g.strokeStyle = '#b9c3cd';
    g.beginPath(); g.moveTo(0, y(0)); g.lineTo(w, y(0)); g.stroke();
    g.fillStyle = '#5a6878';
    g.font = `${11 * dpr}px system-ui, sans-serif`;
    g.fillText(format(hi), 4 * dpr, 13 * dpr);
    if (this.floor === null) g.fillText(format(lo), 4 * dpr, h - 5 * dpr);

    for (const s of this.series) {
      g.lineWidth = (s.width || 1.6) * dpr;
      let open = false;
      let color = null;
      for (const row of samples) {
        if (row[0] < t0) continue;
        const want = s.color(row);
        if (want !== color) {
          // Start a new stroke, joined to the previous point, when the colour changes.
          if (open) { g.lineTo(x(row[0]), y(row[s.column])); g.stroke(); }
          color = want; g.strokeStyle = want; g.beginPath(); g.moveTo(x(row[0]), y(row[s.column])); open = true;
        } else {
          g.lineTo(x(row[0]), y(row[s.column]));
        }
      }
      if (open) g.stroke();
    }
  }
}

// --------------------------------------------------------------------- scene
const PALETTE = {
  sky: rgb('#e6eaee'), floor: rgb('#f6f8f9'), gridFine: rgb('#dde3e8'), gridHeavy: rgb('#b9c3cd'),
  ink: rgb('#14213d'), shadow: rgb('#14213d'),
};
const COLOR = {
  frame: rgb('#f3f5f7'), motor: rgb('#33415c'), board: rgb('#1f8a7d'), chip: rgb('#22304d'),
  driver: rgb('#d62828'), battery: rgb('#5a6878'), tyre: rgb('#22304d'), rim: rgb('#ffb703'),
  track: rgb('#8795a5'), push: rgb('#d62828'), steel: rgb('#b4bec9'), module: rgb('#33415c'),
  smallBoard: rgb('#2a5fb0'), tape: rgb('#e9ebe6'), led: rgb('#cfd4d6'),
};

// The real parts, as hardware/cad/build.py writes them to robot.bin (the
// file's layout is described in hardware/cad/simmesh.py). Each mesh is the
// parts of one colour family, in the robot's own frame: x forward, y up,
// z to the right, origin at the middle of the axle.
const FAMILY = {
  printed: COLOR.frame, tire: COLOR.tyre, motor: COLOR.motor, steel: COLOR.steel, pcb: COLOR.board,
  socket: COLOR.chip, module: COLOR.module, driver: COLOR.driver, battery: COLOR.battery,
  strap: COLOR.push, black: COLOR.chip, blue: COLOR.smallBoard, strip: COLOR.tape,
};

// How a status light's value (0..255 per colour, what the firmware would send
// to the LED) looks on screen. An LED at a fifth of its power still looks
// bright, so the values are lifted; null = the LED is off.
function glow(r, g, b) {
  if (!(r || g || b)) return null;
  return [r, g, b].map((v) => Math.pow(v / 255, 0.45));
}

async function loadModel(renderer) {
  const response = await fetch('robot.bin');
  if (!response.ok) throw new Error(`robot.bin: ${response.status}`);
  const file = await response.arrayBuffer();
  const view = new DataView(file);
  if (file.byteLength < 8 || view.getUint32(0, true) !== 0x314d4242) throw new Error('robot.bin is not a model file');
  const start = 8 + view.getUint32(4, true);
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(file, 8, start - 8)));
  const model = { wheelRadius: head.wheelRadius, trackWidth: head.trackWidth, body: [], wheel: [] };
  // The status strip's LEDs: { size: [x, y, z], at: [[x, y, z], ...] }, first LED first.
  model.leds = head.leds && head.leds.at.length ? head.leds : null;
  for (const mesh of head.meshes) {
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
    const name = `${mesh.group}/${mesh.family}`;
    renderer.shape(name, { tris, lines });
    // The wheels are printed in their own colour.
    const color = mesh.group === 'wheel' && mesh.family === 'printed' ? COLOR.rim : FAMILY[mesh.family] || COLOR.frame;
    model[mesh.group].push([name, color]);
  }
  return model;
}

// A stand-in made of boxes, drawn until the real parts have loaded (and if
// they cannot be). Same frame; sizes and positions in metres.
const BODY = [
  // [size x, y, z], [centre x, y, z], colour
  [[0.064, 0.160, 0.005], [0, 0.053, -0.0525], COLOR.frame],   // side plates
  [[0.064, 0.160, 0.005], [0, 0.053, 0.0525], COLOR.frame],
  [[0.0423, 0.0423, 0.040], [0, 0, -0.030], COLOR.motor],      // motors
  [[0.0423, 0.0423, 0.040], [0, 0, 0.030], COLOR.motor],
  [[0.064, 0.003, 0.0996], [0, 0.0315, 0], COLOR.frame],       // electronics shelf
  [[0.050, 0.0016, 0.070], [0, 0.040, 0], COLOR.board],
  [[0.026, 0.007, 0.052], [-0.009, 0.0445, 0], COLOR.chip],    // ESP32-S3 board
  [[0.012, 0.012, 0.020], [0.016, 0.047, -0.016], COLOR.driver], // stepper drivers
  [[0.012, 0.012, 0.020], [0.016, 0.047, 0.016], COLOR.driver],
  [[0.064, 0.003, 0.0996], [0, 0.0745, 0], COLOR.frame],       // battery shelf
  [[0.035, 0.026, 0.075], [0, 0.089, 0], COLOR.battery],
  [[0.064, 0.003, 0.0996], [0, 0.1315, 0], COLOR.frame],       // top shelf
  [[0.006, 0.006, 0.040], [0.031, 0.136, 0], COLOR.rim],       // marks the front
];

class Scene {
  constructor(renderer) {
    this.r = renderer;
    this.camera = { target: [0, 0.07, 0], azimuth: 0.95, elevation: 0.3, distance: 0.68 };
    this.track = new Float32Array(2 * 3000);
    this.trackCount = 0;
    this.pushShown = 0;   // seconds left to show the push arrow
    this.pushSign = 1;
    this.model = null;    // the real parts, once loadModel() has them
    this.lights = [];     // the status strip: one glow() colour per LED, null = off
  }

  clearTrack() { this.trackCount = 0; }

  draw(st, geometry, frameDt) {
    const r = this.r;
    // Simulation frame (x, y on the floor, z up) to the renderer's (x, up, -y).
    const px = st[S.x], pz = -st[S.y], radius = geometry.wheelRadius;
    const base = mat.multiply(mat.translate(px, radius, pz), mat.rotateY(st[S.yaw]));
    const body = mat.multiply(base, mat.rotateZ(-st[S.pitch]));
    const model = this.model;
    if (model) {
      for (const [shape, color] of model.body) r.solid(shape, body, color);
      if (model.leds) {
        model.leds.at.forEach((at, i) => {
          // A lit LED is drawn a little larger than it is, the way its glow looks.
          const on = this.lights[i], [sx, sy, sz] = model.leds.size, k = on ? 1.5 : 1;
          r.solid('box', mat.chain(body, mat.translate(...at), mat.scale(sx * k, sy * (on ? 1.2 : 1), sz * k)),
            on || COLOR.led, { lit: !on, shadow: false });
        });
      }
    } else {
      for (const [size, at, color] of BODY) {
        r.solid('box', mat.chain(body, mat.translate(...at), mat.scale(...size)), color);
      }
    }

    const half = geometry.trackWidth / 2;
    for (const [z, angle] of [[-half, st[S.wheelLeft]], [half, st[S.wheelRight]]]) {
      const wheel = mat.chain(base, mat.translate(0, 0, z), mat.rotateZ(-(st[S.pitch] + angle)));
      if (model) {
        // The file holds the right wheel; the left one is the same, turned
        // half a turn. The Robot sliders can ask for another wheel size.
        const grow = radius / model.wheelRadius;
        const placed = mat.chain(wheel, mat.rotateY(z < 0 ? Math.PI : 0), mat.scale(grow, grow, 1));
        for (const [shape, color] of model.wheel) r.solid(shape, placed, color);
        continue;
      }
      r.solid('cylinder', mat.multiply(wheel, mat.scale(radius, radius, 0.0196)), COLOR.tyre);
      r.solid('cylinder', mat.multiply(wheel, mat.scale(radius * 0.9, radius * 0.9, 0.022)), COLOR.rim);
      r.solid('box', mat.multiply(wheel, mat.scale(radius * 1.5, 0.007, 0.0236)), COLOR.tyre, { shadow: false });
      r.solid('cylinder', mat.multiply(wheel, mat.scale(0.012, 0.012, 0.027)), COLOR.tyre, { shadow: false });
    }

    if (model && geometry.trackWidth > model.trackWidth + 0.002) {
      // Wheels set wider apart than the real ones: a longer axle fills the gap.
      r.solid('cylinder', mat.multiply(base, mat.scale(0.0025, 0.0025, geometry.trackWidth)), COLOR.steel, { edges: false });
    }

    if (this.pushShown > 0) {
      // A red bar that jabs the robot from the side it was pushed from.
      this.pushShown -= frameDt;
      const reach = 0.05 + 0.5 * Math.max(0, this.pushShown);
      const at = mat.chain(base, mat.translate(-this.pushSign * (0.032 + reach + 0.06), geometry.pushHeight, 0));
      r.solid('box', mat.multiply(at, mat.scale(0.12, 0.012, 0.012)), COLOR.push);
    }

    // Track on the floor.
    const n = this.trackCount, t = this.track;
    if (n === 0 || Math.hypot(px - t[2 * n - 2], pz - t[2 * n - 1]) > 0.01) {
      if (n === t.length / 2) { t.copyWithin(0, 2); this.trackCount--; }
      t[2 * this.trackCount] = px; t[2 * this.trackCount + 1] = pz; this.trackCount++;
    }
    r.floorLine(t, this.trackCount, COLOR.track);

    // The camera follows the robot, easing rather than snapping.
    const k = 1 - Math.exp(-frameDt * 5), c = this.camera;
    c.target[0] += (px - c.target[0]) * k;
    c.target[2] += (pz - c.target[2]) * k;
    r.render(c);
  }
}

function orbitControls(canvas, camera) {
  const pointers = new Map();
  let pinch = 0;
  canvas.addEventListener('pointerdown', (e) => { canvas.setPointerCapture(e.pointerId); pointers.set(e.pointerId, [e.clientX, e.clientY]); pinch = 0; });
  canvas.addEventListener('pointermove', (e) => {
    const last = pointers.get(e.pointerId);
    if (!last) return;
    if (pointers.size === 1) {
      camera.azimuth += (e.clientX - last[0]) * 0.008;
      camera.elevation = Math.max(0.04, Math.min(1.45, camera.elevation + (e.clientY - last[1]) * 0.006));
    }
    pointers.set(e.pointerId, [e.clientX, e.clientY]);
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (pinch) camera.distance = Math.max(0.3, Math.min(6, camera.distance * (pinch / d)));
      pinch = d;
    }
  });
  const release = (e) => { pointers.delete(e.pointerId); pinch = 0; };
  canvas.addEventListener('pointerup', release);
  canvas.addEventListener('pointercancel', release);
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    camera.distance = Math.max(0.3, Math.min(6, camera.distance * Math.exp(e.deltaY * 0.0012)));
  }, { passive: false });
}

// ---------------------------------------------------------------------- main
async function main() {
  const core = await loadCore();
  const controller = readTable(core, 'bb_param');
  const robot = readTable(core, 'bb_plant_param');
  const robotParam = (name) => robot.find((p) => p.name === name);
  const controllerParam = (name) => controller.find((p) => p.name === name);
  const read = () => new Float32Array(core.memory.buffer, core.bb_state(), 24);

  const renderer = new Renderer($('view'), PALETTE);
  const scene = new Scene(renderer);
  loadModel(renderer).then((model) => { scene.model = model; },
    (error) => console.warn('Drawing the stand-in robot: the real parts did not load.', error));
  orbitControls($('view'), scene.camera);

  // --- panels
  // --- the remote
  // Served by tools/serve.py, this page is "the robot" for the remote-control
  // page: the server passes on what a remote sends, in the robot's own
  // protocol (docs/protocol.md), and takes telemetry back.
  const remote = { socket: null, count: 0, throttle: 0, steer: 0, heard: -1e9, told: 0, down: false };
  const tidy = (v, digits = 6) => +v.toPrecision(digits);
  const say = (message) => {
    if (remote.count && remote.socket && remote.socket.readyState === 1) remote.socket.send(JSON.stringify(message));
  };
  const sayParam = (p) => say({ t: 'par', n: p.name, v: tidy(p.get()), lo: tidy(p.min), hi: tidy(p.max) });

  const controllerSliders = buildPanel($('controller'), controller, CONTROLLER_GROUPS, 'c', (name) => sayParam(controllerParam(name)));
  buildPanel($('robot'), robot, ROBOT_GROUPS, 'r', (name, v) => {
    if (LINKED.includes(name)) controllerParam(name).set(v);
  });
  addSlider($('robot'), {
    id: 'loop', label: 'Control loop rate', unit: 'Hz', hint: 'How often the controller runs. The firmware uses 200.',
    min: 25, max: 500, value: core.bb_loop_hz(), def: 200, onInput: (v) => core.bb_set_loop_hz(v),
  });
  let pushForce = 2;
  addSlider($('push-slot'), {
    id: 'push', label: 'Push strength', unit: 'N for 0.1 s', min: 0.5, max: 10, value: pushForce, def: 2,
    onInput: (v) => { pushForce = v; },
  });

  // --- state the controls change
  const keys = new Set();
  const stick = { x: 0, y: 0 };
  let timeScale = 1, lift = null, distance = 0, lastXY = [0, 0], peakEffort = 0, wasStalled = false;
  const samples = [];
  const WINDOW = 10;

  function hear(text) {
    const [verb, a, b] = text.trim().split(',');
    if (verb === 'remotes') {
      const n = parseInt(a, 10) || 0;   // -1: another simulator window is the one being driven
      remote.count = Math.max(0, n);
      $('remote-state').textContent = n < 0 ? 'The remote drives another simulator window. Click here to drive this one' : n === 0 ? 'No remote connected' : n === 1 ? 'A remote is connected' : `${n} remotes are connected`;
      $('remote-state').dataset.on = remote.count ? 1 : 0;
    } else if (verb === 'd') {
      const throttle = parseFloat(a), steer = parseFloat(b);
      if (!Number.isFinite(throttle) || !Number.isFinite(steer)) return;
      remote.throttle = Math.max(-1, Math.min(1, throttle));
      remote.steer = Math.max(-1, Math.min(1, steer));
      remote.heard = performance.now();
    } else if (verb === 'arm') {
      const on = parseInt(a, 10) ? 1 : 0;
      core.bb_arm(on);
      if (on && Math.abs(st[S.pitch]) > 0.5) actions.stand();   // see report()
    } else if (verb === 'set') {
      const p = controllerParam(a), v = parseFloat(b);
      if (!p || !Number.isFinite(v)) return;
      p.set(Math.max(p.min, Math.min(p.max, v)));
      controllerSliders.get(a)?.(p.get());
      sayParam(p);
    } else if (verb === 'get') {
      controller.forEach(sayParam);
    } else if (verb === 'defaults') {
      for (const p of controller) {
        if (LINKED.includes(p.name)) continue;   // geometry stays the simulated robot's
        p.set(p.def);
        controllerSliders.get(p.name)?.(p.def);
      }
      controller.forEach(sayParam);
      say({ t: 'msg', text: 'Defaults restored in the simulator' });
    } else if (verb === 'save') {
      say({ t: 'msg', text: 'The simulator keeps settings until its page is reloaded' });
    } else if (verb === 'cal') {
      say({ t: 'msg', text: 'The simulated gyro needs no calibration' });
    }
  }

  // --- status lights: the pixels the firmware would send to its LED strip,
  // from the same code (core/src/status_light.cpp).
  const lights = { count: 0, cells: [], shown: '', said: '' };
  function showLights() {
    const count = scene.model && scene.model.leds ? scene.model.leds.at.length : 5;
    if (count !== lights.count) {
      lights.count = count;
      lights.shown = '';
      $('lights').replaceChildren(...Array.from({ length: count }, () => document.createElement('i')));
      lights.cells = [...$('lights').children];
      // what each light is for, under it (a short strip is all state)
      const jobs = count >= 5 ? ['Left motor', 'Remote', 'State', 'Battery', 'Right motor'] : ['State'];
      $('lights-jobs').replaceChildren(...jobs.map((job) => {
        const name = document.createElement('span');
        name.textContent = job;
        if (job === 'State') name.style.gridColumn = `span ${count >= 5 ? count - 4 : count}`;
        return name;
      }));
    }
    const preview = $('lights-show').value;
    core.bb_status_set(remote.count ? 1 : 0, preview === 'low' ? 2 : preview === 'empty' ? 3 : 1,
      preview === 'imu' ? 1 : 0, preview === 'starting' ? 1 : 0);
    const bytes = new Uint8Array(core.memory.buffer, core.bb_status(count, (performance.now() / 1000) % 60), 3 * count);
    scene.lights = lights.cells.map((_, i) => glow(bytes[3 * i], bytes[3 * i + 1], bytes[3 * i + 2]));
    const key = bytes.join();
    if (key !== lights.shown) {
      lights.shown = key;
      lights.cells.forEach((cell, i) => {
        const on = scene.lights[i];
        cell.style.background = cell.style.color = on ? `rgb(${on.map((v) => Math.round(v * 255)).join()})` : '';
        cell.dataset.on = on ? 1 : 0;
      });
    }
    const text = lightsText(preview);
    if (text !== lights.said) { lights.said = text; $('lights-text').textContent = text; }
  }
  function lightsText(preview) {
    let text;
    if (preview === 'starting') return 'White: starting up and measuring the gyro. Keep the robot still.';
    if (preview === 'imu') text = 'State blinks red: the motion sensor does not answer.';
    else if (preview === 'empty') text = 'State is orange and the battery light blinks red: the battery is empty and the motors are off.';
    else if (!st[S.armed]) text = 'State is orange: the motors are switched off.';
    else if (st[S.state] === 1) text = 'State is green: balancing. It turns yellow, then red, as the wheels run out of speed. The end lights are the motors: cyan forward, magenta backward, brighter with speed, red at top speed.';
    else text = 'State is violet: waiting to be stood up. It gets brighter as the robot comes upright.';
    if (preview === 'low') text += ' The battery light is amber: getting low.';
    if (remote.count) text += ' Blue: a remote is connected, bright while it steers.';
    return text;
  }

  const actions = {
    push(sign) { core.bb_push(sign * pushForce, 0.1); scene.pushShown = 0.3; scene.pushSign = sign; },
    knock() { core.bb_push(30, 0.2); scene.pushShown = 0.35; scene.pushSign = 1; },
    stand() { lift = { t: 0, from: read()[S.pitch] }; },
    arm() { core.bb_arm(read()[S.armed] ? 0 : 1); },
    reset() {
      core.bb_reset(0);
      scene.clearTrack(); samples.length = 0; distance = 0; lastXY = [0, 0]; lift = null;
    },
  };
  $('push-back').addEventListener('click', () => actions.push(1));
  $('push-front').addEventListener('click', () => actions.push(-1));
  $('knock').addEventListener('click', actions.knock);
  $('stand').addEventListener('click', actions.stand);
  $('arm').addEventListener('click', actions.arm);
  $('reset').addEventListener('click', actions.reset);
  document.querySelectorAll('#time button').forEach((b) => b.addEventListener('click', () => {
    timeScale = +b.dataset.scale;
    document.querySelectorAll('#time button').forEach((o) => o.setAttribute('aria-pressed', o === b));
  }));

  const DRIVE = { ArrowUp: 'f', KeyW: 'f', ArrowDown: 'b', KeyS: 'b', ArrowLeft: 'l', KeyA: 'l', ArrowRight: 'r', KeyD: 'r' };
  const HOTKEYS = { Space: () => actions.push(1), KeyB: () => actions.push(-1), KeyK: actions.knock, KeyU: actions.stand, KeyM: actions.arm, KeyR: actions.reset };
  window.addEventListener('keydown', (e) => {
    // Arrow keys belong to a slider while one has focus.
    const inSlider = e.target instanceof HTMLInputElement;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (DRIVE[e.code] && !(inSlider && e.code.startsWith('Arrow'))) { e.preventDefault(); keys.add(DRIVE[e.code]); }
    else if (HOTKEYS[e.code] && !e.repeat && !(e.target instanceof HTMLButtonElement && e.code === 'Space')) { e.preventDefault(); HOTKEYS[e.code](); }
  });
  window.addEventListener('keyup', (e) => { if (DRIVE[e.code]) keys.delete(DRIVE[e.code]); });
  window.addEventListener('blur', () => keys.clear());

  const pad = $('pad'), knob = $('knob');
  let padHeld = false;
  const padMove = (e) => {
    const r = pad.getBoundingClientRect(), reach = r.width * 0.31;
    let dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height / 2);
    const d = Math.hypot(dx, dy);
    if (d > reach) { dx *= reach / d; dy *= reach / d; }
    stick.x = dx / reach; stick.y = -dy / reach;
    knob.style.transform = `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px))`;
  };
  const padRelease = () => { padHeld = false; stick.x = stick.y = 0; knob.style.transform = 'translate(-50%, -50%)'; };
  pad.addEventListener('pointerdown', (e) => { pad.setPointerCapture(e.pointerId); padHeld = true; padMove(e); });
  pad.addEventListener('pointermove', (e) => { if (padHeld) padMove(e); });
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach((t) => pad.addEventListener(t, padRelease));

  // --- "copy changes for the real robot"
  $('copy').addEventListener('click', async () => {
    const changed = controller.filter((p) => Math.abs(p.get() - p.def) > (p.max - p.min) / 1000 && !LINKED.includes(p.name));
    const out = $('export-out');
    if (!changed.length) { out.innerHTML = '<p>Nothing to copy: the controller settings are still the defaults.</p>'; return; }
    const text = changed.map((p) => `set ${p.name} ${format(p.get())}`).join('\n') + '\nsave';
    out.innerHTML = '<pre></pre><p></p>';
    out.querySelector('pre').textContent = text;
    let copied = false;
    try { await navigator.clipboard.writeText(text); copied = true; } catch (e) { /* shown below either way */ }
    out.querySelector('p').textContent = (copied ? 'Copied. ' : '') + 'Paste these lines into the firmware\'s serial console, or set the same values in the remote\'s Tuning screen.';
  });

  // --- plots
  const ink = () => '#14213d';
  const plots = [
    new Plot($('plot-tilt'), { span: 6, series: [
      { column: 3, color: () => '#c47f00' }, { column: 2, color: () => '#1f8a7d' }, { column: 1, color: ink, width: 1.8 }] }),
    new Plot($('plot-speed'), { span: 0.7, series: [
      { column: 5, color: () => '#c47f00' }, { column: 4, color: ink, width: 1.8 }] }),
    new Plot($('plot-effort'), { span: 100, floor: 0, series: [
      { column: 6, color: (row) => (row[7] ? '#d62828' : '#14213d'), width: 1.8 }] }),
  ];

  // --- one step of simulated time
  function advance(seconds) {
    let throttle = stick.y, steer = stick.x;
    if (keys.size) {
      throttle = (keys.has('f') ? 1 : 0) - (keys.has('b') ? 1 : 0);
      steer = (keys.has('r') ? 1 : 0) - (keys.has('l') ? 1 : 0);
    } else if (!padHeld && performance.now() - remote.heard < 500) {
      // The remote drives while this page's own controls are idle. Like the
      // robot, the simulator drops a command that is half a second old.
      throttle = remote.throttle; steer = remote.steer;
    }
    core.bb_command(throttle, steer);
    if (lift) {
      // A hand turns the robot upright over half a second, then holds it
      // there until the controller takes over (or gives up waiting).
      lift.t += seconds;
      const upright = controllerParam('angle_trim').get(), u = Math.min(1, lift.t / 0.5);
      const ease = u * u * (3 - 2 * u), rate = u < 1 ? (upright - lift.from) * 6 * u * (1 - u) / 0.5 : 0;
      core.bb_place(lift.from + (upright - lift.from) * ease, rate);
    }
    core.bb_advance(seconds);
    const st = read();
    if (lift && (st[S.state] === 1 || lift.t > 2.5)) lift = null;
    distance += Math.hypot(st[S.x] - lastXY[0], st[S.y] - lastXY[1]);
    lastXY = [st[S.x], st[S.y]];
    peakEffort = Math.max(peakEffort, st[S.effort]);
    wasStalled = wasStalled || st[S.stalled] > 0;
    const last = samples.length ? samples[samples.length - 1][0] : -1;
    if (st[S.time] - last >= 1 / 60) {
      samples.push([st[S.time], st[S.pitch] * DEG, st[S.sensedPitch] * DEG, st[S.targetPitch] * DEG,
        st[S.speed], st[S.speedTarget], Math.min(peakEffort, 1.5) * 100, wasStalled ? 1 : 0]);
      peakEffort = 0; wasStalled = false;
      while (samples.length && samples[0][0] < st[S.time] - WINDOW - 1) samples.shift();
    }
    return st;
  }

  function describe(st) {
    if (!st[S.armed]) return ['Motors off', 'stop'];
    if (st[S.stalled]) return ['Motors skipping steps', 'stop'];
    if (st[S.state] === 1) return ['Balancing', 'go'];
    if (Math.abs(st[S.pitch]) > 0.5) return ['Fallen over. Stand it up to carry on', 'stop'];
    return ['Waiting to be held upright', ''];
  }

  let st = read(), lastFrame = performance.now(), lastPaint = -1e9, shownStatus = '';

  // Telemetry for the remote, ten times a second like the firmware.
  function report() {
    const now = performance.now();
    if (!remote.count) return;
    // Nobody holding a phone can reach in and pick the robot up, so the
    // simulator does it when the remote asks to drive or to start.
    const down = !!st[S.armed] && st[S.state] !== 1 && Math.abs(st[S.pitch]) > 0.5 && !lift;
    if (down && !remote.down) say({ t: 'msg', text: 'Fallen over. Move the stick to stand it up' });
    remote.down = down;
    if (down && now - remote.heard < 500 && Math.max(Math.abs(remote.throttle), Math.abs(remote.steer)) > 0.3) actions.stand();
    if (now - remote.told < 100) return;
    remote.told = now;
    say({
      t: 'tel', st: st[S.state], arm: st[S.armed] ? 1 : 0, flt: 0,
      pitch: tidy(st[S.sensedPitch] * DEG, 4), tgt: tidy(st[S.targetPitch] * DEG, 4),
      spd: tidy(st[S.sensedSpeed], 3), spt: tidy(st[S.speedTarget], 3),
      dist: tidy((st[S.wheelLeft] + st[S.wheelRight]) / 2 * controllerParam('wheel_radius').get(), 5),
      bat: 11.6, hz: Math.round(core.bb_loop_hz()),
    });
  }

  function heardRemote(text) {
    hear(text);
    // A page that is not on screen gets no animation frames. Messages still
    // arrive (a remote sends twenty a second), so they keep the simulation
    // going.
    if (document.hidden || performance.now() - lastPaint > 150) {
      const now = performance.now(), dt = Math.min(0.05, (now - lastFrame) / 1000);
      if (dt < 0.01) return;
      lastFrame = now;
      if (timeScale > 0) st = advance(dt * timeScale);
      report();
    }
  }

  function linkRemote(link) {
    const address = link.addresses && link.addresses[0];
    const url = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname) && address
      ? `http://${address}:${link.port}/remote/` : new URL('../remote/', location.href).href;
    $('remote-url').href = url;
    $('remote-url').textContent = url.replace(/^https?:\/\//, '');
    $('remote-link').hidden = false;
    const connect = () => {
      const socket = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/sim`);
      remote.socket = socket;
      socket.onmessage = (e) => heardRemote(String(e.data));
      // With several simulator windows open, the remote drives the one on
      // screen: a window that is being drawn says so when it connects.
      socket.onopen = () => setTimeout(() => { if (performance.now() - lastPaint < 300) claim(); }, 300);
      socket.onclose = () => { hear('remotes,0'); setTimeout(connect, 2000); };
      socket.onerror = () => socket.close();
    };
    const claim = () => { if (remote.socket && remote.socket.readyState === 1) remote.socket.send('front'); };
    document.addEventListener('visibilitychange', () => { if (!document.hidden) claim(); });
    window.addEventListener('focus', claim);
    $('remote-state').addEventListener('click', claim);
    connect();
  }

  // On a plain web host (the project's site) there is no such server. There a
  // remote page that is open in the same browser finds this one over a
  // BroadcastChannel: it asks once a second, and the simulator window that is
  // the one being driven answers.
  function linkTab() {
    if (!window.BroadcastChannel) return;
    const channel = new BroadcastChannel('balance-bot');
    const remotes = new Map();   // a remote's id -> when it was last heard
    let driven = true, shown = 0;
    remote.socket = { readyState: 1, send: (text) => { if (driven) channel.postMessage({ from: 'sim', text }); } };
    const count = () => {
      const now = performance.now();
      for (const [who, when] of remotes) if (now - when > 2500) remotes.delete(who);
      const n = driven ? remotes.size : remotes.size ? -1 : 0;
      if (n !== shown) { shown = n; hear(`remotes,${n}`); }
    };
    // With several simulator windows open, the remote drives the one that
    // was opened or looked at last.
    const claim = () => {
      if (driven) return;
      driven = true;
      channel.postMessage({ from: 'sim', claim: 1 });
      count();
    };
    channel.onmessage = (e) => {
      const m = e.data;
      if (!m) return;
      if (m.from === 'sim') { if (m.claim) { driven = false; count(); } return; }
      if (m.from !== 'remote') return;
      if (m.bye) remotes.delete(m.id); else remotes.set(m.id, performance.now());
      count();
      if (!driven) return;
      if (typeof m.text === 'string') heardRemote(m.text);
      else channel.postMessage({ from: 'sim' });   // "is a simulator there?"
    };
    channel.postMessage({ from: 'sim', claim: 1 });
    setInterval(count, 1000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) claim(); });
    window.addEventListener('focus', claim);
    $('remote-state').addEventListener('click', claim);
    window.addEventListener('pagehide', () => { if (driven) channel.postMessage({ from: 'sim', bye: 1 }); });
    $('remote-how').lastChild.textContent = ' in another window of this browser. It drives this robot the way it would drive the real one.';
    $('remote-link').hidden = false;
  }

  // Only tools/serve.py answers /link. Anywhere else a remote can only be in
  // this browser.
  const findLink = (tries) => fetch('/link').then((r) => (r.ok ? r.json() : null)).then(
    (link) => { if (link && link.relay) linkRemote(link); else linkTab(); },
    () => {
      if (!location.protocol.startsWith('http')) return;
      if (tries > 0) setTimeout(() => findLink(tries - 1), 3000); else linkTab();
    });
  findLink(5);

  function frame(now) {
    const dt = Math.min(0.05, (now - lastFrame) / 1000);
    lastFrame = now;
    lastPaint = performance.now();
    if (timeScale > 0 && dt > 0) st = advance(dt * timeScale);
    report();
    showLights();
    scene.draw(st, {
      wheelRadius: robotParam('wheel_radius').get(), trackWidth: robotParam('track_width').get(),
      pushHeight: robotParam('push_height').get(),
    }, dt);

    const [text, tone] = describe(st);
    if (text !== shownStatus) { shownStatus = text; $('status').textContent = text; $('status').dataset.tone = tone; }
    $('clock').textContent = `${st[S.time].toFixed(1)} s`;
    // "+ 0" turns a rounded "-0.0" into "0.0".
    $('tilt').textContent = (Math.round(st[S.pitch] * DEG * 10) / 10 + 0).toFixed(1);
    $('speed').textContent = (Math.round(st[S.speed] * 100) / 100 + 0).toFixed(2);
    $('travel').textContent = distance.toFixed(1);
    $('arm').firstChild.textContent = st[S.armed] ? 'Switch motors off ' : 'Switch motors on ';
    for (const p of plots) p.draw(samples, WINDOW);
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  // For tests and for poking at it from the browser console.
  window.__sim = { core, advance, state: () => read(), actions, scene, S, lights };
}

main().catch((error) => {
  $('status').textContent = '';
  $('failure').classList.add('show');
  $('failure').textContent = `The simulator could not start. ${error.message} It needs a browser with WebAssembly and WebGL, and the page must be opened from a web server (not as a file).`;
  console.error(error);
});
