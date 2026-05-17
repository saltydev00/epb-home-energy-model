"""Run the reaction-diffusion sim headless and bake a self-contained 3D web viewer."""
import base64
import json
import numpy as np

size = 200
np.random.seed(0)
U = np.random.rand(size, size) * 0.1
U[size // 2 - 5:size // 2 + 5, size // 2 - 5:size // 2 + 5] = 1.0

a = 0.2
b = 0.03


def laplacian(U):
    return (
        np.roll(U, 1, axis=0)
        + np.roll(U, -1, axis=0)
        + np.roll(U, 1, axis=1)
        + np.roll(U, -1, axis=1)
        - 4 * U
    )


def step(U):
    U = U + a * laplacian(U) + b * U * (1 - U)
    return np.clip(U, 0, 1)


# Capture: downsample 200x200 -> 80x80, every 3rd step, 120 frames.
GRID = 80
STRIDE = 200 // GRID  # 2 -> wait, 200/80 = 2.5. Use slicing.
N_FRAMES = 120
SUB = 3  # simulation substeps between captured frames

# Use block-mean downsampling for nicer surfaces.
def downsample(arr, target):
    h, w = arr.shape
    fh, fw = h // target, w // target
    arr = arr[: fh * target, : fw * target]
    return arr.reshape(target, fh, target, fw).mean(axis=(1, 3))


frames = []
for f in range(N_FRAMES):
    for _ in range(SUB):
        U = step(U)
    ds = downsample(U, GRID)
    frames.append(ds)

stack = np.stack(frames)  # (N_FRAMES, GRID, GRID)
print(f"Captured {stack.shape} field range [{stack.min():.3f}, {stack.max():.3f}]")

# Quantize 0..1 -> uint8 to keep the payload small.
quant = np.clip(stack * 255.0, 0, 255).astype(np.uint8)
payload_b64 = base64.b64encode(quant.tobytes()).decode("ascii")

meta = {"frames": N_FRAMES, "grid": GRID}

html = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Reaction-Diffusion 3D Viewer</title>
<style>
  html, body { margin: 0; height: 100%; background: #0a0a14; color: #eaeaf2;
               font: 13px/1.4 system-ui, sans-serif; overflow: hidden; }
  #app { position: fixed; inset: 0; }
  #hud  { position: fixed; top: 12px; left: 12px; padding: 10px 12px;
          background: rgba(20,20,32,0.7); border: 1px solid #2a2a44;
          border-radius: 8px; backdrop-filter: blur(6px); user-select: none; }
  #hud b { color: #a8b6ff; }
  #hud label { display: block; margin-top: 6px; }
  input[type=range] { width: 200px; vertical-align: middle; }
  button { background: #2a2a44; color: #eaeaf2; border: 1px solid #3a3a60;
           border-radius: 4px; padding: 3px 9px; cursor: pointer; }
  button:hover { background: #3a3a60; }
</style>
</head>
<body>
<div id="app"></div>
<div id="hud">
  <div><b>Reaction-Diffusion</b> &mdash; height = field value</div>
  <label>Frame <span id="fnum">0</span> / __NFRAMES__
    <br><input id="frame" type="range" min="0" max="__NFRAMESM1__" step="1" value="0">
  </label>
  <label>Speed
    <br><input id="speed" type="range" min="0" max="60" step="1" value="20">
    <span id="spnum">20</span> fps
  </label>
  <label><button id="play">Pause</button>
    &nbsp; drag = orbit &nbsp; scroll = zoom</label>
</div>

<script type="importmap">
{ "imports": {
    "three": "https://unpkg.com/three@0.160.0/build/three.module.js",
    "three/addons/": "https://unpkg.com/three@0.160.0/examples/jsm/"
} }
</script>

<script type="module">
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const META = __META__;
const B64  = "__PAYLOAD__";

// Decode payload: META.frames * META.grid^2 uint8 bytes, row-major (frame, row, col).
const raw = Uint8Array.from(atob(B64), c => c.charCodeAt(0));
const N = META.frames, G = META.grid;

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(devicePixelRatio);
renderer.setSize(innerWidth, innerHeight);
document.getElementById('app').appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0a0a14);
scene.fog = new THREE.Fog(0x0a0a14, 80, 220);

