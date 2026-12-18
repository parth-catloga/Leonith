import type * as T from "three";

// What you see through the shopfront from inside: the same marble path, lawn,
// terrace and plaster entrance as the front view, then a road, and open grass
// to the horizon. The ground pictures are rendered straight down from the
// exterior model in the same daylight (outside_ground in
// scripts/showroom/exterior_concepts.py), so the colours match that view.
//
// x runs along the front and z out of the doors (Blender's -y); the glass is at
// z = -2. The room's floor is 0, a step above the ground.

const ASSETS = "/showroom/outside";
const GROUND = -0.25;
const ROAD = { from: 20.2, to: 28.6, tile: 12 };
const HAZE = [0.8, 0.885, 0.95] as const;        // the sky at the horizon, as shown on screen
const WINDOWS = [
  { x0: -10.4, x1: -5.9, panes: 3, door: false },
  { x0: -4.3, x1: 4.3, panes: 4, door: true },
];

type Keep = <D extends { dispose: () => void }>(item: D) => D;

// The pictures already hold final screen colours, so nothing here is tone mapped.
const haze = /* glsl */ `
  const vec3 HAZE = vec3(${HAZE.join(", ")});
  vec3 show(vec3 shown, float away) {
    float far = 1.0 - exp(-max(away - 30.0, 0.0) / 210.0);
    return pow(mix(shown, HAZE, far * 0.92), vec3(2.2));
  }
`;

