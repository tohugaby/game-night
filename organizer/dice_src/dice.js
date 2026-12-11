// Dés 3D qui roulent pendant la préparation de la soirée (Three.js pour l'image, cannon-es pour la physique).
// Fichier source : le site sert la version compilée organizer/static/organizer/dice.bundle.js
// (voir organizer/dice_src/README.md pour la reconstruire après une modification).
//
// Deux usages, appelés par pending.js via window.SoireeDice.mount(élément, mode) :
// - "tray" : un plateau de jeu où six dés (d4, d6, d8, d10, d12, d20) sont lancés au hasard, roulent,
//   s'arrêtent, puis sont relancés, tant que la soirée est en préparation ;
// - "mini" : un petit d20 qui tourne sur lui-même dans la pastille de l'en-tête ;
// - "logo" : le dé du logo, à côté du titre, qui tourne lentement dans des directions changeantes.
// L'animation s'arrête et libère la carte graphique dès que l'élément quitte la page (résultat arrivé).
// Préférence système « réduire les animations » : dés posés, image fixe.
import {
  ACESFilmicToneMapping, AmbientLight, BufferGeometry, CanvasTexture, DirectionalLight, Float32BufferAttribute,
  HemisphereLight, Mesh, MeshPhysicalMaterial, PCFShadowMap, PerspectiveCamera, Plane, PMREMGenerator,
  PlaneGeometry, Quaternion, Raycaster, SRGBColorSpace, Scene, ShadowMaterial, Vector2, Vector3, WebGLRenderer,
} from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import * as CANNON from "cannon-es";
import { addScenery } from "./scenery.js";

const PHI = (1 + Math.sqrt(5)) / 2;
const REDUCED_MOTION = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
// Mode sombre du système : décor et figurines « dark fantasy » (thème jdr).
const DARK = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;

// ---------- Formes des dés ----------
// Sommets bruts de chaque solide ; les faces sont retrouvées automatiquement (enveloppe convexe).
function d10Vertices() {
  // Trapézoèdre pentagonal : deux pôles et dix sommets en couronne, alternativement un peu au-dessus et
  // au-dessous ; cette hauteur rend chaque face (cerf-volant à 4 sommets) parfaitement plane.
  const c36 = Math.cos(Math.PI / 5);
  const ring = (1 - c36) / (1 + c36);
  const pts = [[0, 1, 0], [0, -1, 0]];
  for (let i = 0; i < 10; i++) {
    const a = (i * Math.PI) / 5;
    pts.push([Math.cos(a), i % 2 ? -ring : ring, Math.sin(a)]);
  }
  return pts;
}
const SOLIDS = {
  d4: { sides: 4, radius: 1.3, vertices: [[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]] },
  d6: { sides: 6, radius: 1.0, vertices: [-1, 1].flatMap((x) => [-1, 1].flatMap((y) => [-1, 1].map((z) => [x, y, z]))) },
  d8: { sides: 8, radius: 1.1, vertices: [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]] },
  d10: { sides: 10, radius: 1.1, vertices: d10Vertices() },
  d12: {
    sides: 12, radius: 1.1,
    vertices: [
      ...[-1, 1].flatMap((x) => [-1, 1].flatMap((y) => [-1, 1].map((z) => [x, y, z]))),
      ...[-1, 1].flatMap((a) => [-1, 1].flatMap((b) => [[0, a / PHI, b * PHI], [a / PHI, b * PHI, 0], [a * PHI, 0, b / PHI]])),
    ],
  },
  d20: {
    sides: 20, radius: 1.15,
    vertices: [-1, 1].flatMap((a) => [-1, 1].flatMap((b) => [[0, a, b * PHI], [a, b * PHI, 0], [b * PHI, 0, a]])),
  },
};

