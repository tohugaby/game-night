// Décor « heroic fantasy » du plateau de dés (thème jdr) : sol de donjon dallé, cercle de runes
// et figurines peintes (chevalier, mage, dragon) posées sur leur socle, que les dés peuvent heurter.
// Tout est dessiné par le code (aucune image ni modèle externe).
import {
  CanvasTexture, ConeGeometry, CylinderGeometry, DoubleSide, BufferGeometry, Float32BufferAttribute, Group, Mesh,
  MeshStandardMaterial, PlaneGeometry, PointLight, RepeatWrapping, SRGBColorSpace, SphereGeometry, BoxGeometry,
  TorusGeometry, Vector3, CatmullRomCurve3, TubeGeometry,
} from "three";
import * as CANNON from "cannon-es";

// Petit générateur pseudo-aléatoire à graine : le dallage est le même à chaque affichage.
function rng(seed) {
  let s = seed >>> 0;
  return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
}

// ---------- Sol : dalles de pierre d'un donjon (texture répétée, 4 × 4 dalles) ----------
function flagstoneTexture(dark) {
  const size = 1024, tiles = 4, cell = size / tiles, rand = rng(7);
  const c = document.createElement("canvas");
  c.width = c.height = size;
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#1c1712";  // joints sombres
  ctx.fillRect(0, 0, size, size);
  for (let i = 0; i < tiles; i++) for (let j = 0; j < tiles; j++) {
    const x = i * cell, y = j * cell, gap = 7 + rand() * 4;
    const tone = (dark ? 28 : 48) + rand() * (dark ? 18 : 30), warm = rand() * 10;
    // Dalle aux coins arrondis, teinte pierre légèrement variable.
    ctx.beginPath();
    ctx.roundRect(x + gap, y + gap, cell - 2 * gap, cell - 2 * gap, 14 + rand() * 10);
    const g = ctx.createLinearGradient(x, y, x + cell, y + cell);
    g.addColorStop(0, `rgb(${tone + warm + 14},${tone + 10},${tone - 4})`);
    g.addColorStop(1, `rgb(${tone + warm - 10},${tone - 12},${tone - 22})`);
    ctx.fillStyle = g;
    ctx.fill();
    ctx.save();
    ctx.clip();
    // Grain de la pierre.
    for (let k = 0; k < 900; k++) {
      const v = rand();
      ctx.fillStyle = v < 0.5 ? `rgba(0,0,0,${0.05 + rand() * 0.1})` : `rgba(255,240,210,${0.03 + rand() * 0.06})`;
      ctx.fillRect(x + rand() * cell, y + rand() * cell, 1 + rand() * 3, 1 + rand() * 3);
    }
    // Fissures.
    if (rand() < 0.6) {
      ctx.strokeStyle = "rgba(15,10,6,.55)"; ctx.lineWidth = 1.5 + rand() * 1.5;
      ctx.beginPath();
      let px = x + rand() * cell, py = y + rand() * cell;
      ctx.moveTo(px, py);
      for (let s = 0; s < 6; s++) { px += (rand() - 0.5) * 70; py += (rand() - 0.5) * 70; ctx.lineTo(px, py); }
      ctx.stroke();
    }
    // Mousse dans certains coins.
    if (rand() < 0.35) {
      const mx = x + (rand() < 0.5 ? gap : cell - gap), my = y + (rand() < 0.5 ? gap : cell - gap);
      const m = ctx.createRadialGradient(mx, my, 2, mx, my, 50 + rand() * 40);
      m.addColorStop(0, "rgba(70,95,40,.55)"); m.addColorStop(1, "rgba(70,95,40,0)");
      ctx.fillStyle = m; ctx.fillRect(x, y, cell, cell);
    }
    // Bord usé : ombre intérieure.
    ctx.strokeStyle = "rgba(0,0,0,.35)"; ctx.lineWidth = 6;
    ctx.strokeRect(x + gap, y + gap, cell - 2 * gap, cell - 2 * gap);
    ctx.restore();
  }
  const tex = new CanvasTexture(c);
  tex.colorSpace = SRGBColorSpace;
  tex.wrapS = tex.wrapT = RepeatWrapping;
  tex.anisotropy = 8;
  return tex;
}