export async function buildOutside(THREE: typeof import("three"), keep: Keep, loadTexture: (url: string) => Promise<T.Texture>) {
  const group = new THREE.Group();
  group.name = "outside-view";
  const [sky, lawn, path, terrace, road, pool] = await Promise.all(
    ["sky", "lawn", "path", "terrace", "road", "pool"].map((name) => loadTexture(`${ASSETS}/${name}.webp`)),
  );
  lawn.wrapS = lawn.wrapT = THREE.MirroredRepeatWrapping;
  road.wrapS = THREE.MirroredRepeatWrapping;

  // --- Sky: a half dome in front of the glass, always centred on you ------------
  const dome = new THREE.Mesh(
    keep(new THREE.SphereGeometry(50, 48, 24)),
    keep(
      new THREE.ShaderMaterial({
        uniforms: { map: { value: sky } },
        side: THREE.BackSide,
        depthTest: false,
        depthWrite: false,
        toneMapped: false,
        vertexShader: `varying vec3 dir; void main() { dir = position; gl_Position = projectionMatrix * viewMatrix * vec4(position + cameraPosition, 1.0); }`,
        // The picture covers 180 degrees across and 70 up from the horizon.
        fragmentShader: `
          uniform sampler2D map; varying vec3 dir;
          void main() {
            vec3 d = normalize(dir);
            vec2 uv = vec2(0.5 - atan(d.x, max(d.z, 1e-4)) / 3.14159265, degrees(asin(clamp(d.y, -1.0, 1.0))) / 70.0);
            gl_FragColor = vec4(texture2D(map, clamp(uv, 0.002, 0.998)).rgb, 1.0);
            #include <colorspace_fragment>
          }`,
      }),
    ),
  );
  dome.frustumCulled = false;
  dome.renderOrder = -30;
  group.add(dome);

  // --- Ground ------------------------------------------------------------------
  // Painted in order before the room, each over the last whatever its depth:
  // the pieces are centimetres apart, too close to sort far away. They still
  // leave their depth, so grass behind a marble edge is hidden by it.
  let order = -29;
  const lay = (geometry: T.BufferGeometry, material: T.Material, y: number) => {
    material.depthFunc = THREE.AlwaysDepth;
    const mesh = new THREE.Mesh(keep(geometry), keep(material));
    mesh.position.y = y;
    mesh.renderOrder = order++;
    group.add(mesh);
    return mesh;
  };
  const flat = (x0: number, x1: number, z0: number, z1: number) => {
    const geometry = new THREE.PlaneGeometry(x1 - x0, z1 - z0);
    geometry.rotateX(-Math.PI / 2);
    geometry.translate((x0 + x1) / 2, 0, (z0 + z1) / 2);
    return geometry;
  };
  const picture = (map: T.Texture) =>
    new THREE.ShaderMaterial({
      uniforms: { map: { value: map } },
      toneMapped: false,
      vertexShader: `varying vec2 at; varying vec3 ray;
        void main() { at = uv; vec4 p = modelViewMatrix * vec4(position, 1.0); ray = p.xyz; gl_Position = projectionMatrix * p; }`,
      fragmentShader: `uniform sampler2D map; varying vec2 at; varying vec3 ray; ${haze}
        void main() { gl_FragColor = vec4(show(pow(texture2D(map, at).rgb, vec3(1.0 / 2.2)), length(ray)), 1.0);
          #include <colorspace_fragment>
        }`,
    });

  // Grass everywhere: one 10 m render, mirrored, with a second turned copy and
  // slow patches of light and dark so no repeat shows out in the fields.
  const grassGround = new THREE.ShaderMaterial({
    uniforms: { map: { value: lawn } },
    toneMapped: false,
    vertexShader: `varying vec3 spot; varying vec3 ray;
      void main() { spot = position; vec4 p = modelViewMatrix * vec4(position, 1.0); ray = p.xyz; gl_Position = projectionMatrix * p; }`,
    fragmentShader: `uniform sampler2D map; varying vec3 spot; varying vec3 ray; ${haze}
      float rand(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
        return mix(mix(rand(i), rand(i + vec2(1, 0)), f.x), mix(rand(i + vec2(0, 1)), rand(i + vec2(1, 1)), f.x), f.y); }
      void main() {
        float away = length(ray);   // per pixel: these triangles are hundreds of metres long
        vec2 p = spot.xz;
        vec3 a = texture2D(map, p / 10.0).rgb;
        vec3 b = texture2D(map, mat2(0.8, 0.6, -0.6, 0.8) * p / 13.0).rgb;
        vec3 c = pow(mix(a, b, smoothstep(0.35, 0.65, noise(p / 7.0))), vec3(1.0 / 2.2));
        float patches = noise(p / 38.0) * 0.6 + noise(p / 11.0) * 0.4;
        // Seen low and from afar, sunlit blade tips hide the shade between them.
        float low = smoothstep(6.0, 45.0, away);
        c = mix(c, vec3(0.37, 0.45, 0.12), low * 0.65) * (0.86 + 0.28 * patches);
        gl_FragColor = vec4(show(c, away), 1.0);
        #include <colorspace_fragment>
      }`,
  });
  lay(flat(-700, 700, -2, 800), grassGround, GROUND);

  // The road runs past the end of the path.
  const strip = flat(-240, 240, ROAD.from, ROAD.to);
  const across = strip.getAttribute("uv") as T.BufferAttribute;
  for (let i = 0; i < across.count; i++) across.setX(i, (across.getX(i) * 480) / ROAD.tile);
  lay(strip, picture(road), GROUND + 0.03);
  // A picture covering x0..x1, z0..z1, laid over just part of that.
  type Area = [x0: number, x1: number, z0: number, z1: number];
  const place = (map: T.Texture, [px0, px1, pz0, pz1]: Area, part: Area, y: number) => {
    const geometry = flat(...part);
    const uv = geometry.getAttribute("uv") as T.BufferAttribute;
    const at = geometry.getAttribute("position");
    for (let i = 0; i < uv.count; i++) uv.setXY(i, (at.getX(i) - px0) / (px1 - px0), 1 - (at.getZ(i) - pz0) / (pz1 - pz0));
    lay(geometry, picture(map), y);
  };
  place(pool, [7.6, 17.1, 1.4, 7.95], [7.7, 17.1, 2.85, 7.9], GROUND + 0.05);
  // The water mirrors the sky, more the lower you look across it.
  lay(
    flat(8.0, 17, 3.2, 7.6),
    new THREE.ShaderMaterial({
      toneMapped: false,
      vertexShader: `varying vec3 ray; void main() { vec4 p = modelMatrix * vec4(position, 1.0); ray = p.xyz - cameraPosition; gl_Position = projectionMatrix * viewMatrix * p; }`,
      fragmentShader: `varying vec3 ray;
        void main() {
          float mirror = 0.12 + 0.8 * pow(1.0 - abs(normalize(ray).y), 4.0);
          gl_FragColor = vec4(pow(mix(vec3(0.1, 0.24, 0.3), vec3(0.72, 0.84, 0.95), mirror), vec3(2.2)), 1.0);
          #include <colorspace_fragment>
        }`,
    }),
    GROUND + 0.05,
  );
  place(path, [-2.75, 2.75, 2.6, 20.3], [-2.5, 2.5, 2.65, 19.96], GROUND + 0.09);
  place(terrace, [-11.6, 11.6, -2, 2.7], [-11.5, 11.5, -2, 2.6], -0.005);

  // --- Grass blades -------------------------------------------------------------
  buildGrass(THREE, keep, group);
  buildFront(THREE, keep, group);
  return group;
}