// Faces d'un polyèdre convexe : chaque plan qui laisse tous les sommets du même côté est une face.
// Les sommets de chaque face sont rangés dans le sens direct vu de l'extérieur (attendu par cannon-es).
function hullFaces(points) {
  const eps = 1e-6, faces = [], seen = new Set();
  for (let i = 0; i < points.length; i++) for (let j = i + 1; j < points.length; j++) for (let k = j + 1; k < points.length; k++) {
    const n = new Vector3().subVectors(points[j], points[i]).cross(new Vector3().subVectors(points[k], points[i]));
    if (n.lengthSq() < eps) continue;
    n.normalize();
    let d = n.dot(points[i]), pos = 0, neg = 0;
    const on = [];
    points.forEach((p, idx) => { const s = n.dot(p) - d; if (s > eps) pos++; else if (s < -eps) neg++; else on.push(idx); });
    if (pos && neg) continue;
    if (pos) { n.negate(); d = -d; }
    const key = on.join(",");
    if (seen.has(key)) continue;
    seen.add(key);
    const center = on.reduce((acc, idx) => acc.add(points[idx]), new Vector3()).divideScalar(on.length);
    const u = new Vector3().subVectors(points[on[0]], center).normalize();
    const v = new Vector3().crossVectors(n, u);
    const angle = (idx) => { const w = new Vector3().subVectors(points[idx], center); return Math.atan2(w.dot(v), w.dot(u)); };
    on.sort((a, b) => angle(a) - angle(b));
    faces.push({ indices: on, normal: n, center });
  }
  return faces;
}

// Numéros des faces : les faces opposées font N+1 comme sur de vrais dés (sauf le d4).
function numberFaces(faces, sides) {
  const values = new Array(faces.length).fill(0);
  let next = 1;
  faces.forEach((face, i) => {
    if (values[i]) return;
    values[i] = next++;
    const opp = faces.findIndex((f, j) => !values[j] && f.normal.dot(face.normal) < -0.999);
    if (opp >= 0) values[opp] = sides + 1 - values[i];
  });
  return values;
}

// ---------- Couleurs selon le thème du site ----------
const PALETTES = {
  jdr: {
    d4: ["#1d6b4c", "#e9c46a"], d6: ["#eadfc6", "#6b1a10"], d8: ["#1f3f7a", "#e9c46a"],
    d10: ["#26201c", "#d9b25a"], d12: ["#5c2a7c", "#f3e6c6"], d20: ["#8c1c13", "#f0cf7a"],
  },
  ludique: {
    d4: ["#3bceac", "#ffffff"], d6: ["#ffffff", "#5b3df5"], d8: ["#5b8cff", "#ffffff"],
    d10: ["#ffd23f", "#3a2a7a"], d12: ["#a06cff", "#ffffff"], d20: ["#ff5d73", "#ffffff"],
  },
};

// ---------- Fabrication d'un dé (image + forme physique) ----------
const CELL = 128;  // taille en pixels d'une face dans la texture

function shade(hex, amount) {
  // Éclaircit (amount > 0) ou assombrit (amount < 0) une couleur #rrggbb.
  const n = parseInt(hex.slice(1), 16);
  const mix = (c) => Math.round(amount > 0 ? c + (255 - c) * amount : c * (1 + amount));
  return "rgb(" + [mix(n >> 16), mix((n >> 8) & 255), mix(n & 255)].join(",") + ")";
}

