// PIPEMEMORY: 3D cutaway of a polyethylene pipe segment whose wall cut faces
// are coloured by a solver-computed radial concentration profile Cp(r).
//
// The model is 1-D radial: Cp depends only on r. Every coloured surface reads
// one shared 1 x n DataTexture (one texel per finite-volume cell), so setState
// only rewrites n RGBA texels and a few material uniforms. No geometry is
// rebuilt during playback.

import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

import { COLORMAP_STOPS, contaminationColor } from './colormap.js';
export { COLORMAP_STOPS, contaminationColor };

/** Log-scale mapping used for both wall and water. v<=0 -> 0. */
function logT(v, scaleMax, decades) {
  if (!(v > 0) || !(scaleMax > 0)) return 0;
  const t = (Math.log10(v / scaleMax) + decades) / decades;
  return Math.min(1, Math.max(0, t));
}

const WEDGE_CENTER = Math.PI / 3; // removed wedge faces up-and-toward the viewer
const WEDGE_WIDTH = (105 * Math.PI) / 180;
const LENGTH_IN_RADII = 4.6;
const ARC_SEGMENTS = 96;
const STRIPE_CENTER = -0.32; // blue extrusion stripe on the lower front flank
const STRIPE_WIDTH = 0.085;

// Position for axis along x; angle theta measured in the y-z plane.
function P(x, r, th) {
  return [x, r * Math.sin(th), r * Math.cos(th)];
}

