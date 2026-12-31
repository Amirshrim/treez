// The practice backyard: a 3D drawing that stands in for the phone's camera.
// Distances are in metres. The tree stands at 0,0,0.
function buildYard(canvas) {
  const T = THREE;
  // Colours are written as on screen; three.js calculates with linear ones
  const col = (hex) => new T.Color(hex).convertSRGBToLinear();
  const renderer = new T.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  renderer.outputEncoding = T.sRGBEncoding;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  const scene = new T.Scene();
  scene.background = new T.Color('#8fd0f2');
  scene.fog = new T.Fog(0, 45, 170);
  scene.fog.color = col('#c4e6f2');
  const camera = new T.PerspectiveCamera(58, 0.46, 0.1, 300);

  // Same "random" numbers every time, so the yard always looks the same
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const mat = (color, extra) => new T.MeshStandardMaterial({ color: col(color), roughness: 0.95, flatShading: true, ...extra });
  const add = (geo, m, x = 0, y = 0, z = 0, parent = scene) => {
    const mesh = new T.Mesh(geo, m);
    mesh.position.set(x, y, z);
    mesh.castShadow = mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  };
  const box = (w, h, d, color, x, y, z, parent) => add(new T.BoxGeometry(w, h, d), mat(color), x, y, z, parent);

  // Light: warm sun from the left, blue from the sky
  scene.add(new T.HemisphereLight('#e8f6ff', '#b9cf8a', 1.0));
  const sun = new T.DirectionalLight('#fff1d6', 1.75);
  sun.position.set(-22, 34, 26);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -30, right: 30, top: 30, bottom: -30, near: 5, far: 110 });
  sun.shadow.bias = -0.0008;
  sun.shadow.normalBias = 0.06;
  scene.add(sun);

  // Ground: flat by the tree, sloping down to the gate on the right
  const groundY = (x) => { const t = Math.min(1, Math.max(0, (x - 3) / 10)); return -2 * t * t * (3 - 2 * t); };
  const lawn = new T.PlaneGeometry(240, 240, 160, 160);
  lawn.rotateX(-Math.PI / 2);
  const p = lawn.attributes.position, colors = [];
  const a = col('#7dbb45'), b = col('#6cab3c'), c = new T.Color();
  for (let i = 0; i < p.count; i++) {
    p.setY(i, groundY(p.getX(i)) + (rnd() - 0.5) * 0.07);
    c.copy(a).lerp(b, rnd()).toArray(colors, i * 3);
  }
  lawn.setAttribute('color', new T.Float32BufferAttribute(colors, 3));
  lawn.computeVertexNormals();
  const ground = add(lawn, mat('#ffffff', { vertexColors: true }));
  ground.castShadow = false;

  // A lumpy ball of leaves
  const blob = (r, detail = 2) => {
    const g = new T.IcosahedronGeometry(r, detail), q = g.attributes.position, v = new T.Vector3();
    for (let i = 0; i < q.count; i++) {
      v.fromBufferAttribute(q, i);
      const n = 1 + 0.11 * Math.sin(v.x * 3.1 / r + r * 9) * Math.cos(v.y * 3.7 / r) + 0.08 * Math.sin(v.z * 5 / r + r * 4);
      q.setXYZ(i, v.x * n, v.y * n * 0.86, v.z * n);
    }
    g.computeVertexNormals();
    return g;
  };
  const greens = ['#3f8f3a', '#4f9f3f', '#357f38', '#62ad45', '#2f7336'].map((g) => mat(g));

  // The oak, about 16 m (52 ft)
  const bark = mat('#7a5637');
  const limb = (from, to, r0, r1) => {
    const A = new T.Vector3(...from), B = new T.Vector3(...to), d = B.clone().sub(A);
    const m = add(new T.CylinderGeometry(r1, r0, d.length(), 10, 1), bark);
    m.position.copy(A).addScaledVector(d, 0.5);
    m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), d.normalize());
  };
  limb([0, -0.3, 0], [0, 0.9, 0], 1.35, 0.8);
  limb([0, 0.7, 0], [0.1, 6, 0], 0.84, 0.58);
  limb([0.1, 5.6, 0], [0.3, 12, 0], 0.6, 0.2);
  [[-4.6, 8.4, 0.6], [4.4, 8.8, 0.8], [-1.6, 10, -3.4], [1.4, 9.2, 3.6], [-3, 10.6, 2]].forEach((e, i) => limb([0.05, 4.5 + i * 0.5, 0], e, 0.36, 0.13));
  for (let i = 0; i < 6; i++) { const r = i * 1.05 + 0.3; limb([Math.cos(r) * 0.6, 0.5, Math.sin(r) * 0.6], [Math.cos(r) * 1.9, -0.15, Math.sin(r) * 1.9], 0.34, 0.12); }
  for (let i = 0; i < 78; i++) {
    const up = rnd(), ang = i * 2.4, wide = Math.sin(Math.PI * (0.16 + up * 0.8)) * 5.1;
    const r = 0.95 + rnd() * 0.95;
    add(blob(r), greens[Math.floor(rnd() * 5)], Math.cos(ang) * wide * (0.55 + rnd() * 0.45), 6.7 + up * 8, Math.sin(ang) * wide * (0.55 + rnd() * 0.45));
  }
  // The hollow in the trunk, facing the customer
  const rim = add(new T.SphereGeometry(0.34, 14, 10), mat('#5a3c25'), 0.12, 2.05, 0.66); rim.scale.set(1, 1.6, 0.42);
  const hole = add(new T.SphereGeometry(0.25, 14, 10), new T.MeshBasicMaterial({ color: col('#1a100a') }), 0.12, 2.05, 0.74); hole.scale.set(1, 1.62, 0.4);

  // The house, partly under the branches
  const house = new T.Group();
  house.position.set(-9.2, 0, -5.5); house.rotation.y = 0.32; scene.add(house);
  box(9, 4.4, 7, '#fbf3e4', 0, 2.2, 0, house);
  box(9.2, 0.5, 7.2, '#9aa39a', 0, 0.25, 0, house);
  const gable = new T.Shape([new T.Vector2(-4.3, 0), new T.Vector2(4.3, 0), new T.Vector2(0, 3)]);
  const attic = add(new T.ExtrudeGeometry(gable, { depth: 9, bevelEnabled: false }), mat('#fbf3e4'), -4.5, 4.35, 0, house); attic.rotation.y = Math.PI / 2; attic.scale.set(0.82, 0.92, 1);
  [-1, 1].forEach((s) => { const r = box(10, 0.24, 5.2, '#c9553a', 0, 5.85, s * 2.12, house); r.rotation.x = s * 0.61; });
  box(0.9, 2.2, 0.9, '#a5472f', -2.6, 7.3, -0.9, house);
  box(1.35, 2.6, 0.14, '#2c6e7f', 2.6, 1.6, 3.55, house);
  [-2.8, 0].forEach((x) => { box(1.9, 1.7, 0.1, '#ffffff', x, 2.5, 3.52, house); box(1.6, 1.4, 0.14, '#8ec7dc', x, 2.5, 3.54, house); box(0.09, 1.4, 0.18, '#ffffff', x, 2.5, 3.55, house); });
  for (let i = 0; i < 6; i++) add(blob(0.55 + rnd() * 0.3, 1), greens[i % 5], -4 + i * 1.02, 0.4, 4.3, house);

  // Power lines on the right, close to the branches
  const pole = '#8a6a4c', wires = [];
  [-30, 30].forEach((z) => { const y = groundY(8.3); add(new T.CylinderGeometry(0.16, 0.22, 14, 8), mat(pole), 8.3, y + 7, z); box(2.6, 0.2, 0.2, pole, 8.3, y + 12.6, z); });
  [-1.1, 0, 1.1].forEach((dx) => {
    const mid = new T.Vector3(8.3 + dx, 7.9, 0), ends = [-30, 30].map((z) => new T.Vector3(8.3 + dx, 10.8, z));
    const curve = new T.QuadraticBezierCurve3(ends[0], mid, ends[1]);
    const w = add(new T.TubeGeometry(curve, 40, 0.045, 5), new T.MeshBasicMaterial({ color: col('#23302a') }));
    wires.push({ mesh: w, curve });
  });

  // Fence with a gate opening, along the right side
  const FX = 15, GATE = [6.6, 8.0];
  for (let z = -26; z < 30; z += 0.46) {
    if (z > GATE[0] - 0.1 && z < GATE[1] + 0.1) continue;
    box(0.1, 1.75 + rnd() * 0.05, 0.38, rnd() > 0.5 ? '#c89a66' : '#bd8d5a', FX, groundY(FX) + 0.87, z);
  }
  GATE.forEach((z) => box(0.28, 2.15, 0.28, '#8f6337', FX, groundY(FX) + 1.05, z));
  const door = box(1.3, 1.6, 0.09, '#d8ac78', FX + 0.68, groundY(FX) + 0.9, GATE[0]); door.rotation.y = 0.2;
  // The street behind it
  const street = add(new T.PlaneGeometry(9, 200), mat('#8b9296'), 25, groundY(25) + 0.09, 0); street.rotation.x = -Math.PI / 2; street.castShadow = false;
  for (let z = -60; z < 60; z += 6) { const m = add(new T.PlaneGeometry(0.2, 2.6), mat('#ffffff'), 25, groundY(25) + 0.12, z); m.rotation.x = -Math.PI / 2; m.castShadow = false; }

  // Background: garden bits, far trees, hills and clouds
  [[-5, 9], [-7.5, 12], [10.5, -9], [12.8, 13.5], [12.6, 0.4]].forEach(([x, z]) => add(blob(0.75 + rnd() * 0.4, 1), greens[Math.floor(rnd() * 5)], x, groundY(x) + 0.45, z));
  for (let i = 0; i < 54; i++) {
    const ang = i / 54 * Math.PI * 2, d = 44 + rnd() * 26, x = Math.cos(ang) * d, z = Math.sin(ang) * d, s = 2.4 + rnd() * 2;
    add(new T.CylinderGeometry(0.3, 0.4, 4, 6), bark, x, groundY(x) + 2, z).castShadow = false;
    add(blob(s, 1), greens[i % 5], x, groundY(x) + 4 + s * 0.6, z).castShadow = false;
  }
  for (let i = 0; i < 14; i++) {
    const ang = i / 14 * Math.PI * 2, h = add(new T.SphereGeometry(34, 14, 8), mat('#8fc59a'), Math.cos(ang) * 125, -22, Math.sin(ang) * 125);
    h.castShadow = h.receiveShadow = false;
  }
  const cloud = new T.MeshBasicMaterial({ color: col('#ffffff'), fog: false });
  for (let i = 0; i < 12; i++) {
    const ang = i * 0.55 + 0.2, d = 105, x = Math.cos(ang) * d, z = Math.sin(ang) * d, y = 38 + rnd() * 26;
    [0, 1, 2].forEach((k) => { const m = add(new T.SphereGeometry(4 + rnd() * 3, 12, 8), cloud, x + k * 5.5 * Math.sin(ang), y, z - k * 5.5 * Math.cos(ang)); m.scale.y = 0.55; m.castShadow = m.receiveShadow = false; });
  }

  // The office corner for the plant, far away from the yard
  const office = new T.Group(); office.position.set(1000, 0, 0); scene.add(office);
  box(40, 0.2, 24, '#b8946a', 0, -0.1, 4, office);
  box(40, 20, 0.2, '#cfc3b0', 0, 10, -3.2, office);
  box(4.4, 4.6, 0.12, '#ffffff', -3.4, 4.4, -3.05, office); box(4, 4.2, 0.16, '#7fbfe0', -3.4, 4.4, -3.03, office); box(0.12, 4.2, 0.2, '#ffffff', -3.4, 4.4, -3, office);
  box(4.6, 0.18, 2.2, '#8f6337', 4.6, 1.9, -1.6, office); [2.6, 6.6].forEach((x) => box(0.16, 1.9, 1.8, '#5d4028', x, 0.95, -1.6, office)); box(1.7, 1.1, 0.1, '#23302a', 4.6, 2.7, -1.9, office); box(0.3, 0.4, 0.2, '#23302a', 4.6, 2.1, -1.9, office);
  add(new T.CylinderGeometry(0.78, 0.55, 1.15, 28), mat('#ff6a2b', { flatShading: false }), 0, 0.58, 0, office);
  add(new T.CylinderGeometry(0.7, 0.7, 0.06, 28), mat('#4a3020'), 0, 1.14, 0, office);
  const leafShape = new T.Shape(); leafShape.moveTo(0, 0); leafShape.quadraticCurveTo(0.5, 0.45, 0, 1.35); leafShape.quadraticCurveTo(-0.5, 0.45, 0, 0);
  const leafGeo = new T.ShapeGeometry(leafShape, 10), lp = leafGeo.attributes.position;
  for (let i = 0; i < lp.count; i++) lp.setZ(i, -0.28 * lp.getY(i) ** 2 + 0.5 * Math.abs(lp.getX(i))); // bend and fold each leaf
  leafGeo.computeVertexNormals();
  for (let i = 0; i < 26; i++) {
    const up = i / 26, ang = i * 2.4, r = 0.12 + up * 0.1, y = 1.5 + up * 2;
    const stem = add(new T.CylinderGeometry(0.03, 0.045, y - 1.1, 6), mat('#5c8a3a'), Math.cos(ang) * r, 1.1 + (y - 1.1) / 2, Math.sin(ang) * r, office); stem.castShadow = false;
    const l = add(leafGeo, mat(['#3f8f3a', '#4f9f3f', '#2f7336', '#62ad45'][i % 4], { side: T.DoubleSide, flatShading: false }), Math.cos(ang) * r, y, Math.sin(ang) * r, office);
    l.rotation.set(1.15 - up * 0.85, Math.PI / 2 - ang, 0, 'YXZ'); l.scale.setScalar(1.15 - up * 0.35);
  }

  // What the app draws on top of the world once something is found
  const glow = (color, opacity = 1) => new T.MeshBasicMaterial({ color: col(color), fog: false, transparent: true, opacity, depthTest: false, side: T.DoubleSide });
  const marks = {};
  const mark = (id) => { const g = new T.Group(); g.visible = false; g.renderOrder = 9; scene.add(g); return (marks[id] = g); };
  const solid = (geo, m, x, y, z, g) => { const o = new T.Mesh(geo, m); o.position.set(x, y, z); o.renderOrder = 9; g.add(o); return o; };
  { const g = mark('size'), m = glow('#ffffff'), n = new T.Group(); n.position.set(5.9, 0, 3); g.add(n); // ruler beside the tree
    solid(new T.BoxGeometry(0.1, 15.6, 0.1), m, 0, 7.8, 0, n);
    for (let i = 0; i <= 10; i++) solid(new T.BoxGeometry(i % 5 ? 0.45 : 0.95, 0.1, 0.1), m, 0, i * 1.56, 0, n); }
  { const g = mark('wires'); wires.forEach((w) => solid(new T.TubeGeometry(w.curve, 40, 0.1, 6), glow('#ff6a2b'), 0, 0, 0, g)); }
  { const g = mark('under'), r = solid(new T.RingGeometry(6.4, 6.75, 72), glow('#ffffff', 0.95), 0, 0.12, 0, g), d = solid(new T.CircleGeometry(6.4, 72), glow('#ff6a2b', 0.26), 0, 0.1, 0, g); r.rotation.x = d.rotation.x = -Math.PI / 2; }
  { const g = mark('trunk'), r = solid(new T.TorusGeometry(0.52, 0.035, 8, 48), glow('#ff6a2b'), 0.12, 2.05, 0.95, g); r.scale.y = 1.35; }
  { const g = mark('gate'), m = glow('#ff6a2b'), y = groundY(FX) + 2.5, z = (GATE[0] + GATE[1]) / 2; // width bracket
    solid(new T.BoxGeometry(0.09, 0.09, 1.4), m, FX, y, z, g); GATE.forEach((e) => solid(new T.BoxGeometry(0.09, 0.5, 0.09), m, FX, y, e, g)); }
  { const g = mark('path'); // a dotted line on the grass, from the tree to the gate
    for (let i = 0; i < 14; i++) { const t = i / 13, x = 2.4 + 11.8 * t, o = solid(new T.CircleGeometry(0.27, 24), glow('#ff6a2b'), x, groundY(x) + 0.15, 1.6 + 5.6 * t, g); o.rotation.x = -Math.PI / 2; } }

  let W = 0, H = 0;
  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || (w === W && h === H)) return;
    W = w; H = h; renderer.setSize(w, h, false); camera.aspect = w / h;
  }
  const v = new T.Vector3();
  let shadowDone = false;
  return {
    camera, marks, groundY,
    // "lift" moves the picture up, so a sheet at the bottom doesn't hide the tree
    draw(lift, time) {
      resize();
      camera.setViewOffset(W, H, 0, lift * H, W, H);
      marks.path.children.forEach((o, i) => { o.material.opacity = 0.55 + 0.45 * Math.max(0, Math.sin(time * 4 - i * 0.7)); });
      renderer.render(scene, camera);
      if (!shadowDone) { renderer.shadowMap.autoUpdate = false; shadowDone = true; }
    },
    // Where a point in the yard lands on the screen
    toScreen(x, y, z) {
      v.set(x, y, z).applyMatrix4(camera.matrixWorldInverse);
      const front = v.z < 0;
      v.applyMatrix4(camera.projectionMatrix);
      return { x: (v.x + 1) / 2 * W, y: (1 - v.y) / 2 * H, front, w: W, h: H };
    },
  };
}