function buildDie(type, palette, scale) {
  const solid = SOLIDS[type];
  const raw = solid.vertices.map((p) => new Vector3(...p));
  const maxLen = Math.max(...raw.map((p) => p.length()));
  const points = raw.map((p) => p.multiplyScalar((solid.radius * scale) / maxLen));
  const faces = hullFaces(points);
  const values = numberFaces(faces, solid.sides);
  const [body, ink] = palette[type];

  // Une seule texture par dé : une case par face.
  const cols = Math.ceil(Math.sqrt(faces.length));
  const rows = Math.ceil(faces.length / cols);
  const canvas = document.createElement("canvas");
  canvas.width = cols * CELL; canvas.height = rows * CELL;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = body;
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  const pos = [], nor = [], uv = [];
  faces.forEach((face, f) => {
    const cx = (f % cols) * CELL, cy = Math.floor(f / cols) * CELL;
    // Coordonnées 2D des sommets dans le plan de la face, centrées et mises à l'échelle de la case.
    const u = new Vector3().subVectors(points[face.indices[0]], face.center).normalize();
    const v = new Vector3().crossVectors(face.normal, u);
    const local = face.indices.map((idx) => { const w = new Vector3().subVectors(points[idx], face.center); return new Vector2(w.dot(u), w.dot(v)); });
    const r = Math.max(...local.map((p) => p.length()));
    // Rotation au hasard du numéro dans la face, comme sur un vrai dé.
    const rot = type === "d4" ? 0 : Math.random() * Math.PI * 2;
    const px = local.map((p) => {
      const x = p.x * Math.cos(rot) - p.y * Math.sin(rot), y = p.x * Math.sin(rot) + p.y * Math.cos(rot);
      return new Vector2(cx + CELL / 2 + (x / r) * CELL * 0.47, cy + CELL / 2 - (y / r) * CELL * 0.47);
    });
    drawFace(ctx, type, px, cx, cy, body, ink, values[f], face, faces, values, points);
    // Triangles en éventail depuis le premier sommet ; normale plate par face.
    for (let t = 1; t < face.indices.length - 1; t++) {
      [0, t, t + 1].forEach((k) => {
        const p = points[face.indices[k]];
        pos.push(p.x, p.y, p.z);
        nor.push(face.normal.x, face.normal.y, face.normal.z);
        uv.push(px[k].x / canvas.width, 1 - px[k].y / canvas.height);
      });
    }
  });

  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(pos, 3));
  geometry.setAttribute("normal", new Float32BufferAttribute(nor, 3));
  geometry.setAttribute("uv", new Float32BufferAttribute(uv, 2));
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  texture.anisotropy = 4;
  const material = new MeshPhysicalMaterial({
    map: texture, roughness: 0.32, metalness: 0, clearcoat: 0.8, clearcoatRoughness: 0.18,
  });
  const mesh = new Mesh(geometry, material);
  mesh.castShadow = true;
  mesh.receiveShadow = true;

  const shape = new CANNON.ConvexPolyhedron({
    vertices: points.map((p) => new CANNON.Vec3(p.x, p.y, p.z)),
    faces: faces.map((f) => f.indices),
  });
  return { mesh, shape, faces, type };
}

// Dessine une face : biseau clair/foncé sur le bord, puis le numéro (trois chiffres aux coins pour le d4).
function drawFace(ctx, type, px, cx, cy, body, ink, value, face, faces, values, points) {
  const outline = () => { ctx.beginPath(); px.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y))); ctx.closePath(); };
  const mid = px.reduce((a, p) => a.add(p), new Vector2()).divideScalar(px.length);
  ctx.save();
  outline();
  const grad = ctx.createRadialGradient(mid.x, mid.y - CELL * 0.1, 2, mid.x, mid.y, CELL * 0.6);
  grad.addColorStop(0, shade(body, 0.12)); grad.addColorStop(1, shade(body, -0.12));
  ctx.fillStyle = grad; ctx.fill();
  ctx.lineJoin = "round";
  ctx.lineWidth = CELL * 0.07; ctx.strokeStyle = shade(body, -0.35); ctx.stroke();  // arête sombre
  ctx.lineWidth = CELL * 0.025; ctx.strokeStyle = shade(body, 0.35); ctx.stroke();  // reflet sur l'arête
  ctx.restore();

  ctx.fillStyle = ink;
  ctx.shadowColor = "rgba(0,0,0,.45)"; ctx.shadowBlur = 2; ctx.shadowOffsetY = 1;
  if (type === "d4") {
    // d4 : un chiffre près de chaque coin ; on lit celui du sommet qui pointe vers le haut.
    face.indices.forEach((idx, k) => {
      const vertexValue = (idx % 4) + 1;
      const corner = px[k];
      const dir = new Vector2().subVectors(corner, mid);
      const at = new Vector2().copy(mid).addScaledVector(dir, 0.55);
      ctx.save();
      ctx.translate(at.x, at.y);
      ctx.rotate(Math.atan2(dir.x, -dir.y));
      ctx.font = `700 ${CELL * 0.22}px Georgia, serif`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(String(vertexValue), 0, 0);
      ctx.restore();
    });
  } else {
    const label = type === "d10" ? String(value % 10) : String(value);
    const size = { d6: 0.46, d8: 0.36, d10: 0.34, d12: 0.34, d20: 0.3 }[type] * CELL;
    // Le numéro est tourné vers un sommet de la face (sens de lecture variable, comme sur un vrai dé).
    const toCorner = new Vector2().subVectors(px[0], mid);
    ctx.save();
    ctx.translate(mid.x, mid.y);
    ctx.rotate(Math.atan2(toCorner.x, -toCorner.y));
    // Triangles (d8, d20) : on descend un peu le chiffre vers la base, là où il y a de la place.
    if (type === "d8" || type === "d20") ctx.translate(0, size * 0.12);
    if (type === "d10") ctx.translate(0, -size * 0.1);
    ctx.font = `700 ${size}px Georgia, "Times New Roman", serif`;
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(label, 0, 0);
    // 6 et 9 soulignés pour les distinguer, comme sur les vrais dés.
    if (label === "6" || label === "9") ctx.fillRect(-size * 0.22, size * 0.42, size * 0.44, size * 0.07);
    ctx.restore();
  }
  ctx.shadowColor = "transparent";
}