// Build an indexed grid geometry from a (na+1) x (nb+1) vertex lattice.
function gridGeometry(na, nb, vertexFn) {
  const pos = [];
  const uv = [];
  for (let i = 0; i <= na; i++) {
    for (let j = 0; j <= nb; j++) {
      const { p, u, v } = vertexFn(i, j);
      pos.push(p[0], p[1], p[2]);
      uv.push(u, v);
    }
  }
  const idx = [];
  const w = nb + 1;
  for (let i = 0; i < na; i++) {
    for (let j = 0; j < nb; j++) {
      const a = i * w + j, b = a + 1, c = a + w, d = c + 1;
      idx.push(a, c, b, b, c, d);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

function makeStreakTexture() {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 512;
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, c.width, c.height);
  // Deterministic pseudo-random streaks (axis direction = canvas y).
  let s = 1234567;
  const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  for (let k = 0; k < 70; k++) {
    const x = rnd() * c.width;
    const y = rnd() * c.height;
    const len = 40 + rnd() * 140;
    const a = 0.12 + rnd() * 0.35;
    const g = ctx.createLinearGradient(0, y, 0, y + len);
    g.addColorStop(0, 'rgba(255,255,255,0)');
    g.addColorStop(0.5, `rgba(255,255,255,${a})`);
    g.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = g;
    ctx.fillRect(x, y, 1 + rnd() * 1.5, len);
    if (y + len > c.height) ctx.fillRect(x, y - c.height, 1.5, len); // wrap
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(3, 1);
  return t;
}

function makeShadowTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(128, 128, 0, 128, 128, 128);
  g.addColorStop(0, 'rgba(0,0,0,0.62)');
  g.addColorStop(0.45, 'rgba(0,0,0,0.32)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 256, 256);
  return new THREE.CanvasTexture(c);
}

export class PipeScene {
  constructor(container, options = {}) {
    if (!container) throw new Error('PipeScene: container element required');
    this.container = container;
    this.options = { background: 'transparent', ...options };
    this._disposed = false;
    this._phase = 'start';
    this._flowSpeed = 0;
    this._flowTarget = 0;
    this._streakOpacity = 0;
    this._streakTarget = 0;
    this._n = 0;
    this._lastState = null;

    const navy = this.options.background === 'navy';
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: !navy });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.setClearColor(navy ? 0x0a1322 : 0x000000, navy ? 1 : 0);
    renderer.domElement.style.display = 'block';
    renderer.domElement.style.width = '100%';
    renderer.domElement.style.height = '100%';
    container.appendChild(renderer.domElement);
    this.renderer = renderer;

    const scene = new THREE.Scene();
    if (navy) scene.background = new THREE.Color(0x0a1322);
    const pmrem = new THREE.PMREMGenerator(renderer);
    this._envRT = pmrem.fromScene(new RoomEnvironment(), 0.04);
    pmrem.dispose();
    scene.environment = this._envRT.texture;
    scene.environmentIntensity = 0.9;
    this.scene = scene;

    const key = new THREE.DirectionalLight(0xffffff, 1.4);
    key.position.set(3, 6, 4);
    const rim = new THREE.DirectionalLight(0x9fc4ff, 0.6);
    rim.position.set(-5, 2, -4);
    scene.add(key, rim, new THREE.HemisphereLight(0xcfd8ff, 0x0b1020, 0.35));

    const camera = new THREE.PerspectiveCamera(30, 1, 0.05, 100);
    camera.position.set(7.4, 4.0, 5.9);
    this.camera = camera;

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.enablePan = false;
    controls.minDistance = 4;
    controls.maxDistance = 16;
    controls.maxPolarAngle = Math.PI * 0.62;
    controls.autoRotate = false;
    controls.autoRotateSpeed = 0.6;
    controls.target.set(0, -0.15, 0);
    controls.update();
    this.controls = controls;

    // --- shared materials ---------------------------------------------------
    this._profileTex = null;
    this.cutMat = new THREE.MeshStandardMaterial({
      color: 0xffffff,
      emissive: 0xffffff,
      emissiveIntensity: 0.55,
      roughness: 0.55,
      metalness: 0,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: 1,
      polygonOffsetUnits: 1,
    });
    this.boreMat = new THREE.MeshPhysicalMaterial({
      color: 0x8a8a94,
      emissive: 0xffffff,
      emissiveIntensity: 0.06,
      roughness: 0.42,
      clearcoat: 0.25,
      clearcoatRoughness: 0.35,
      side: THREE.DoubleSide,
    });
    this.outerMat = new THREE.MeshPhysicalMaterial({
      color: 0x16181d,
      roughness: 0.45,
      metalness: 0,
      clearcoat: 0.18,
      clearcoatRoughness: 0.45,
      sheen: 0.25,
      sheenRoughness: 0.6,
      sheenColor: new THREE.Color(0x30384a),
      side: THREE.DoubleSide,
    });
    this.stripeMat = new THREE.MeshPhysicalMaterial({
      color: 0x1a4fb0,
      roughness: 0.42,
      clearcoat: 0.2,
      clearcoatRoughness: 0.4,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      polygonOffsetUnits: -1,
    });
    this.waterMat = new THREE.MeshPhysicalMaterial({
      color: 0x9fb4d8,
      emissive: 0x000000,
      emissiveIntensity: 1,
      roughness: 0.06,
      metalness: 0,
      clearcoat: 1,
      clearcoatRoughness: 0.05,
      ior: 1.33,
      transparent: true,
      opacity: 0.25,
      depthWrite: false,
      side: THREE.FrontSide,
    });
    this._streakTex = makeStreakTexture();
    this.streakMat = new THREE.MeshBasicMaterial({
      map: this._streakTex,
      color: 0xdfe9ff,
      transparent: true,
      opacity: 0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    this.edgeMat = new THREE.LineBasicMaterial({ color: 0x04070d, transparent: true, opacity: 0.85 });
    this._shadowTex = makeShadowTexture();
    this.shadowMat = new THREE.MeshBasicMaterial({
      map: this._shadowTex,
      transparent: true,
      depthWrite: false,
      opacity: navy ? 1 : 0.8,
    });

    this.group = new THREE.Group();
    scene.add(this.group);

    this._clock = new THREE.Clock();
    this._tick = this._tick.bind(this);
    this._visible = true;
    this._raf = 0;

    this._ro = new ResizeObserver(() => this.resize());
    this._ro.observe(container);
    this.resize();

    // On narrow screens the stage scrolls off-screen above the narrative. Hide the
    // WebGL canvas and stop rendering while it is out of view: an off-screen WebGL
    // layer keeps the compositor busy and can stall scrolling on software GL.
    this._io = typeof IntersectionObserver !== "undefined"
      ? new IntersectionObserver((entries) => {
          const e = entries[entries.length - 1];
          this._setVisible(!!e.isIntersecting);
        })
      : null;
    if (this._io) this._io.observe(container);
    this._raf = requestAnimationFrame(this._tick);
  }

  _setVisible(on) {
    on = !!on;
    if (on === this._visible || this._disposed) return;
    this._visible = on;
    this.renderer.domElement.style.display = on ? "block" : "none";
    if (on) {
      this._clock.getDelta();
      if (!this._raf) this._raf = requestAnimationFrame(this._tick);
    } else if (this._raf) {
      cancelAnimationFrame(this._raf);
      this._raf = 0;
    }
  }

  // ---------------------------------------------------------------------------
  setGeometry({ inner_radius_cm, outer_radius_cm, r_faces } = {}) {
    const ri = Number(inner_radius_cm);
    const ro = Number(outer_radius_cm);
    if (!(ri > 0) || !(ro > ri)) throw new Error('PipeScene.setGeometry: need 0 < inner_radius_cm < outer_radius_cm');
    let faces = Array.isArray(r_faces) || ArrayBuffer.isView(r_faces) ? Array.from(r_faces, Number) : null;
    if (!faces || faces.length < 2) {
      faces = Array.from({ length: 31 }, (_, i) => ri + ((ro - ri) * i) / 30);
    }
    for (let i = 1; i < faces.length; i++) {
      if (!(faces[i] > faces[i - 1])) throw new Error('PipeScene.setGeometry: r_faces must be strictly increasing');
    }

    this._clearGroup();
    const n = faces.length - 1;
    const s = 1 / ro; // scene units: outer radius = 1 (true inner/outer ratio preserved)
    const rf = faces.map((r) => r * s);
    const Ri = ri * s;
    const Ro = 1;
    const L = LENGTH_IN_RADII;
    const x0 = -L / 2, x1 = L / 2;
    // face i lies between cells i-1 and i -> texture coordinate i/n
    const uFace = (i) => i / n;

    // (re)create the 1 x n profile texture when the cell count changes
    if (n !== this._n || !this._profileTex) {
      if (this._profileTex) this._profileTex.dispose();
      this._texData = new Uint8Array(4 * n);
      const tex = new THREE.DataTexture(this._texData, n, 1, THREE.RGBAFormat, THREE.UnsignedByteType);
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.magFilter = THREE.LinearFilter;
      tex.minFilter = THREE.LinearFilter;
      tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping;
      tex.generateMipmaps = false;
      this._profileTex = tex;
      this.cutMat.map = tex;
      this.cutMat.emissiveMap = tex;
      this.boreMat.map = tex;
      this.boreMat.emissiveMap = tex;
      this.cutMat.needsUpdate = true;
      this.boreMat.needsUpdate = true;
      this._n = n;
    }

    const thA = WEDGE_CENTER + WEDGE_WIDTH / 2; // start of kept material
    const keep = 2 * Math.PI - WEDGE_WIDTH;
    const thB = thA + keep;
    const segs = ARC_SEGMENTS;
    const th = (j) => thA + (keep * j) / segs;

    const add = (geo, mat, order = 0) => {
      const m = new THREE.Mesh(geo, mat);
      m.renderOrder = order;
      this.group.add(m);
      return m;
    };

    // Annular end faces (both ends), radial rings at the solver's cell faces.
    for (const x of [x0, x1]) {
      add(gridGeometry(n, segs, (i, j) => ({ p: P(x, rf[i], th(j)), u: uFace(i), v: 0.5 })), this.cutMat);
    }
    // Longitudinal cut faces at the two wedge planes.
    for (const t of [thA, thB]) {
      add(gridGeometry(n, 1, (i, j) => ({ p: P(j ? x1 : x0, rf[i], t), u: uFace(i), v: 0.5 })), this.cutMat);
    }
    // Bore (polymer at r = ri, coloured by the innermost cell).
    const uBore = 0.25 / n;
    add(gridGeometry(1, segs, (i, j) => ({ p: P(i ? x1 : x0, Ri, th(j)), u: uBore, v: 0.5 })), this.boreMat);
    // Outer HDPE surface.
    add(gridGeometry(1, segs, (i, j) => ({ p: P(i ? x1 : x0, Ro, th(j)), u: j / segs, v: i })), this.outerMat);
    // Blue extrusion stripe.
    add(
      gridGeometry(1, 6, (i, j) => ({
        p: P(i ? x1 : x0, Ro * 1.0015, STRIPE_CENTER - STRIPE_WIDTH / 2 + (STRIPE_WIDTH * j) / 6),
        u: j / 6,
        v: i,
      })),
      this.stripeMat,
    );

    // Water volume (full cylinder, translucent) and flow streak shell.
    const water = new THREE.CylinderGeometry(Ri * 0.992, Ri * 0.992, L * 0.999, 64, 1, false);
    water.rotateZ(-Math.PI / 2);
    add(water, this.waterMat, 2);
    const streak = new THREE.CylinderGeometry(Ri * 0.94, Ri * 0.94, L * 0.995, 48, 1, true);
    streak.rotateZ(-Math.PI / 2);
    add(streak, this.streakMat, 3);

    // Hairline edges along every cut boundary.
    const seg = [];
    const pushLine = (a, b) => seg.push(...a, ...b);
    for (const x of [x0, x1]) {
      for (const r of [Ri, Ro]) {
        for (let j = 0; j < segs; j++) pushLine(P(x, r, th(j)), P(x, r, th(j + 1)));
      }
      for (const t of [thA, thB]) pushLine(P(x, Ri, t), P(x, Ro, t));
    }
    for (const t of [thA, thB]) for (const r of [Ri, Ro]) pushLine(P(x0, r, t), P(x1, r, t));
    // faint radial scale ticks on the front end face, outer rim (every 25% of wall)
    for (const f of [0.25, 0.5, 0.75]) {
      const r = Ri + (Ro - Ri) * f;
      const t = thB;
      const d = 0.035;
      pushLine(P(x1 + 0.0005, r, t), P(x1 + 0.0005, r, t - d));
    }
    const eg = new THREE.BufferGeometry();
    eg.setAttribute('position', new THREE.Float32BufferAttribute(seg, 3));
    const edges = new THREE.LineSegments(eg, this.edgeMat);
    edges.renderOrder = 1;
    this.group.add(edges);

    // Soft contact shadow.
    const sh = new THREE.Mesh(new THREE.PlaneGeometry(L * 1.45, 3.0), this.shadowMat);
    sh.rotation.x = -Math.PI / 2;
    sh.position.y = -Ro - 0.02;
    sh.renderOrder = -1;
    this.group.add(sh);

    this._geomInfo = { ri, ro, n, faces };
    if (this._lastState) this.setState(this._lastState);
  }

  // ---------------------------------------------------------------------------
  setState(state = {}) {
    this._lastState = state;
    if (!this._profileTex) return;
    const n = this._n;
    const Cp = state.Cp || [];
    const K = Number.isFinite(state.K) && state.K > 0 ? state.K : 1;
    const decades = Number.isFinite(state.decades) && state.decades > 0 ? state.decades : 3;
    let scaleMax = Number(state.scaleMax);
    if (!(scaleMax > 0)) {
      scaleMax = 0;
      for (let i = 0; i < Cp.length; i++) if (Cp[i] > scaleMax) scaleMax = Cp[i];
      if (!(scaleMax > 0)) scaleMax = 1;
    }

    const d = this._texData;
    for (let i = 0; i < n; i++) {
      const c = contaminationColor(logT(Number(Cp[i]), scaleMax, decades));
      d[4 * i] = Math.round(c[0] * 255);
      d[4 * i + 1] = Math.round(c[1] * 255);
      d[4 * i + 2] = Math.round(c[2] * 255);
      d[4 * i + 3] = 255;
    }
    this._profileTex.needsUpdate = true;

    // Water coloured by its polymer-equivalent concentration K*Cw.
    const Cw = Number(state.Cw);
    const tw = logT(Cw * K, scaleMax, decades);
    const wc = contaminationColor(tw);
    const clean = [0.62, 0.71, 0.85]; // clear-water tint when t = 0
    const mix = Math.min(1, tw * 1.6);
    this.waterMat.color.setRGB(
      clean[0] + (wc[0] - clean[0]) * mix,
      clean[1] + (wc[1] - clean[1]) * mix,
      clean[2] + (wc[2] - clean[2]) * mix,
      THREE.SRGBColorSpace,
    );
    this.waterMat.emissive.setRGB(wc[0], wc[1], wc[2], THREE.SRGBColorSpace).multiplyScalar(0.55 * tw);
    this.waterMat.opacity = 0.2 + 0.5 * tw;

    const phase = state.phase || 'start';
    this._phase = phase;
    if (phase === 'flush') {
      this._flowTarget = 1.6;
      this._streakTarget = 0.55;
    } else if (phase === 'flow') {
      this._flowTarget = 0.55;
      this._streakTarget = 0.35;
    } else if (phase === 'fill') {
      this._flowTarget = 0.3;
      this._streakTarget = 0.2;
    } else {
      this._flowTarget = 0;
      this._streakTarget = 0;
    }
  }

  setAutoRotate(on) {
    this.controls.autoRotate = !!on;
  }

  resize() {
    if (this._disposed) return;
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    // keep the whole segment framed on narrow containers
    this.camera.fov = w / h < 1 ? 30 / Math.max(0.55, w / h) : 30;
    this.camera.updateProjectionMatrix();
  }

  _tick() {
    this._raf = 0;
    if (this._disposed || !this._visible) return;
    this._raf = requestAnimationFrame(this._tick);
    // Easing uses wall-clock time (robust to throttled frames); motion uses a clamped step.
    const dtReal = Math.min(1, this._clock.getDelta());
    const dt = Math.min(0.1, dtReal);
    const k = 1 - Math.exp(-dtReal * 4);
    this._flowSpeed += (this._flowTarget - this._flowSpeed) * k;
    this._streakOpacity += (this._streakTarget - this._streakOpacity) * k;
    this.streakMat.opacity = this._streakOpacity;
    // Cylinder v runs along the axis after rotation; scroll in v to move water along x.
    this._streakTex.offset.y -= this._flowSpeed * dt * 0.5;
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }

  _clearGroup() {
    for (const obj of [...this.group.children]) {
      this.group.remove(obj);
      obj.geometry?.dispose();
    }
  }

  dispose() {
    if (this._disposed) return;
    this._disposed = true;
    cancelAnimationFrame(this._raf);
    this._raf = 0;
    this._io?.disconnect();
    this._ro.disconnect();
    this.controls.dispose();
    this._clearGroup();
    for (const m of [this.cutMat, this.boreMat, this.outerMat, this.stripeMat, this.waterMat, this.streakMat, this.edgeMat, this.shadowMat]) m.dispose();
    this._profileTex?.dispose();
    this._streakTex.dispose();
    this._shadowTex.dispose();
    this._envRT.dispose();
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
}
