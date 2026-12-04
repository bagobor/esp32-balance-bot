// A small WebGL renderer for the simulator: flat-shaded boxes and cylinders
// with inked edges, a drafting-grid floor and a planar shadow. No dependencies.
//
// World frame: Y is up, the floor is the plane y = 0, units are metres.

// ------------------------------------------------------------------ matrices
// 4x4 matrices are Float32Array(16) in column-major order, as WebGL wants.
export const mat = {
  identity() {
    return new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  },
  multiply(a, b) {
    const o = new Float32Array(16);
    for (let c = 0; c < 4; c++) {
      for (let r = 0; r < 4; r++) {
        o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
      }
    }
    return o;
  },
  chain(...ms) {
    return ms.reduce((a, b) => mat.multiply(a, b));
  },
  translate(x, y, z) {
    const m = mat.identity();
    m[12] = x; m[13] = y; m[14] = z;
    return m;
  },
  scale(x, y, z) {
    const m = mat.identity();
    m[0] = x; m[5] = y; m[10] = z;
    return m;
  },
  rotateY(a) {
    const c = Math.cos(a), s = Math.sin(a), m = mat.identity();
    m[0] = c; m[2] = -s; m[8] = s; m[10] = c;
    return m;
  },
  rotateZ(a) {
    const c = Math.cos(a), s = Math.sin(a), m = mat.identity();
    m[0] = c; m[1] = s; m[4] = -s; m[5] = c;
    return m;
  },
  perspective(fovY, aspect, near, far) {
    const f = 1 / Math.tan(fovY / 2), m = new Float32Array(16);
    m[0] = f / aspect; m[5] = f; m[10] = (far + near) / (near - far); m[11] = -1;
    m[14] = (2 * far * near) / (near - far);
    return m;
  },
  // `up` is 1, or -1 for a camera that has gone over the top and hangs head down.
  lookAt(eye, target, up = 1) {
    let zx = eye[0] - target[0], zy = eye[1] - target[1], zz = eye[2] - target[2];
    const zl = Math.hypot(zx, zy, zz); zx /= zl; zy /= zl; zz /= zl;
    // x = up (0,1,0) cross z
    let xx = up * zz, xz = -up * zx;
    const xl = Math.hypot(xx, xz); xx /= xl; xz /= xl;
    const yx = zy * xz, yy = zz * xx - zx * xz, yz = -zy * xx;
    const m = mat.identity();
    m[0] = xx; m[4] = 0; m[8] = xz;
    m[1] = yx; m[5] = yy; m[9] = yz;
    m[2] = zx; m[6] = zy; m[10] = zz;
    m[12] = -(xx * eye[0] + xz * eye[2]);
    m[13] = -(yx * eye[0] + yy * eye[1] + yz * eye[2]);
    m[14] = -(zx * eye[0] + zy * eye[1] + zz * eye[2]);
    return m;
  },
  // Flattens geometry onto the floor along the light direction.
  shadow(light, height) {
    const m = mat.identity();
    m[4] = -light[0] / light[1]; m[5] = 0; m[6] = -light[2] / light[1];
    m[13] = height;
    return m;
  },
};

export function rgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
}