// ---------- Plateau : six dés lancés au hasard ----------
const TYPES = ["d4", "d6", "d8", "d10", "d12", "d20"];

function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return !!(window.WebGLRenderingContext && (c.getContext("webgl2") || c.getContext("webgl")));
  } catch (e) { return false; }
}

function makeRenderer(width, height, shadows) {
  const renderer = new WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(width, height, false);
  renderer.toneMapping = ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = shadows;
  renderer.shadowMap.type = PCFShadowMap;
  return renderer;
}

function environment(renderer, scene) {
  // Reflets doux d'une pièce éclairée : c'est ce qui donne l'aspect « résine vernie » des dés.
  const pmrem = new PMREMGenerator(renderer);
  const env = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = env;
  scene.environmentIntensity = 0.75;
  pmrem.dispose();
  return env;
}

function disposeAll(scene, renderer, extra) {
  scene.traverse((obj) => {
    if (obj.geometry) obj.geometry.dispose();
    if (obj.material) { if (obj.material.map) obj.material.map.dispose(); obj.material.dispose(); }
  });
  (extra || []).forEach((x) => x && x.dispose && x.dispose());
  renderer.dispose();
  renderer.forceContextLoss();
  renderer.domElement.remove();
}

function mountTray(container) {
  const theme = document.body.classList.contains("theme-ludique") ? "ludique" : "jdr";
  const palette = PALETTES[theme];
  const width = () => Math.max(container.clientWidth, 200);
  const height = () => Math.max(container.clientHeight, 160);

  const renderer = makeRenderer(width(), height(), true);
  container.append(renderer.domElement);
  const scene = new Scene();
  const env = environment(renderer, scene);
  const night = DARK && theme === "jdr";  // dark fantasy : lumière de lune froide et pénombre
  scene.add(new HemisphereLight(night ? 0x8899cc : 0xfff4e0, 0x1a1410, night ? 0.35 : 0.5));
  scene.add(new AmbientLight(0xffffff, night ? 0.05 : 0.15));
  const sun = new DirectionalLight(night ? 0xaabbff : 0xfff1d6, night ? 1.3 : 2.2);
  sun.position.set(-6, 16, 5);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  sun.shadow.camera.left = -14; sun.shadow.camera.right = 14; sun.shadow.camera.top = 10; sun.shadow.camera.bottom = -10;
  sun.shadow.radius = 4;
  sun.shadow.bias = -0.0008;
  scene.add(sun);
  // Thème ludique : sol invisible qui ne garde que les ombres (le tapis est dessiné en CSS).
  // Thème jdr : plateau de donjon et figurines (scenery.js), ajoutés après la création du monde physique.
  if (theme !== "jdr") {
    const floor = new Mesh(new PlaneGeometry(80, 80), new ShadowMaterial({ opacity: 0.25 }));
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);
  }

  const camera = new PerspectiveCamera(32, width() / height(), 0.5, 200);
  const viewDir = new Vector3(0, 1, 0.75).normalize();  // caméra au-dessus du plateau, légèrement inclinée

  // Monde physique : gravité forte pour un roulé nerveux, rebonds sur le tapis et les bords.
  const world = new CANNON.World({ gravity: new CANNON.Vec3(0, -45, 0), allowSleep: true });
  world.broadphase = new CANNON.NaiveBroadphase();
  world.solver.iterations = 12;
  const diceMat = new CANNON.Material("dice"), floorMat = new CANNON.Material("floor"), wallMat = new CANNON.Material("wall");
  world.addContactMaterial(new CANNON.ContactMaterial(diceMat, floorMat, { friction: 0.25, restitution: 0.35 }));
  world.addContactMaterial(new CANNON.ContactMaterial(diceMat, wallMat, { friction: 0.05, restitution: 0.6 }));
  world.addContactMaterial(new CANNON.ContactMaterial(diceMat, diceMat, { friction: 0.1, restitution: 0.45 }));
  const plane = (mat, pos, axis, angle) => {
    const b = new CANNON.Body({ mass: 0, material: mat, shape: new CANNON.Plane() });
    b.position.set(...pos);
    b.quaternion.setFromAxisAngle(new CANNON.Vec3(...axis), angle);
    world.addBody(b);
    return b;
  };
  plane(floorMat, [0, 0, 0], [1, 0, 0], -Math.PI / 2);
  const walls = {
    left: plane(wallMat, [0, 0, 0], [0, 1, 0], Math.PI / 2),
    right: plane(wallMat, [0, 0, 0], [0, 1, 0], -Math.PI / 2),
    back: plane(wallMat, [0, 0, 0], [0, 1, 0], 0),
    front: plane(wallMat, [0, 0, 0], [0, 1, 0], Math.PI),
    top: plane(wallMat, [0, 6.5, 0], [1, 0, 0], Math.PI / 2),
  };

  const scenery = theme === "jdr" ? addScenery(scene, world, wallMat, { dark: DARK }) : null;

  // Cadrage : on recule la caméra pour voir au moins 13 × 11 unités de tapis, puis on place les bords
  // exactement sur les limites de l'image (les dés rebondissent sur le cadre visible).
  let bounds = { x: 6, zBack: -4, zFront: 4 };
  const raycaster = new Raycaster(), ground = new Plane(new Vector3(0, 1, 0), 0), hit = new Vector3();
  function frame() {
    const w = width(), h = height();
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    const extent = () => {
      camera.updateMatrixWorld(); camera.updateProjectionMatrix();
      const at = (x, y) => { raycaster.setFromCamera(new Vector2(x, y), camera); return raycaster.ray.intersectPlane(ground, hit) ? hit.clone() : new Vector3(); };
      const nearLeft = at(-1, -1), farLeft = at(-1, 1);
      return { x: Math.abs(nearLeft.x), zBack: farLeft.z, zFront: nearLeft.z };
    };
    camera.position.copy(viewDir).multiplyScalar(10); camera.lookAt(0, 0, 0);
    const e = extent();
    const need = Math.max(13 / (2 * e.x), (scenery ? 15 : 11) / (e.zFront - e.zBack));
    camera.position.copy(viewDir).multiplyScalar(10 * need); camera.lookAt(0, 0, 0);
    const f = extent();
    const m = 1.1;  // marge : un dé ne doit pas déborder de l'image
    // Thème jdr : une bande au fond est réservée au décor (château, montagnes), les dés n'y vont pas.
    bounds = { x: f.x - m, zBack: f.zBack + m * 2.4 + (scenery ? 3.6 : 0), zFront: f.zFront - m };
    if (scenery) bounds.sceneryZ = f.zBack + 2.9;
    walls.left.position.set(-bounds.x, 0, 0);
    walls.right.position.set(bounds.x, 0, 0);
    walls.back.position.set(0, 0, bounds.zBack);
    walls.front.position.set(0, 0, bounds.zFront);
    if (scenery) scenery.place(bounds);
  }
  frame();

  const scale = 1.2;
  const dice = TYPES.map((type) => {
    const d = buildDie(type, palette, scale);
    const body = new CANNON.Body({ mass: 1, material: diceMat, shape: d.shape, allowSleep: true, sleepSpeedLimit: 0.25, sleepTimeLimit: 0.4,
      linearDamping: 0.12, angularDamping: 0.12 });
    world.addBody(body);
    scene.add(d.mesh);
    return Object.assign(d, { body });
  });

  // Lancer : les dés partent d'un bord pris au hasard, avec vitesse et effet aléatoires.
  function throwDice() {
    const fromLeft = Math.random() < 0.5;
    const order = dice.slice().sort(() => Math.random() - 0.5);
    const zSpan = bounds.zFront - bounds.zBack, zMid = (bounds.zFront + bounds.zBack) / 2;
    const row = Math.min(2.8, zSpan / 3);
    order.forEach((d, i) => {
      const b = d.body;
      // Départ sur une colonne au bord du plateau, en 2 étages de 3 (pas de chevauchement), hauteurs variées.
      b.position.set((fromLeft ? -1 : 1) * (bounds.x - 1.4), 2.4 + (i % 2) * 2.2 + Math.random() * 0.3,
        zMid + (Math.floor(i / 2) - 1) * row);
      b.quaternion.setFromEuler(Math.random() * 6.3, Math.random() * 6.3, Math.random() * 6.3);
      const speed = 14 + Math.random() * 10;
      b.velocity.set((fromLeft ? 1 : -1) * speed, -2 + Math.random() * 4, (Math.random() - 0.25) * 12);  // plutôt vers l'avant du tapis
      b.angularVelocity.set((Math.random() - 0.5) * 30, (Math.random() - 0.5) * 30, (Math.random() - 0.5) * 30);
      b.wakeUp();
    });
  }

  // Image fixe (réduire les animations) : chaque dé posé sur une face au hasard, rangés sur le tapis.
  function restPose() {
    dice.forEach((d, i) => {
      const face = d.faces[Math.floor(Math.random() * d.faces.length)];
      const q = new Quaternion().setFromUnitVectors(face.normal.clone().negate(), new Vector3(0, -1, 0));
      q.premultiply(new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), Math.random() * 6.3));
      d.mesh.quaternion.copy(q);
      d.mesh.position.set(-bounds.x + (2 * bounds.x * (i + 0.5)) / dice.length, 0, (bounds.zBack + bounds.zFront) / 2 + (i % 2 ? 1 : -1) * 0.8);
      d.mesh.updateMatrixWorld();
      // Pose le dé sur le tapis : on remonte du point le plus bas.
      let minY = Infinity;
      const p = d.mesh.geometry.attributes.position, v = new Vector3();
      for (let k = 0; k < p.count; k++) { v.fromBufferAttribute(p, k).applyQuaternion(q); minY = Math.min(minY, v.y); }
      d.mesh.position.y = -minY;
    });
    renderer.render(scene, camera);
  }

  let acc = 0, stopped = false, visible = true, last = performance.now(), restSince = null, throwAt = performance.now();
  const ro = new ResizeObserver(() => { frame(); if (REDUCED_MOTION) restPose(); });
  ro.observe(container);
  const io = new IntersectionObserver((entries) => { visible = entries[0].isIntersecting; });
  io.observe(container);

  function stop() {
    if (stopped) return;
    stopped = true;
    ro.disconnect(); io.disconnect();
    disposeAll(scene, renderer, [env]);
  }

  if (REDUCED_MOTION) {
    restPose();
    const check = setInterval(() => { if (!container.isConnected) { clearInterval(check); stop(); } }, 1000);
    return stop;
  }

  throwDice();
  function loop(now) {
    if (stopped) return;
    if (!container.isConnected) { stop(); return; }  // résultat arrivé : la zone a été remplacée
    requestAnimationFrame(loop);
    const dt = Math.min(Math.max((now - last) / 1000, 0), 1 / 30);  // horloge rAF parfois en retard au 1er tour
    last = now;
    if (!visible) return;
    // Pas fixes de 1/120 s, sans limite de temps de calcul : même vitesse de roulé sur un téléphone lent.
    acc += dt;
    for (let n = 0; acc >= 1 / 120 && n < 5; n++) { world.step(1 / 120); acc -= 1 / 120; }
    acc = Math.min(acc, 1 / 120);
    dice.forEach((d) => { d.mesh.position.copy(d.body.position); d.mesh.quaternion.copy(d.body.quaternion); });
    // Relance quand tous les dés sont arrêtés (petite pause pour admirer), ou au bout de 7 s.
    const resting = dice.every((d) => d.body.sleepState === CANNON.Body.SLEEPING || d.body.velocity.lengthSquared() < 0.02);
    if (resting && restSince === null) restSince = now;
    if (!resting) restSince = null;
    if ((restSince !== null && now - restSince > 1400) || now - throwAt > 7000) {
      throwDice(); throwAt = now; restSince = null;
    }
    renderer.render(scene, camera);
  }
  requestAnimationFrame(loop);
  return stop;
}