const cam = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 1000);
cam.position.set(70, 55, 70);
const controls = new OrbitControls(cam, renderer.domElement);
controls.target.set(0, 8, 0);
controls.enableDamping = true;

scene.add(new THREE.AmbientLight(0xffffff, 0.35));
const key = new THREE.DirectionalLight(0xb8c4ff, 1.2);
key.position.set(40, 60, 25);
scene.add(key);
const rim = new THREE.DirectionalLight(0xff8866, 0.45);
rim.position.set(-50, 20, -30);
scene.add(rim);

// Surface: PlaneGeometry with G x G vertices. We'll displace Z and recolor every frame.
const SIZE = 80, H_SCALE = 22;
const geom = new THREE.PlaneGeometry(SIZE, SIZE, G - 1, G - 1);
geom.rotateX(-Math.PI / 2);
const colors = new Float32Array(geom.attributes.position.count * 3);
geom.setAttribute('color', new THREE.BufferAttribute(colors, 3));

const mat = new THREE.MeshStandardMaterial({
  vertexColors: true, metalness: 0.15, roughness: 0.55, flatShading: false,
});
const mesh = new THREE.Mesh(geom, mat);
scene.add(mesh);

// Subtle ground for depth.
const ground = new THREE.Mesh(
  new THREE.PlaneGeometry(400, 400),
  new THREE.MeshStandardMaterial({ color: 0x141428, roughness: 1 })
);
ground.rotation.x = -Math.PI / 2;
ground.position.y = -2;
scene.add(ground);

// Viridis-ish palette: lerp through dark purple -> teal -> yellow.
function colorize(v, out, i) {
  // v in [0,1]; piecewise lerp.
  let r, g, b;
  if (v < 0.5) {
    const t = v * 2;
    r = 0.27 * (1 - t) + 0.13 * t;
    g = 0.00 * (1 - t) + 0.57 * t;
    b = 0.33 * (1 - t) + 0.55 * t;
  } else {
    const t = (v - 0.5) * 2;
    r = 0.13 * (1 - t) + 0.99 * t;
    g = 0.57 * (1 - t) + 0.91 * t;
    b = 0.55 * (1 - t) + 0.14 * t;
  }
  out[i] = r; out[i + 1] = g; out[i + 2] = b;
}

const pos = geom.attributes.position;
function setFrame(f) {
  const base = f * G * G;
  for (let r = 0; r < G; r++) {
    for (let c = 0; c < G; c++) {
      const v = raw[base + r * G + c] / 255;
      const vi = r * G + c;
      pos.array[vi * 3 + 1] = v * H_SCALE; // y is up after rotateX
      colorize(v, colors, vi * 3);
    }
  }
  pos.needsUpdate = true;
  geom.attributes.color.needsUpdate = true;
  geom.computeVertexNormals();
}

// Playback.
let frame = 0, playing = true, fps = 20, last = performance.now(), acc = 0;
const slider = document.getElementById('frame');
const fnum = document.getElementById('fnum');
const speed = document.getElementById('speed');
const spnum = document.getElementById('spnum');
const playBtn = document.getElementById('play');

slider.addEventListener('input', () => { frame = +slider.value; playing = false; playBtn.textContent = 'Play'; });
speed.addEventListener('input', () => { fps = +speed.value; spnum.textContent = fps; });
playBtn.addEventListener('click', () => { playing = !playing; playBtn.textContent = playing ? 'Pause' : 'Play'; });

addEventListener('resize', () => {
  cam.aspect = innerWidth / innerHeight;
  cam.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

setFrame(0);

function loop(t) {
  const dt = (t - last) / 1000; last = t;
  if (playing && fps > 0) {
    acc += dt * fps;
    while (acc >= 1) {
      frame = (frame + 1) % N;
      acc -= 1;
    }
    slider.value = frame;
  }
  fnum.textContent = frame;
  setFrame(frame);
  controls.update();
  renderer.render(scene, cam);
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
</script>
</body>
</html>
"""

html = (
    html.replace("__META__", json.dumps(meta))
    .replace("__PAYLOAD__", payload_b64)
    .replace("__NFRAMES__", str(N_FRAMES))
    .replace("__NFRAMESM1__", str(N_FRAMES - 1))
)

out = "reaction_diffusion_viewer.html"
with open(out, "w") as fh:
    fh.write(html)
print(f"Wrote {out} ({len(html)/1024:.1f} KB)")