// Cercle de runes gravé au centre du plateau (décalcomanie transparente posée sur les dalles).
function runeCircleTexture(dark) {
  const size = 1024, c = document.createElement("canvas");
  c.width = c.height = size;
  const ctx = c.getContext("2d"), mid = size / 2, rand = rng(42);
  ctx.translate(mid, mid);
  const ink = dark ? "220,50,30" : "214,170,80";
  ctx.strokeStyle = `rgba(${ink},.6)`; ctx.fillStyle = `rgba(${ink},.65)`;
  ctx.shadowColor = dark ? "rgba(255,40,20,.7)" : "rgba(255,190,90,.5)"; ctx.shadowBlur = 12;
  [0.92, 0.8, 0.5].forEach((r, i) => { ctx.lineWidth = i === 1 ? 4 : 7; ctx.beginPath(); ctx.arc(0, 0, mid * r, 0, Math.PI * 2); ctx.stroke(); });
  // Étoile à sept branches.
  ctx.lineWidth = 5; ctx.beginPath();
  for (let k = 0; k <= 7; k++) { const a = (k * 3 * 2 * Math.PI) / 7 - Math.PI / 2; const p = [Math.cos(a) * mid * 0.8, Math.sin(a) * mid * 0.8]; k ? ctx.lineTo(...p) : ctx.moveTo(...p); }
  ctx.stroke();
  // Runes inventées entre les deux grands cercles.
  ctx.font = `700 ${mid * 0.09}px Georgia, serif`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
  const glyphs = "ᚠᚢᚦᚨᚱᚲᚷᚹᚺᚾᛁᛃᛇᛈᛉᛊᛏᛒᛖᛗᛚᛜᛞᛟ";
  for (let k = 0; k < 28; k++) {
    const a = (k / 28) * Math.PI * 2;
    ctx.save(); ctx.rotate(a); ctx.translate(0, -mid * 0.86);
    ctx.fillText(glyphs[Math.floor(rand() * glyphs.length)], 0, 0);
    ctx.restore();
  }
  const tex = new CanvasTexture(c);
  tex.colorSpace = SRGBColorSpace;
  return tex;
}

// ---------- Figurines ----------
const paint = (color, opts = {}) => new MeshStandardMaterial({ color, roughness: 0.55, metalness: 0, ...opts });
const METAL = () => paint(P.armor, { metalness: 0.85, roughness: P.dark ? 0.45 : 0.32 });
const GOLD = () => paint(P.trim, { metalness: 0.9, roughness: 0.3 });
const glowing = (color, glow, k = 2) => paint(color, { emissive: glow, emissiveIntensity: k, roughness: 0.2 });