// ---------- Dé seul qui tourne : pastille d'en-tête (« mini ») et logo du site (« logo ») ----------
const LOGO_PALETTES = { jdr: { d20: ["#c9a14a", "#2b1a0c"] }, ludique: { d6: ["#ff5d73", "#ffffff"] } };

function mountSpinner(container, mode) {
  const theme = document.body.classList.contains("theme-ludique") ? "ludique" : "jdr";
  const logo = mode === "logo";
  const type = logo && theme === "ludique" ? "d6" : "d20";
  const size = Math.max(container.clientWidth, container.clientHeight, 20);
  const renderer = makeRenderer(size, size, false);
  container.replaceChildren(renderer.domElement);
  const scene = new Scene();
  const env = environment(renderer, scene);
  const light = new DirectionalLight(0xffffff, 2);
  light.position.set(2, 3, 4);
  scene.add(light, new AmbientLight(0xffffff, 0.4));
  const die = buildDie(type, logo ? LOGO_PALETTES[theme] : PALETTES[theme], 1);
  if (logo) die.mesh.material.metalness = 0.35;  // logo doré, un peu métallique
  scene.add(die.mesh);
  const camera = new PerspectiveCamera(30, 1, 0.1, 20);
  camera.position.set(0, 0, type === "d6" ? 4.6 : 4.9);
  let stopped = false;
  function stop() { if (!stopped) { stopped = true; disposeAll(scene, renderer, [env]); } }
  if (REDUCED_MOTION) {
    die.mesh.rotation.set(0.4, 0.6, 0);
    renderer.render(scene, camera);
    const check = setInterval(() => { if (!container.isConnected) { clearInterval(check); stop(); } }, 1000);
    return stop;
  }
  const spin = new Quaternion();
  let axis = new Vector3(1, 0.4, 0.2).normalize(), phaseStart = performance.now(), last = performance.now();
  // Logo : rotation continue et lente dont l'axe glisse doucement vers une nouvelle direction toutes les 3 s.
  let target = axis.clone();
  function loop(now) {
    if (stopped) return;
    if (!container.isConnected) { stop(); return; }
    requestAnimationFrame(loop);
    const dt = Math.min(Math.max((now - last) / 1000, 0), 0.05);
    last = now;
    if (logo) {
      if (now - phaseStart > 3000) {
        phaseStart = now;
        target = new Vector3(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).normalize();
      }
      axis.lerp(target, Math.min(1, dt * 0.8)).normalize();
      die.mesh.quaternion.premultiply(spin.setFromAxisAngle(axis, dt * 1.6));
    } else {
      // Pastille : le d20 roule par à-coups (élan qui retombe) sur un axe qui change à chaque tour.
      const t = (now - phaseStart) / 1100;
      if (t >= 1) { phaseStart = now; axis = new Vector3(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).normalize(); }
      die.mesh.quaternion.premultiply(spin.setFromAxisAngle(axis, Math.max(0, 1 - t) ** 2 * 0.22));
      die.mesh.position.y = Math.abs(Math.sin(Math.min(t, 1) * Math.PI)) * 0.15;  // petit rebond
    }
    renderer.render(scene, camera);
  }
  requestAnimationFrame(loop);
  return stop;
}

// ---------- Point d'entrée ----------
const ok = webglAvailable();
function mount(el, mode) {
  if (el && el.dataset.diceMounted) return true;
  if (!ok || !el || !el.isConnected) return null;
  try {
    const stop = mode === "tray" ? mountTray(el) : mountSpinner(el, mode);
    el.dataset.diceMounted = "1";
    el.classList.add("dice-ready");
    return stop;
  } catch (e) {
    console.warn("Animation des dés indisponible :", e);
    return null;
  }
}
window.SoireeDice = { mount, supported: ok, reducedMotion: REDUCED_MOTION };
// Demandes arrivées avant le chargement de ce fichier (voir pending.js).
// Sans 3D possible, le plateau est retiré (le message d'attente habituel reste affiché).
(window.SoireeDiceQueue || []).splice(0).forEach(([el, mode]) => { if (!mount(el, mode) && mode === "tray") el.remove(); });