// Real blades over the ground picture, in tufts, drawn in patches so only the
// ones in view cost anything.
function buildGrass(THREE: typeof import("three"), keep: Keep, group: T.Group) {
  const light = window.matchMedia("(pointer: coarse)").matches ? 0.35 : 1;
  let seed = 7;
  const random = () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };

  // One tuft: a dozen arched, tapering blades. `bend` is how far along the
  // blade a corner is; `side` pushes it out to the blade's width.
  const BLADES = 12;
  const root: number[] = [];
  const blade: number[] = [];
  const corner: number[] = [];
  const index: number[] = [];
  for (let b = 0; b < BLADES; b++) {
    const x = (random() - 0.5) * 0.2;
    const z = (random() - 0.5) * 0.2;
    const turn = random() * Math.PI * 2;
    const lean = 0.15 + random() * 0.6;
    const height = 0.6 + random() * 0.5;
    const first = root.length / 3;
    for (const [side, along] of [[-1, 0], [1, 0], [-0.75, 0.55], [0.75, 0.55], [0, 1]]) {
      root.push(x, 0, z);
      blade.push(turn, lean, height);
      corner.push(side, along);
    }
    index.push(first, first + 1, first + 2, first + 1, first + 3, first + 2, first + 2, first + 3, first + 4);
  }
  const shared = {
    position: new THREE.Float32BufferAttribute(root, 3),
    blade: new THREE.Float32BufferAttribute(blade, 3),
    corner: new THREE.Float32BufferAttribute(corner, 2),
  };
  const material = keep(
    new THREE.ShaderMaterial({
      side: THREE.DoubleSide,
      toneMapped: false,
      vertexShader: `
        attribute vec3 blade; attribute vec2 corner; attribute vec4 tuft; attribute float shade;
        varying float up; varying float tone; varying float away;
        void main() {
          float c = cos(tuft.z), s = sin(tuft.z);
          vec3 base = vec3(tuft.x, ${GROUND.toFixed(2)}, tuft.y) + vec3(c * position.x - s * position.z, 0.0, s * position.x + c * position.z) * tuft.w;
          float turn = blade.x + tuft.z, t = corner.y, height = 0.13 * blade.z * tuft.w;
          vec3 world = base + vec3(cos(turn) * blade.y * t * t, t * (1.0 - 0.25 * blade.y * t), sin(turn) * blade.y * t * t) * height;
          vec4 view = viewMatrix * vec4(world, 1.0);
          away = length(view.xyz);
          // Never thinner than about a pixel, so far blades don't shimmer.
          view.x += corner.x * max(0.0035 * tuft.w, away * 0.00055);
          up = t; tone = shade;
          gl_Position = projectionMatrix * view;
        }`,
      fragmentShader: `varying float up; varying float tone; varying float away; ${haze}
        void main() {
          vec3 c = mix(vec3(0.13, 0.17, 0.02), mix(vec3(0.33, 0.42, 0.09), vec3(0.49, 0.55, 0.18), tone), smoothstep(0.0, 1.0, up));
          gl_FragColor = vec4(show(c, away), 1.0);
          #include <colorspace_fragment>
        }`,
    }),
  );

  const patch = (tufts: number[], x: number, z: number, radius: number) => {
    if (!tufts.length) return;
    const geometry = keep(new THREE.InstancedBufferGeometry());
    geometry.setIndex(index);
    for (const [name, attribute] of Object.entries(shared)) geometry.setAttribute(name, attribute);
    const count = tufts.length / 4;
    geometry.setAttribute("tuft", new THREE.InstancedBufferAttribute(new Float32Array(tufts), 4));
    geometry.setAttribute("shade", new THREE.InstancedBufferAttribute(Float32Array.from({ length: count }, random), 1));
    geometry.instanceCount = count;
    geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(x, 0, z), radius);
    const mesh = new THREE.Mesh(geometry, material);
    group.add(mesh);
  };

  // Where grass grows, as in the exterior model: not on the terrace, path, pool or road.
  const grows = (x: number, z: number) => {
    if (Math.abs(x) < 11.6 && z < 2.7) return false;
    if (Math.abs(x) < 2.52 && z < 20) return false;
    if (x > 7.5 && x < 17.2 && z > 1.4 && z < 8) return false;
    return z < ROAD.from - 0.05 || z > ROAD.to + 0.05;
  };
  const CELL = 6;
  for (let z0 = 2.6; z0 < 75; z0 += CELL) {
    for (let x0 = -78; x0 < 78; x0 += CELL) {
      const x = x0 + CELL / 2;
      const z = z0 + CELL / 2;
      // Thick by the glass, sparser and larger further out.
      const away = Math.hypot(Math.max(Math.abs(x) - 8, 0), z);
      const thick = away < 12 ? 70 : away < 24 ? 38 : away < 42 ? 12 : 5;
      const size = away < 24 ? 1 : away < 42 ? 1.35 : 1.8;
      const tufts: number[] = [];
      for (let k = 0; k < thick * CELL * CELL * light; k++) {
        const px = x0 + random() * CELL;
        const pz = z0 + random() * CELL;
        if (grows(px, pz)) tufts.push(px, pz, random() * 6.283, size * (0.75 + random() * 0.5));
      }
      patch(tufts, x, z, CELL);
    }
  }
  // Short grass in the zigzag joints of the path.
  const joints: number[] = [];
  for (let row = 0; row < 8; row++) {
    const middle = 3.6 + row * 2.2;
    const seam = row % 2 ? 0.6 : -0.6;
    for (let k = 0; k < 90 * light; k++) joints.push((random() - 0.5) * 4.9, middle + 1.1 + (random() - 0.5) * 0.16, random() * 6.283, 0.85 + random() * 0.35);
    for (let k = 0; k < 34 * light; k++) joints.push(seam, middle + (random() - 0.5) * 1.8, random() * 6.283, 0.8 + random() * 0.3);
  }
  patch(joints, 0, 11, 11);
}