// Deux ambiances : clair (heroic fantasy colorée) et sombre (dark fantasy : chevalier noir,
// nécromancien, dragon d'ébène, donjon éclairé de rouge). Choisie au montage selon le mode du système.
const LIGHT = {
  dark: false, armor: "#b9bcc4", trim: "#c9a14a", cloth: "#8c1c13", cape: "#2a2a44", shield: "#1f3f7a",
  visor: () => paint("#111"), robe: "#3d2a6e", skin: "#e2b48c", beard: "#e9e6df", orb: "#7fe8ff", orbGlow: "#38c8ff",
  scales: "#2c4d2a", belly: "#b8893f", membrane: "#5a1510", horn: "#e8dcc0", eye: "#ffcc33", eyeGlow: "#ff8a00",
  baseTop: "#55603a", rune: "#ffb347", roof: "#2f4f8a", stone: "#9a9184", window: "#ffd36b", flag: "#8c1c13",
  rock: "#7d746a", cap: "#f4f4f6", capGlow: null, leaves: "#2f5a2a", trunk: "#5a3a1e",
};
const DARK = {
  dark: true, armor: "#2b2b31", trim: "#7a1010", cloth: "#4a0d0d", cape: "#120f14", shield: "#151217",
  visor: () => glowing("#ff2a1a", "#ff1a00", 3), robe: "#1a1420", skin: "#d8d0bc", beard: "#1a1420", orb: "#7dff8a", orbGlow: "#2bff4f",
  scales: "#18171c", belly: "#3d2a2a", membrane: "#2a0f2e", horn: "#cfc6b0", eye: "#7dff8a", eyeGlow: "#2bff4f",
  baseTop: "#38332f", rune: "#ff3a1f", roof: "#1c1a22", stone: "#3b3740", window: "#ff3b1a", flag: "#3a0a0a",
  rock: "#2a2628", cap: "#ff5a1a", capGlow: "#ff3300", leaves: null, trunk: "#2a2420",
};
let P = LIGHT;