// -------------------------------------------------------------------- meshes
function boxGeometry() {
  const faces = [
    [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [[-1, 0, 0], [0, 0, 1], [0, 1, 0]],
    [[0, 1, 0], [0, 0, 1], [1, 0, 0]], [[0, -1, 0], [1, 0, 0], [0, 0, 1]],
    [[0, 0, 1], [1, 0, 0], [0, 1, 0]], [[0, 0, -1], [0, 1, 0], [1, 0, 0]],
  ];
  const tris = [], lines = [];
  for (const [n, u, v] of faces) {
    const corner = (a, b) => [0, 1, 2].map((i) => 0.5 * (n[i] + a * u[i] + b * v[i]));
    const q = [corner(-1, -1), corner(1, -1), corner(1, 1), corner(-1, 1)];
    for (const i of [0, 1, 2, 0, 2, 3]) tris.push(...q[i], ...n);
    for (let i = 0; i < 4; i++) lines.push(...q[i], ...q[(i + 1) % 4]);
  }
  return { tris, lines };
}

// Axis along Z, radius 1, length 1.
function cylinderGeometry(segments) {
  const tris = [], lines = [];
  for (let i = 0; i < segments; i++) {
    const a0 = (i / segments) * 2 * Math.PI, a1 = ((i + 1) / segments) * 2 * Math.PI;
    const c0 = Math.cos(a0), s0 = Math.sin(a0), c1 = Math.cos(a1), s1 = Math.sin(a1);
    tris.push(c0, s0, -0.5, c0, s0, 0, c1, s1, -0.5, c1, s1, 0, c1, s1, 0.5, c1, s1, 0);
    tris.push(c0, s0, -0.5, c0, s0, 0, c1, s1, 0.5, c1, s1, 0, c0, s0, 0.5, c0, s0, 0);
    for (const z of [-0.5, 0.5]) {
      const n = z > 0 ? 1 : -1;
      if (z > 0) tris.push(0, 0, z, 0, 0, n, c0, s0, z, 0, 0, n, c1, s1, z, 0, 0, n);
      else tris.push(0, 0, z, 0, 0, n, c1, s1, z, 0, 0, n, c0, s0, z, 0, 0, n);
      lines.push(c0, s0, z, c1, s1, z);
    }
  }
  return { tris, lines };
}

const VERTEX = `
attribute vec3 aPos;
attribute vec3 aNormal;
uniform mat4 uViewProj, uModel;
varying vec3 vNormal, vWorld;
void main() {
  vec4 w = uModel * vec4(aPos, 1.0);
  vWorld = w.xyz;
  vNormal = mat3(uModel) * aNormal;
  gl_Position = uViewProj * w;
}`;

const FRAGMENT = `
precision mediump float;
uniform vec3 uColor, uLight, uFog, uFocus;
uniform float uLit, uAlpha, uFogNear, uFogFar;
varying vec3 vNormal, vWorld;
void main() {
  vec3 c = uColor;
  if (uLit > 0.5) c *= 0.74 + 0.26 * dot(normalize(vNormal), uLight);
  float f = smoothstep(uFogNear, uFogFar, distance(vWorld.xz, uFocus.xz));
  gl_FragColor = vec4(mix(c, uFog, f), uAlpha);
}`;

export class Renderer {
  constructor(canvas, palette) {
    this.canvas = canvas;
    const gl = canvas.getContext('webgl', { antialias: true, stencil: true, alpha: false });
    if (!gl) throw new Error('WebGL is not available in this browser.');
    this.gl = gl;
    this.palette = palette;
    this.light = (() => { const v = [0.45, 1, 0.3], l = Math.hypot(...v); return v.map((c) => c / l); })();

    const compile = (type, src) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      return s;
    };
    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl.VERTEX_SHADER, VERTEX));
    gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, FRAGMENT));
    gl.bindAttribLocation(prog, 0, 'aPos');
    gl.bindAttribLocation(prog, 1, 'aNormal');
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    gl.useProgram(prog);
    this.u = {};
    for (const name of ['uViewProj', 'uModel', 'uColor', 'uLight', 'uFog', 'uFocus', 'uLit', 'uAlpha', 'uFogNear', 'uFogFar']) {
      this.u[name] = gl.getUniformLocation(prog, name);
    }

    this.meshes = {};
    this.shape('box', boxGeometry());
    this.shape('cylinder', cylinderGeometry(48));

    // Floor grid: fine lines every 10 cm, heavier ones every 50 cm.
    // Each line is cut into half-metre pieces: very long lines that leave the
    // view at a shallow angle are drawn unevenly by some GPUs.
    const fine = [], heavy = [], half = 6;
    for (let i = -half * 10; i <= half * 10; i++) {
      const p = i / 10, into = i % 5 === 0 ? heavy : fine;
      for (let q = -half; q < half; q += 0.5) into.push(p, 0, q, p, 0, q + 0.5, q, 0, p, q + 0.5, 0, p);
    }
    this.gridFine = { buf: this.buffer(fine), count: fine.length / 3 };
    this.gridHeavy = { buf: this.buffer(heavy), count: heavy.length / 3 };
    this.dynamic = gl.createBuffer();
    this.items = [];
    this.polylines = [];
  }

  buffer(data) {
    const gl = this.gl, b = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
    return b;
  }

  // Add a shape for solid() to draw. `tris` holds a position and a normal
  // for every corner (6 numbers), `lines` the two ends of every edge line
  // (3 numbers each).
  shape(name, { tris, lines }) {
    this.meshes[name] = {
      tris: this.buffer(tris), triCount: tris.length / 6,
      lines: this.buffer(lines), lineCount: lines.length / 3,
    };
  }

  // Queue a solid for this frame. `shape` is 'box', 'cylinder' or one added with shape().
  // `lit: false` draws it in its plain colour whichever way it faces: a lamp.
  // `ink` is the colour of its edge lines, where the palette's is not wanted.
  // `part` draws only the first part of the shape's triangles, 0..1: a wire as far as it has been laid.
  solid(shape, model, color, { edges = true, shadow = true, lit = true, ink = null, part = 1 } = {}) {
    const mesh = this.meshes[shape];
    const count = part >= 1 ? mesh.triCount : 3 * Math.floor((mesh.triCount / 3) * Math.max(0, part));
    this.items.push({ mesh, model, color, edges, shadow, lit, ink, count });
  }

  // Queue a line strip lying on the floor: points = [x, z, x, z, ...].
  floorLine(points, count, color) {
    this.polylines.push({ points, count, color });
  }

  resize() {
    const c = this.canvas, dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.round(c.clientWidth * dpr), h = Math.round(c.clientHeight * dpr);
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    this.gl.viewport(0, 0, c.width, c.height);
  }

  // camera = { target: [x, y, z], azimuth, elevation, distance }
  render(camera) {
    const gl = this.gl, u = this.u, p = this.palette;
    this.resize();
    const ce = Math.cos(camera.elevation), t = camera.target;
    const eye = [
      t[0] + camera.distance * ce * Math.cos(camera.azimuth),
      t[1] + camera.distance * Math.sin(camera.elevation),
      t[2] + camera.distance * ce * Math.sin(camera.azimuth),
    ];
    const aspect = this.canvas.width / Math.max(1, this.canvas.height);
    const viewProj = mat.multiply(mat.perspective(0.6, aspect, 0.02, 60), mat.lookAt(eye, t, ce < 0 ? -1 : 1));

    gl.clearColor(...p.sky, 1);
    gl.clearStencil(0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT | gl.STENCIL_BUFFER_BIT);
    gl.uniformMatrix4fv(u.uViewProj, false, viewProj);
    gl.uniform3fv(u.uLight, this.light);
    gl.uniform3fv(u.uFog, p.sky);
    gl.uniform3f(u.uFocus, t[0], 0, t[2]);
    gl.uniform1f(u.uFogNear, 1.2);
    gl.uniform1f(u.uFogFar, 5.5);

    const positionsOnly = (buf) => {
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
      gl.disableVertexAttribArray(1);
      gl.vertexAttrib3f(1, 0, 1, 0);
    };
    const withNormals = (buf) => {
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.enableVertexAttribArray(0);
      gl.enableVertexAttribArray(1);
      gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0);
      gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12);
    };
    const paint = (color, lit, alpha = 1) => {
      gl.uniform3fv(u.uColor, color);
      gl.uniform1f(u.uLit, lit ? 1 : 0);
      gl.uniform1f(u.uAlpha, alpha);
    };

    // --- floor: a sheet with a grid, which follows the robot in 0.5 m steps
    gl.disable(gl.DEPTH_TEST);
    gl.disable(gl.BLEND);
    const gx = Math.round(t[0] * 2) / 2, gz = Math.round(t[2] * 2) / 2;
    withNormals(this.meshes.box.tris);
    gl.uniformMatrix4fv(u.uModel, false, mat.multiply(mat.translate(gx, 0, gz), mat.scale(16, 0, 16)));
    paint(p.floor, false);
    gl.drawArrays(gl.TRIANGLES, 0, this.meshes.box.triCount);
    gl.uniformMatrix4fv(u.uModel, false, mat.translate(gx, 0, gz));
    positionsOnly(this.gridFine.buf);
    paint(p.gridFine, false);
    gl.drawArrays(gl.LINES, 0, this.gridFine.count);
    positionsOnly(this.gridHeavy.buf);
    paint(p.gridHeavy, false);
    gl.drawArrays(gl.LINES, 0, this.gridHeavy.count);

    // --- lines drawn on the floor (the robot's track)
    gl.uniformMatrix4fv(u.uModel, false, mat.identity());
    for (const line of this.polylines) {
      if (line.count < 2) continue;
      const data = new Float32Array(line.count * 3);
      for (let i = 0; i < line.count; i++) { data[i * 3] = line.points[i * 2]; data[i * 3 + 2] = line.points[i * 2 + 1]; }
      gl.bindBuffer(gl.ARRAY_BUFFER, this.dynamic);
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
      positionsOnly(this.dynamic);
      paint(line.color, false);
      gl.drawArrays(gl.LINE_STRIP, 0, line.count);
    }

    // --- shadow: every solid flattened onto the floor, darkened once
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.enable(gl.STENCIL_TEST);
    gl.stencilFunc(gl.EQUAL, 0, 0xff);
    gl.stencilOp(gl.KEEP, gl.KEEP, gl.INCR);
    const flatten = mat.shadow(this.light, 0);
    paint(p.shadow, false, 0.16);
    for (const item of this.items) {
      if (!item.shadow) continue;
      withNormals(item.mesh.tris);
      gl.uniformMatrix4fv(u.uModel, false, mat.multiply(flatten, item.model));
      gl.drawArrays(gl.TRIANGLES, 0, item.count);
    }
    gl.disable(gl.STENCIL_TEST);
    gl.disable(gl.BLEND);

    // --- solids, then their edges in ink
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);
    gl.enable(gl.CULL_FACE);
    gl.enable(gl.POLYGON_OFFSET_FILL);
    gl.polygonOffset(1, 1);
    for (const item of this.items) {
      withNormals(item.mesh.tris);
      gl.uniformMatrix4fv(u.uModel, false, item.model);
      paint(item.color, item.lit);
      gl.drawArrays(gl.TRIANGLES, 0, item.count);
    }
    gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.disable(gl.CULL_FACE);
    for (const item of this.items) {
      if (!item.edges) continue;
      paint(item.ink || p.ink, false);
      positionsOnly(item.mesh.lines);
      gl.uniformMatrix4fv(u.uModel, false, item.model);
      gl.drawArrays(gl.LINES, 0, item.mesh.lineCount);
    }

    this.items.length = 0;
    this.polylines.length = 0;
  }
}