// The entrance around the glass: aluminium frames like the front view's, the
// plaster sides with their rounded corner, and the ceiling of the recess.
function buildFront(THREE: typeof import("three"), keep: Keep, group: T.Group) {
  const paint = (r: number, g: number, b: number) => new THREE.Color().setRGB(r / 255, g / 255, b / 255, THREE.SRGBColorSpace);
  const inside = keep(new THREE.MeshBasicMaterial({ color: paint(126, 130, 134), toneMapped: false }));
  const edge = keep(new THREE.MeshBasicMaterial({ color: paint(178, 184, 190), toneMapped: false }));
  const frame = (x0: number, x1: number, y0: number, y1: number, depth = 0.12, z = -1.84) => {
    // Box sides: +x, -x, top, bottom, outside, and the side facing the room.
    const mesh = new THREE.Mesh(keep(new THREE.BoxGeometry(x1 - x0, y1 - y0, depth)), [edge, edge, edge, inside, edge, inside]);
    mesh.position.set((x0 + x1) / 2, (y0 + y1) / 2, z);
    group.add(mesh);
  };
  const TOP = 3.6;
  const TRANSOM = 2.61;
  for (const { x0, x1, panes, door } of WINDOWS) {
    frame(x0, x1, 0, 0.12);
    frame(x0, x1, TOP - 0.1, TOP);
    frame(x0, x1, TRANSOM - 0.035, TRANSOM + 0.035);
    for (let i = 0; i <= panes; i++) {
      const x = x0 + ((x1 - x0) * i) / panes;
      frame(x - 0.042, x + 0.042, 0, TOP, 0.125);
    }
    if (door) for (const x of [-0.12, 0.12]) frame(x - 0.014, x + 0.014, 0.4, 1.8, 0.04, -1.94);
  }

  // Plaster, lit from the same side as the exterior.
  // `faces` is the way the wall looks along x: 1 right, -1 left.
  const wall = (faces: 1 | -1, points: [number, number][]) => {
    const position: number[] = [];
    const color: number[] = [];
    const index: number[] = [];
    points.forEach(([x, z], i) => {
      const [ax, az] = points[Math.max(0, i - 1)];
      const [bx, bz] = points[Math.min(points.length - 1, i + 1)];
      const length = Math.hypot(bx - ax, bz - az);
      const nx = (Math.abs(bz - az) / length) * faces;
      const nz = Math.abs(bx - ax) / length;
      const sun = Math.max(0, nx * -0.5 + nz * 0.86);
      const tone = paint(0, 0, 0).lerpColors(paint(142, 125, 103), paint(206, 186, 157), Math.min(1, sun * 1.1));
      for (const y of [GROUND, TOP]) {
        position.push(x, y, z);
        color.push(tone.r, tone.g, tone.b);
      }
      if (i) index.push(2 * i - 2, 2 * i - 1, 2 * i, 2 * i, 2 * i - 1, 2 * i + 1);
    });
    const geometry = keep(new THREE.BufferGeometry());
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(position, 3));
    geometry.setAttribute("color", new THREE.Float32BufferAttribute(color, 3));
    geometry.setIndex(index);
    group.add(new THREE.Mesh(geometry, plaster));
  };
  const plaster = keep(new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide, toneMapped: false }));
  const rounded = (x: number, towards: 1 | -1): [number, number][] => [
    [x, -1.7],
    ...Array.from({ length: 17 }, (_, i): [number, number] => {
      const angle = (i / 16) * (Math.PI / 2);
      return [x + towards * 1.6 * (1 - Math.cos(angle)), -1.6 + 1.6 * Math.sin(angle)];
    }),
  ];
  wall(1, rounded(-4.3, -1));
  wall(-1, rounded(4.3, 1));
  wall(1, [[-10.4, -1.7], [-10.4, 0]]);
  wall(-1, [[-5.9, -1.7], [-5.9, 0]]);
  const soffit = new THREE.Mesh(
    keep(new THREE.PlaneGeometry(22, 1.75)),
    keep(new THREE.MeshBasicMaterial({ color: paint(96, 82, 65), side: THREE.DoubleSide, toneMapped: false })),
  );
  soffit.rotation.x = Math.PI / 2;
  soffit.position.set(0, TOP, -0.85);
  group.add(soffit);
}