function part(geometry, material, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
  const m = new Mesh(geometry, material);
  m.position.set(x, y, z); m.rotation.set(rx, ry, rz);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

// Socle rond, bord noir et dessus « herbe et cailloux », comme une figurine peinte.
function base(radius) {
  const g = new Group();
  g.add(part(new CylinderGeometry(radius, radius * 1.05, 0.16, 32), paint("#151515", { roughness: 0.4 }), 0, 0.08, 0));
  g.add(part(new CylinderGeometry(radius * 0.97, radius * 0.97, 0.02, 32), paint(P.baseTop, { roughness: 1 }), 0, 0.17, 0));
  return g;
}

function knight() {
  const g = base(0.55);
  const armor = METAL(), cloth = paint(P.cloth), leather = paint("#4a2f1b");
  g.add(part(new CylinderGeometry(0.09, 0.11, 0.75, 10), armor, -0.12, 0.55, 0));          // jambes
  g.add(part(new CylinderGeometry(0.09, 0.11, 0.75, 10), armor, 0.12, 0.55, 0));
  g.add(part(new BoxGeometry(0.12, 0.08, 0.2), armor, -0.12, 0.21, 0.04));                 // solerets
  g.add(part(new BoxGeometry(0.12, 0.08, 0.2), armor, 0.12, 0.21, 0.04));
  g.add(part(new CylinderGeometry(0.27, 0.2, 0.7, 14), armor, 0, 1.25, 0));                // torse en armure
  g.add(part(new BoxGeometry(0.36, 0.95, 0.04), cloth, 0, 1.0, 0.21));                     // tabard rouge
  g.add(part(new BoxGeometry(0.1, 0.1, 0.02), GOLD(), 0, 1.25, 0.235, 0, 0, Math.PI / 4)); // emblème
  g.add(part(new BoxGeometry(0.4, 0.06, 0.06), GOLD(), 0, 0.92, 0.22));                    // ceinture
  g.add(part(new CylinderGeometry(0.24, 0.4, 1.25, 14, 1, true, Math.PI / 2, Math.PI), paint(P.cape, { side: DoubleSide }), 0, 0.98, -0.02)); // cape dans le dos
  [-1, 1].forEach((sx) => {
    g.add(part(new SphereGeometry(0.13, 12, 10), armor, sx * 0.32, 1.52, 0));               // épaulières
    g.add(part(new CylinderGeometry(0.06, 0.07, 0.5, 8), armor, sx * 0.36, 1.25, 0.05, 0, 0, sx * 0.15)); // bras
  });
  g.add(part(new CylinderGeometry(0.13, 0.14, 0.26, 14), armor, 0, 1.75, 0));              // heaume
  g.add(part(new SphereGeometry(0.13, 14, 8, 0, Math.PI * 2, 0, Math.PI / 2), armor, 0, 1.88, 0));
  g.add(part(new BoxGeometry(0.22, 0.03, 0.04), P.visor(), 0, 1.78, 0.13));            // fente du heaume
  g.add(part(new BoxGeometry(0.04, 0.1, 0.3), cloth, 0, 2.02, -0.02));                     // crête du heaume
  // Bouclier bleu frappé d'un emblème doré, au bras gauche.
  const shield = new Group();
  shield.add(part(new CylinderGeometry(0.3, 0.3, 0.05, 6), paint(P.shield), 0, 0, 0, Math.PI / 2, 0, 0));
  shield.add(part(new TorusGeometry(0.27, 0.022, 6, 6), GOLD(), 0, 0, 0.03, 0, 0, Math.PI / 6));
  shield.add(part(new ConeGeometry(0.09, 0.2, 4), GOLD(), 0, 0, 0.045, Math.PI / 2, 0, 0));
  shield.position.set(-0.45, 1.15, 0.12); shield.rotation.set(0, -0.5, 0);
  g.add(shield);
  // Épée levée à la main droite.
  const sword = new Group();
  sword.add(part(new BoxGeometry(0.06, 0.95, 0.02), METAL(), 0, 0.52, 0));
  sword.add(part(new BoxGeometry(0.28, 0.04, 0.05), GOLD(), 0, 0.03, 0));
  sword.add(part(new CylinderGeometry(0.025, 0.025, 0.18, 6), leather, 0, -0.08, 0));
  sword.position.set(0.42, 1.05, 0.15); sword.rotation.set(0.25, 0, -0.3);
  g.add(sword);
  return { group: g, radius: 0.55, height: 2.1 };
}

function mage() {
  const g = base(0.5);
  const robe = paint(P.robe), trim = GOLD(), skin = paint(P.skin);
  g.add(part(new ConeGeometry(0.42, 1.35, 16, 1, true), robe, 0, 0.84, 0));                  // robe
  g.add(part(new CylinderGeometry(0.42, 0.44, 0.08, 16), trim, 0, 0.21, 0));                // bordure dorée
  g.add(part(new CylinderGeometry(0.17, 0.26, 0.45, 12), robe, 0, 1.28, 0));                // buste
  g.add(part(new SphereGeometry(0.15, 14, 12), skin, 0, 1.6, 0.02));                        // tête
  g.add(part(new ConeGeometry(0.11, 0.42, 10), paint(P.beard), 0, 1.38, 0.1, Math.PI, 0, 0)); // longue barbe
  g.add(part(new CylinderGeometry(0.36, 0.36, 0.03, 20), robe, 0, 1.71, 0));                // bord du chapeau
  g.add(part(new ConeGeometry(0.2, 0.72, 14), robe, 0, 2.06, -0.05, -0.18, 0, 0));          // chapeau pointu
  g.add(part(new TorusGeometry(0.19, 0.025, 6, 20), trim, 0, 1.75, 0, Math.PI / 2, 0, 0));
  // Bâton surmonté d'un cristal lumineux.
  const staff = new Group();
  staff.add(part(new CylinderGeometry(0.035, 0.045, 2.0, 8), paint("#5a3a1e"), 0, 1.0, 0));
  const orb = part(new SphereGeometry(0.11, 16, 12), glowing(P.orb, P.orbGlow, 2.2), 0, 2.1, 0);
  orb.castShadow = false;
  staff.add(orb);
  const glow = new PointLight(P.orbGlow, P.dark ? 9 : 6, P.dark ? 6 : 4, 2);
  glow.position.set(0, 2.1, 0);
  staff.add(glow);
  staff.position.set(0.36, 0.17, 0.1); staff.rotation.set(0, 0, -0.08);
  g.add(staff);
  return { group: g, radius: 0.5, height: 2.3 };
}

// Aile de dragon : membrane festonnée tendue entre trois « doigts » osseux.
const WING_TIPS = [[0.55, 1.45, -0.3], [1.45, 1.15, -0.55], [1.9, 0.35, -0.7], [1.35, -0.25, -0.6]];
function wingGeometry() {
  // Contour : épaule, puis chaque pointe suivie d'un creux (le feston) vers l'intérieur.
  const outline = [[0.15, 0.25, 0]];
  WING_TIPS.forEach((t, i) => {
    outline.push(t);
    const next = WING_TIPS[i + 1] || [0.45, -0.15, -0.25];
    outline.push([(t[0] + next[0]) / 2 * 0.78, (t[1] + next[1]) / 2 * 0.78, (t[2] + next[2]) / 2]);
  });
  const pos = [];
  for (let i = 1; i < outline.length - 1; i++) pos.push(0, 0, 0, ...outline[i], ...outline[i + 1]);
  const geo = new BufferGeometry();
  geo.setAttribute("position", new Float32BufferAttribute(pos, 3));
  geo.computeVertexNormals();
  return geo;
}
function wing(membrane, bone) {
  const w = new Group();
  const skin = part(wingGeometry(), membrane);
  w.add(skin);
  // Os des doigts : un cylindre fin de l'épaule à chaque pointe.
  WING_TIPS.forEach((t) => {
    const tip = new Vector3(...t), len = tip.length();
    const b = part(new CylinderGeometry(0.018, 0.035, len, 6), bone);
    b.position.copy(tip).multiplyScalar(0.5);
    b.quaternion.setFromUnitVectors(new Vector3(0, 1, 0), tip.clone().normalize());
    w.add(b);
  });
  return w;
}

function dragon() {
  const g = base(0.95);
  const scales = paint(P.scales, { roughness: 0.4, metalness: P.dark ? 0.35 : 0.15 }), belly = paint(P.belly, { roughness: 0.5 });
  const horn = paint(P.horn, { roughness: 0.4 }), claw = paint("#1a1a1a");
  // Corps allongé, poitrail bombé.
  const body = part(new SphereGeometry(0.5, 20, 16), scales, 0, 0.82, -0.05);
  body.scale.set(0.85, 0.75, 1.45);
  g.add(body);
  const chest = part(new SphereGeometry(0.34, 16, 12), belly, 0, 0.8, 0.35);
  chest.scale.set(0.9, 1, 0.75);
  g.add(chest);
  // Pattes : cuisse, jambe et griffes.
  [[-0.3, 0.32, 1], [0.3, 0.32, 1], [-0.32, -0.45, 1.25], [0.32, -0.45, 1.25]].forEach(([x, z, k]) => {
    const thigh = part(new SphereGeometry(0.17 * k, 12, 10), scales, x * 1.05, 0.72, z);
    thigh.scale.set(0.8, 1.2, 1);
    g.add(thigh);
    g.add(part(new CylinderGeometry(0.07, 0.09, 0.5, 8), scales, x * 1.1, 0.43, z + 0.05, 0.15, 0, 0));
    [-0.06, 0, 0.06].forEach((dx) => g.add(part(new ConeGeometry(0.025, 0.12, 5), claw, x * 1.1 + dx, 0.2, z + 0.16, Math.PI / 2, 0, 0)));
  });
  // Cou en S (tube qui s'affine) et tête dressée.
  const neckCurve = new CatmullRomCurve3([
    new Vector3(0, 0.95, 0.45), new Vector3(0, 1.3, 0.7), new Vector3(0, 1.7, 0.62), new Vector3(0, 1.95, 0.75),
  ]);
  g.add(part(new TubeGeometry(neckCurve, 24, 0.13, 10, false), scales));
  for (let k = 0; k < 6; k++) {  // écailles du ventre le long du cou
    const p = neckCurve.getPoint(k / 6);
    g.add(part(new SphereGeometry(0.1, 8, 6), belly, 0, p.y, p.z + 0.07));
  }
  const head = new Group();
  const skull = part(new SphereGeometry(0.17, 14, 12), scales, 0, 0, 0);
  skull.scale.set(1, 0.85, 1.2);
  head.add(skull);
  head.add(part(new ConeGeometry(0.12, 0.45, 4), scales, 0, 0.01, 0.3, Math.PI / 2, Math.PI / 4, 0));   // museau en coin
  head.add(part(new ConeGeometry(0.09, 0.38, 4), paint("#3a1410"), 0, -0.1, 0.24, Math.PI / 2 + 0.45, Math.PI / 4, 0)); // mâchoire ouverte
  [-0.03, 0.03].forEach((dx) => head.add(part(new ConeGeometry(0.012, 0.06, 4), horn, dx, -0.04, 0.42, Math.PI, 0, 0))); // crocs
  [-1, 1].forEach((sx) => {
    head.add(part(new ConeGeometry(0.035, 0.42, 6), horn, sx * 0.1, 0.12, -0.2, -2.3, 0, sx * -0.25));    // cornes en arrière
    head.add(part(new SphereGeometry(0.03, 8, 6), glowing(P.eye, P.eyeGlow, 1.8), sx * 0.11, 0.05, 0.1));
  });
  head.position.set(0, 2.02, 0.82); head.rotation.set(-0.15, 0, 0);
  g.add(head);
  // Crête dorsale du cou à la queue.
  for (let k = 0; k < 7; k++) g.add(part(new ConeGeometry(0.05, 0.18, 4), horn, 0, 1.15 - k * 0.05, 0.32 - k * 0.17, -0.5, 0, 0));
  // Queue qui s'enroule sur le socle et se termine en pointe.
  const tailCurve = new CatmullRomCurve3([
    new Vector3(0, 0.75, -0.65), new Vector3(0.15, 0.45, -0.95), new Vector3(0.6, 0.28, -0.75), new Vector3(0.75, 0.25, -0.2),
  ]);
  g.add(part(new TubeGeometry(tailCurve, 24, 0.1, 8, false), scales));
  g.add(part(new ConeGeometry(0.1, 0.3, 4), horn, 0.78, 0.25, 0.0, Math.PI / 2, 0, 0));
  // Grandes ailes déployées, relevées et rejetées vers l'arrière.
  const membrane = paint(P.membrane, { side: DoubleSide, roughness: 0.75 });
  const wingL = wing(membrane, scales);
  wingL.scale.setScalar(0.95);
  wingL.position.set(0.2, 1.15, 0.1); wingL.rotation.set(0.2, 0.45, 0.15);
  const wingR = wing(membrane, scales);
  wingR.scale.set(-0.95, 0.95, 0.95);
  wingR.position.set(-0.2, 1.15, 0.1); wingR.rotation.set(0.2, -0.45, -0.15);
  g.add(wingL, wingR);
  return { group: g, radius: 0.95, height: 2.4 };
}

// ---------- Décors du fond : château, montagnes, arbres (comme des éléments de terrain de wargame) ----------
const flat = (color, opts = {}) => paint(color, { flatShading: true, roughness: 0.9, ...opts });

function castle() {
  const g = new Group(), stone = flat(P.stone), dark = paint("#141114"), roof = flat(P.roof, { roughness: 0.6 });
  const win = glowing(P.window, P.window, P.dark ? 2.5 : 1.2);
  // Butte rocheuse sous le château.
  const hill = part(new CylinderGeometry(1.9, 2.3, 0.45, 9), flat(P.rock), 0, 0.22, 0);
  g.add(hill);
  // Créneaux autour d'un sommet (cercle ou carré).
  const merlons = (cx, cy, cz, r, n) => {
    for (let k = 0; k < n; k++) {
      const a = (k / n) * Math.PI * 2;
      g.add(part(new BoxGeometry(0.13, 0.14, 0.13), stone, cx + Math.cos(a) * r, cy, cz + Math.sin(a) * r, 0, -a, 0));
    }
  };
  // Courtine : quatre murs.
  [[0, 0.8, 1.6, 0.25], [0, -0.8, 1.6, 0.25], [0.8, 0, 0.25, 1.6], [-0.8, 0, 0.25, 1.6]].forEach(([x, z, w, d]) =>
    g.add(part(new BoxGeometry(w, 0.75, d), stone, x, 0.82, z)));
  for (let k = -3; k <= 3; k++) g.add(part(new BoxGeometry(0.12, 0.14, 0.12), stone, k * 0.22, 1.26, 0.8));
  g.add(part(new BoxGeometry(0.35, 0.45, 0.06), dark, 0, 0.67, 0.93));  // porte
  // Tours d'angle à toit pointu.
  [[-0.85, -0.85], [0.85, -0.85], [-0.85, 0.85], [0.85, 0.85]].forEach(([x, z]) => {
    g.add(part(new CylinderGeometry(0.28, 0.32, 1.3, 10), stone, x, 1.1, z));
    merlons(x, 1.82, z, 0.27, 8);
    g.add(part(new ConeGeometry(0.34, 0.6, 10), roof, x, 2.15, z));
    g.add(part(new BoxGeometry(0.07, 0.14, 0.02), win, x, 1.35, z + (z > 0 ? 0.3 : -0.3)));
  });
  // Donjon central et sa bannière.
  g.add(part(new BoxGeometry(0.8, 1.9, 0.8), stone, 0, 1.4, -0.15));
  [-0.2, 0.2].forEach((x) => g.add(part(new BoxGeometry(0.1, 0.18, 0.02), win, x, 1.75, 0.26)));
  g.add(part(new ConeGeometry(0.62, 0.75, 4), roof, 0, 2.72, -0.15, 0, Math.PI / 4, 0));
  g.add(part(new CylinderGeometry(0.02, 0.02, 0.7, 6), dark, 0, 3.35, -0.15));
  const flag = part(new PlaneGeometry(0.42, 0.24), paint(P.flag, { side: DoubleSide }), 0.22, 3.55, -0.15);
  g.add(flag);
  if (P.dark) {  // lueur rouge aux fenêtres du château maudit
    const l = new PointLight("#ff3b1a", 5, 4, 2);
    l.position.set(0, 1.6, 0.6);
    g.add(l);
  }
  return g;
}

function mountains() {
  const g = new Group(), rock = flat(P.rock), cap = P.capGlow ? glowing(P.cap, P.capGlow, 1.6) : flat(P.cap);
  // Trois pics rocheux ; neige au sommet (ou lave en dark fantasy).
  [[0, 0, 1.4, 3.0], [-1.3, 0.35, 1.0, 2.1], [1.2, 0.25, 1.05, 2.4]].forEach(([x, z, r, h]) => {
    g.add(part(new ConeGeometry(r, h, 7), rock, x, h / 2, z, 0, x, 0));
    g.add(part(new ConeGeometry(r * 0.36, h * 0.36, 7), cap, x, h * 0.83, z, 0, x, 0));
  });
  if (P.dark) {
    const l = new PointLight(P.capGlow, 6, 5, 2);
    l.position.set(0, 3.2, 0.6);
    g.add(l);
  }
  return g;
}

function tree() {
  const g = new Group();
  g.add(part(new CylinderGeometry(0.05, 0.08, 0.5, 6), paint(P.trunk), 0, 0.25, 0));
  if (P.leaves) {  // sapin
    const leaves = flat(P.leaves);
    [[0.42, 0.6, 0.55], [0.34, 0.55, 0.85], [0.24, 0.45, 1.1]].forEach(([r, h, y]) => g.add(part(new ConeGeometry(r, h, 8), leaves, 0, y, 0)));
  } else {  // arbre mort aux branches nues
    const bark = paint(P.trunk);
    g.add(part(new CylinderGeometry(0.03, 0.06, 0.8, 5), bark, 0, 0.8, 0));
    [[0.25, 0.9, 0.7], [-0.2, 1.0, -0.8], [0.1, 1.15, 0.5]].forEach(([x, y, rz]) =>
      g.add(part(new CylinderGeometry(0.015, 0.03, 0.45, 4), bark, x, y, 0, 0, 0, rz)));
  }
  return g;
}

// ---------- Mise en place ----------
// Ajoute le sol, le cercle de runes et les figurines. Les figurines sont des obstacles fixes pour les dés.
// place(bounds) repositionne les figurines quand la taille du plateau change.
export function addScenery(scene, world, wallMaterial, options = {}) {
  P = options.dark ? DARK : LIGHT;
  const floorTex = flagstoneTexture(P.dark);
  floorTex.repeat.set(80 / 14, 80 / 14);  // une texture = 14 unités (4 dalles de 3,5)
  const floor = new Mesh(new PlaneGeometry(80, 80), new MeshStandardMaterial({ map: floorTex, roughness: 0.92, metalness: 0 }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);
  const runes = new Mesh(new PlaneGeometry(7, 7), new MeshStandardMaterial({
    map: runeCircleTexture(P.dark), transparent: true, depthWrite: false, roughness: 0.6,
    emissive: P.rune, emissiveIntensity: P.dark ? 0.6 : 0.35,
  }));
  runes.rotation.x = -Math.PI / 2;
  runes.position.y = 0.01;
  runes.receiveShadow = true;
  scene.add(runes);

  // Figurines plus hautes que les dés, comme de vraies miniatures de 28 mm à côté d'un d20.
  const SCALE = 1.7;
  const figures = [knight(), mage(), dragon()].map((f) => {
    f.group.scale.setScalar(SCALE);
    f.radius *= SCALE; f.height *= SCALE;
    scene.add(f.group);
    const body = new CANNON.Body({ mass: 0, material: wallMaterial, shape: new CANNON.Cylinder(f.radius, f.radius, f.height, 12) });
    world.addBody(body);
    return Object.assign(f, { body });
  });
  const [kn, mg, dr] = figures;

  // Décors du fond, derrière la limite des dés.
  const fort = castle(), peaks = mountains(), trees = [tree(), tree(), tree(), tree()];
  scene.add(fort, peaks, ...trees);

  function place(bounds) {
    const zMid = (bounds.zBack + bounds.zFront) / 2, depth = bounds.zFront - bounds.zBack;
    // Le chevalier (devant) fait face au dragon ; le mage invoque au centre. Les bords gauche et droit
    // restent libres : c'est de là que partent les dés.
    const maxX = Math.max(bounds.x - 3.4, 0);
    const clampX = (x) => Math.max(-maxX, Math.min(maxX, x));
    const spots = [
      [kn, clampX(-bounds.x * 0.5), bounds.zFront - 0.8, 0.9],
      [mg, 0, zMid - Math.min(1.6, depth * 0.18), 0.2],  // le mage officie dans le cercle de runes
      [dr, clampX(bounds.x * 0.5), zMid - depth * 0.08, -0.7],
    ];
    spots.forEach(([f, x, z, ry]) => {
      f.group.position.set(x, 0, z);
      f.group.rotation.y = ry;
      f.body.position.set(x, f.height / 2, z);
    });
    runes.position.set(0, 0.01, zMid);
    // Château à gauche, montagnes à droite, quelques arbres entre les deux (plus petits sur écran étroit).
    const z = bounds.sceneryZ, k = Math.min(1, Math.max(0.6, bounds.x / 10));
    fort.scale.setScalar(k * 0.85); fort.position.set(-bounds.x * 0.62, 0, z); fort.rotation.y = 0.25;
    peaks.scale.setScalar(k * 0.85); peaks.position.set(bounds.x * 0.66, 0, z - 0.5);
    [-0.3, -0.15, 0.22, 0.38].forEach((fx, i) => {
      trees[i].scale.setScalar(k * (0.95 + (i % 2) * 0.25));
      trees[i].position.set(bounds.x * fx, 0, z + (i % 2 ? 0.4 : -0.2));
    });
  }
  return { place };
}
