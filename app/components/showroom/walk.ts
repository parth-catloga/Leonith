import gsap from "gsap";
import type * as T from "three";
import { buildOutside } from "./outside";
import { tilesBySize, type SizeKey, type Tile } from "./tiles";

// The walk-through of the showroom interior. The room is the same Blender
// model as the stills (scripts/showroom/interior.py), exported with its light
// baked in by scripts/showroom/interior_export.py. Everything here reads
// public/showroom/walk/manifest.json, which that script writes.

const ASSETS = "/showroom/walk";
const WALK_SPEED = 2.2;
const LOOK_SPEED = 0.0032;
const BODY = 0.3;
const EYE = 1.6;
// Just inside the doors, where the walk-in video ends (ENTER in
// scripts/showroom/exterior_concepts.py): the last frame and the first view
// here are the same.
const START: ViewPoint = { position: [0, EYE, -3], target: [0, 1.7, -13] };

type Vec3 = [number, number, number];
export type ViewPoint = { position: Vec3; target: Vec3 };
type Design = {
  size: SizeKey;
  name: string;
  texture: string;
  repeat: [number, number];
  offset: [number, number];
  tint: Vec3;
  roughness: number;
  spot?: Vec3 | null;
  // A decorative sample: clicking it shows its details where you stand.
  sample?: boolean;
};
type Surface = { color: Vec3; roughness: number; metalness: number; emission: Vec3; map?: string };
// A display that moves: for each of its designs, which parts turn (radians
// round the vertical, from where they were built) or slide (metres), and
// where to stand to see that design.
type Change = { node: string; rotation?: number; offset?: Vec3 };
type Mover = { poses: { changes: Change[]; view: ViewPoint }[] };
export type Manifest = {
  lightmaps: Record<"floor" | "shell" | "fixtures" | "slabs", number>;
  room: { minX: number; maxX: number; minZ: number; maxZ: number; height: number };
  start: ViewPoint;
  zones: Record<SizeKey, { anchor: Vec3; stand: ViewPoint }>;
  obstacles: [number, number, number, number][];
  designs: Record<string, Design>;
  materials: Record<string, Surface>;
  movers?: Partial<Record<SizeKey, Mover>>;
};

export type Selection = { size: SizeKey; index: number; tile: Tile } | null;

export type WalkCallbacks = {
  onProgress: (fraction: number) => void;
  onZone: (size: SizeKey | null) => void;
  onSelect: (selection: Selection) => void;
  onOpen: (tile: Tile) => void;
  onPose: (x: number, z: number, yaw: number) => void;
};

export type WalkApi = {
  manifest: Manifest;
  goToZone: (size: SizeKey) => void;
  select: (size: SizeKey, index: number) => void;
  step: (size: SizeKey, direction: 1 | -1) => void;
  // Back to just inside the doors, picking up from the walk-in video.
  enter: () => void;
  setMove: (x: number, y: number) => void;
  setActive: (active: boolean) => void;
  dispose: () => void;
};

export async function createWalk(host: HTMLElement, callbacks: WalkCallbacks): Promise<WalkApi> {
  const THREE = await import("three");
  const { GLTFLoader } = await import("three/examples/jsm/loaders/GLTFLoader.js");
  const { DRACOLoader } = await import("three/examples/jsm/loaders/DRACOLoader.js");
  const { HDRLoader } = await import("three/examples/jsm/loaders/HDRLoader.js");

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // --- Renderer, scene, camera --------------------------------------------
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
  // Same tone curve and exposure as the Blender stills (Khronos neutral, -1 stop).
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 0.5;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.domElement.className = "block h-full w-full";
  host.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0.75, 0.8, 0.86);
  const camera = new THREE.PerspectiveCamera(62, 1, 0.05, 900);
  camera.rotation.order = "YXZ";

  const disposables: { dispose: () => void }[] = [renderer];
  const keep = <D extends { dispose: () => void }>(item: D) => {
    disposables.push(item);
    return item;
  };

  // --- Loading ---------------------------------------------------------------
  const manager = new THREE.LoadingManager();
  manager.onProgress = (_url, loaded, total) => callbacks.onProgress(loaded / total);
  const textureLoader = new THREE.TextureLoader(manager);
  const loadTexture = async (url: string, srgb = true) => {
    const texture = keep(await textureLoader.loadAsync(url));
    if (srgb) texture.colorSpace = THREE.SRGBColorSpace;
    texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
    return texture;
  };

  const draco = keep(new DRACOLoader(manager));
  draco.setDecoderPath("/draco/");
  const gltfLoader = new GLTFLoader(manager);
  gltfLoader.setDRACOLoader(draco);

  const manifest = (await fetch(`${ASSETS}/manifest.json`).then((response) => response.json())) as Manifest;
  const groups = ["floor", "shell", "fixtures", "slabs"] as const;
  // Slab photos and the other images surfaces are covered in (wall plaster, oak).
  const textureNames = [
    ...new Set([
      ...Object.values(manifest.designs).map((design) => design.texture),
      ...Object.values(manifest.materials).flatMap((surface) => (surface.map ? [surface.map] : [])),
    ]),
  ];
  const [gltf, panorama, lightmapList, baseList] = await Promise.all([
    gltfLoader.loadAsync(`${ASSETS}/room.glb`),
    new HDRLoader(manager).loadAsync(`${ASSETS}/env.hdr`),
    // Lightmaps are stored as sRGB so the shadows keep their detail; the GPU decodes them.
    Promise.all(groups.map((name) => loadTexture(`${ASSETS}/lightmap-${name}.webp`))),
    Promise.all(textureNames.map((name) => loadTexture(name))),
  ]);
  const lightmaps = Object.fromEntries(groups.map((name, i) => [name, lightmapList[i]])) as Record<(typeof groups)[number], T.Texture>;
  for (const texture of lightmapList) {
    texture.channel = 1;
    texture.flipY = false;
    texture.needsUpdate = true;
  }
  const bases = Object.fromEntries(textureNames.map((name, i) => [name, baseList[i]])) as Record<string, T.Texture>;

  // The panorama was taken facing into the room (-z); three's equirect starts a quarter turn round.
  const envRotation = new THREE.Euler(0, Math.PI / 2, 0);
  keep(panorama);
  panorama.mapping = THREE.EquirectangularReflectionMapping;
  const pmrem = keep(new THREE.PMREMGenerator(renderer));
  scene.environment = keep(pmrem.fromEquirectangular(panorama).texture);
  scene.environmentRotation.copy(envRotation);
  // Outside the glass: the same path, lawn and terrace as the front view, then a
  // road and open fields. All real ground, so it moves with you as you walk.
  scene.add(await buildOutside(THREE, keep, loadTexture));

  // --- Materials ---------------------------------------------------------------
  // Lightmaps hold Blender's diffuse light divided by its scale; three divides
  // diffuse light by pi, so the intensity puts both back.
  const linear = (c: Vec3) => new THREE.Color().setRGB(c[0], c[1], c[2], THREE.LinearSRGBColorSpace);
  const cache = new Map<string, T.Material>();

  const designMaterial = (name: string, design: Design) => {
    const map = keep(bases[design.texture].clone());
    map.flipY = false;
    map.wrapS = map.wrapT = THREE.MirroredRepeatWrapping;
    // Blender maps uv * scale + location with v up; glTF's v runs down.
    map.repeat.set(design.repeat[0], design.repeat[1]);
    map.offset.set(design.offset[0], 1 - design.repeat[1] - design.offset[1]);
    map.needsUpdate = true;
    const glossy = design.roughness < 0.2;
    return new THREE.MeshStandardMaterial({
      name,
      map,
      color: linear(design.tint),
      roughness: glossy ? 0.08 : 0.5,
      envMapIntensity: glossy ? 0.9 : 0.4,
      lightMap: lightmaps.slabs,
      lightMapIntensity: Math.PI * manifest.lightmaps.slabs,
    });
  };

  const materialFor = (group: string, name: string): T.Material => {
    const id = `${group}:${name}`;
    const cached = cache.get(id);
    if (cached) return cached;
    const surface = manifest.materials[name];
    const color = linear(surface?.color ?? [0.5, 0.5, 0.5]);
    let material: T.Material;
    if (group === "slabs" && manifest.designs[name]) {
      material = designMaterial(name, manifest.designs[name]);
    } else if (group === "slabs" && (surface?.metalness ?? 0) > 0.5) {
      // Rails and hangers that move with their slab.
      material = new THREE.MeshStandardMaterial({ name, color, metalness: surface?.metalness ?? 1, roughness: surface?.roughness ?? 0.3, envMapIntensity: 1.4 });
    } else if (group === "floor" || group === "shell" || group === "fixtures" || group === "slabs") {
      let map: T.Texture | null = null;
      if (surface?.map) {
        map = keep(bases[surface.map].clone());
        map.wrapS = map.wrapT = THREE.RepeatWrapping;
        map.needsUpdate = true;
      }
      material = new THREE.MeshBasicMaterial({
        name,
        color,
        map,
        lightMap: lightmaps[group],
        lightMapIntensity: Math.PI * manifest.lightmaps[group],
      });
    } else if (group === "metal") {
      material = new THREE.MeshStandardMaterial({ name, color, metalness: surface?.metalness ?? 1, roughness: surface?.roughness ?? 0.3, envMapIntensity: 1.4 });
    } else if (group === "glow") {
      const [r, g, b] = surface?.emission ?? [4, 4, 4];
      material = new THREE.MeshBasicMaterial({ name, color: new THREE.Color().setRGB(r * 0.6, g * 0.6, b * 0.6, THREE.LinearSRGBColorSpace) });
    } else if (group === "glass") {
      material = new THREE.MeshPhysicalMaterial({ name, color: "#ffffff", transparent: true, opacity: 0.08, roughness: 0.05, depthWrite: false });
    } else {
      // Outside: porch and lawn in daylight.
      material = new THREE.MeshBasicMaterial({ name, color: color.multiplyScalar(3) });
    }
    cache.set(id, keep(material));
    return material;
  };

  const pickables: T.Mesh[] = [];
  const groupOf = (node: T.Object3D) => {
    for (let n: T.Object3D | null = node; n; n = n.parent) {
      // Moving slabs share the slabs lightmap.
      if (n.name.startsWith("Mover_")) return "slabs";
      if (["floor", "shell", "fixtures", "slabs", "metal", "glow", "glass", "outside"].includes(n.name)) return n.name;
    }
    return "fixtures";
  };
  gltf.scene.traverse((node) => {
    const mesh = node as T.Mesh;
    if (!mesh.isMesh) return;
    const source = mesh.material as T.Material;
    const group = groupOf(mesh);
    mesh.material = materialFor(group, source.name);
    source.dispose();
    keep(mesh.geometry);
    // The shopfront frames are drawn with the outside, to match the front view.
    if (group === "fixtures" || group === "metal") dropFront(mesh.geometry);
    if (group === "slabs" && manifest.designs[source.name]) {
      mesh.userData.design = source.name;
      pickables.push(mesh);
    }
    if (group === "glass") mesh.renderOrder = 2;
  });
  scene.add(gltf.scene);

  // --- Moving displays ------------------------------------------------------------
  // Node names arrive sanitised by the loader (spaces become underscores).
  const nodeNamed = (name: string) => gltf.scene.getObjectByName(THREE.PropertyBinding.sanitizeNodeName(name));
  const rest = new Map<T.Object3D, T.Vector3>();
  const moving = new Map<T.Object3D, gsap.core.Tween>();
  const pose = (size: SizeKey, index: number) => {
    const target = manifest.movers?.[size]?.poses[index];
    if (!target) return null;
    for (const change of target.changes) {
      const node = nodeNamed(change.node);
      if (!node) continue;
      if (!rest.has(node)) rest.set(node, node.position.clone());
      moving.get(node)?.kill();
      const vars: gsap.TweenVars = { duration: reduceMotion ? 0.01 : 1.2, ease: "power2.inOut" };
      if (change.rotation !== undefined) {
        // The nearest way round to the new angle.
        let angle = change.rotation;
        angle += Math.round((node.rotation.y - angle) / (2 * Math.PI)) * 2 * Math.PI;
        moving.set(node, gsap.to(node.rotation, { ...vars, y: angle }));
      } else if (change.offset) {
        const base = rest.get(node)!;
        moving.set(node, gsap.to(node.position, { ...vars, x: base.x + change.offset[0], y: base.y + change.offset[1], z: base.z + change.offset[2] }));
      }
    }
    return target.view;
  };

  // Tiles by design name.
  const tileOf = (design: Design) => {
    const list = tilesBySize(design.size);
    const index = list.findIndex((tile) => tile.name === design.name);
    return index < 0 ? null : { size: design.size, index, tile: list[index] };
  };
  const designFor = (size: SizeKey, index: number) => {
    const tile = tilesBySize(size)[index];
    return tile ? Object.values(manifest.designs).find((d) => !d.sample && d.size === size && d.name === tile.name) : undefined;
  };

  // --- Movement ------------------------------------------------------------------
  const room = manifest.room;
  const lookAngles = (view: ViewPoint) => {
    const [px, py, pz] = view.position;
    const [tx, ty, tz] = view.target;
    const dx = tx - px;
    const dz = tz - pz;
    return { yaw: Math.atan2(-dx, -dz), pitch: Math.atan2(ty - py, Math.hypot(dx, dz)) };
  };
  const player = { x: START.position[0], z: START.position[2], ...lookAngles(START) };

  const resolve = (x: number, z: number) => {
    x = Math.min(room.maxX - BODY, Math.max(room.minX + BODY, x));
    z = Math.min(room.maxZ - BODY, Math.max(room.minZ + BODY, z));
    for (let pass = 0; pass < 2; pass++) {
      for (const [minX, maxX, minZ, maxZ] of manifest.obstacles) {
        const cx = Math.min(maxX, Math.max(minX, x));
        const cz = Math.min(maxZ, Math.max(minZ, z));
        const dx = x - cx;
        const dz = z - cz;
        const distance = Math.hypot(dx, dz);
        if (distance >= BODY) continue;
        if (distance > 1e-6) {
          x = cx + (dx / distance) * BODY;
          z = cz + (dz / distance) * BODY;
        } else {
          const exits = [
            [minX - BODY - x, 0],
            [maxX + BODY - x, 0],
            [0, minZ - BODY - z],
            [0, maxZ + BODY - z],
          ].sort((a, b) => Math.abs(a[0] + a[1]) - Math.abs(b[0] + b[1]));
          x += exits[0][0];
          z += exits[0][1];
        }
      }
    }
    return { x, z };
  };

  let flight: gsap.core.Tween | null = null;
  const flyTo = (view: ViewPoint) => {
    flight?.kill();
    const goal = lookAngles(view);
    let yaw = goal.yaw;
    yaw += Math.round((player.yaw - yaw) / (2 * Math.PI)) * 2 * Math.PI;
    const distance = Math.hypot(view.position[0] - player.x, view.position[2] - player.z);
    flight = gsap.to(player, {
      x: view.position[0],
      z: view.position[2],
      yaw,
      pitch: goal.pitch,
      duration: reduceMotion ? 0.01 : Math.min(2.2, 0.6 + distance * 0.18),
      ease: "power2.inOut",
      onComplete: () => {
        flight = null;
      },
    });
  };

  const keys = new Set<string>();
  const joystick = { x: 0, y: 0 };
  let active = true;
  const onKeyDown = (event: KeyboardEvent) => {
    if (!active) return;
    if ((event.target as HTMLElement)?.closest?.("input, textarea, select, [role=dialog]")) return;
    const key = event.key.toLowerCase();
    if (["w", "a", "s", "d", "arrowup", "arrowdown", "arrowleft", "arrowright"].includes(key)) {
      keys.add(key);
      event.preventDefault();
    }
  };
  const onKeyUp = (event: KeyboardEvent) => keys.delete(event.key.toLowerCase());
  const onBlur = () => keys.clear();
  window.addEventListener("keydown", onKeyDown);
  window.addEventListener("keyup", onKeyUp);
  window.addEventListener("blur", onBlur);

  // --- Pointer: drag to look, click a tile to pick it ------------
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  const solid: T.Object3D[] = [];
  gltf.scene.traverse((node) => {
    if ((node as T.Mesh).isMesh && groupOf(node) !== "glass") solid.push(node);
  });
  let drag: { id: number; x: number; y: number; moved: boolean } | null = null;
  let current: Selection = null;

  const canvas = renderer.domElement;
  canvas.style.cursor = "grab";
  const cast = (event: PointerEvent) => {
    const rect = canvas.getBoundingClientRect();
    pointer.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    // The first thing in the way, so a tile behind a display can't be picked through it.
    return raycaster.intersectObjects(solid, false)[0];
  };
  const designHit = (hit: T.Intersection | undefined) => {
    const name = hit?.object.userData.design as string | undefined;
    return name ? manifest.designs[name] : undefined;
  };

  const choose = (size: SizeKey, index: number) => {
    const tile = tilesBySize(size)[index];
    if (!tile) return;
    current = { size, index, tile };
    callbacks.onSelect(current);
    // A moving display brings the design round or out, and you step to where it shows.
    const shown = pose(size, index);
    if (shown) {
      const [x, , z] = shown.position;
      const placed = resolve(x, z);
      flyTo({ position: [placed.x, EYE, placed.z], target: shown.target });
      return;
    }
    // Any other slab has its own default spot, straight in front of it.
    const spot = designFor(size, index)?.spot;
    const stand = spot && standFor(size, spot);
    if (!spot || !stand) return;
    const placed = resolve(stand[0], stand[1]);
    flyTo({ position: [placed.x, EYE, placed.z], target: [spot[0], Math.min(spot[1], EYE), spot[2]] });
  };

  const click = (event: PointerEvent) => {
    const hit = cast(event);
    const design = designHit(hit);
    if (design) {
      const picked = tileOf(design);
      if (!picked) return;
      // A sample on the walls or shelves: its details, without leaving your spot.
      if (design.sample) {
        callbacks.onOpen(picked.tile);
        return;
      }
      if (current && current.size === picked.size && current.index === picked.index) {
        callbacks.onOpen(current.tile);
        return;
      }
      choose(picked.size, picked.index);
    }
  };

  const onPointerDown = (event: PointerEvent) => {
    if (drag) return;
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY, moved: false };
    canvas.setPointerCapture(event.pointerId);
  };
  const onPointerMove = (event: PointerEvent) => {
    if (!drag || drag.id !== event.pointerId) {
      if (event.pointerType === "mouse" && !drag) canvas.style.cursor = designHit(cast(event)) ? "pointer" : "grab";
      return;
    }
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 5) return;
    drag.moved = true;
    flight?.kill();
    flight = null;
    const speed = event.pointerType === "touch" ? LOOK_SPEED * 1.3 : LOOK_SPEED;
    player.yaw += dx * speed;
    player.pitch = Math.max(-1.1, Math.min(1.1, player.pitch + dy * speed));
    drag.x = event.clientX;
    drag.y = event.clientY;
  };
  const onPointerUp = (event: PointerEvent) => {
    if (!drag || drag.id !== event.pointerId) return;
    const wasDrag = drag.moved;
    drag = null;
    if (!wasDrag) click(event);
  };
  canvas.addEventListener("pointerdown", onPointerDown);
  canvas.addEventListener("pointermove", onPointerMove);
  canvas.addEventListener("pointerup", onPointerUp);
  canvas.addEventListener("pointercancel", onPointerUp);

  // 1 while the view still matches the walk-in video, easing to 0.
  const opening = { video: 0 };

  // --- Resize ------------------------------------------------------------------
  const resize = () => {
    const { clientWidth, clientHeight } = host;
    renderer.setSize(clientWidth, clientHeight, false);
    camera.aspect = clientWidth / Math.max(1, clientHeight);
    const normal = camera.aspect < 0.8 ? 74 : 62;
    // The walk-in video covers the screen, so a wide window crops its top and
    // bottom: start from that tighter view and open out to the usual one.
    // Upright screens have their own 6:13 video, which ends at 74 degrees.
    const tan =
      camera.aspect <= 1
        ? 0.7536 * Math.min(1, 6 / 13 / camera.aspect)
        : (1.0682 * 0.5625) / Math.max(1, (camera.aspect * 9) / 16);
    const video = (Math.atan(tan) * 360) / Math.PI;
    camera.fov = normal + (video - normal) * opening.video;
    camera.updateProjectionMatrix();
  };
  const observer = new ResizeObserver(resize);
  observer.observe(host);
  resize();

  // --- Frame loop -----------------------------------------------------------------
  const timer = new THREE.Timer();
  let zone: SizeKey | null = null;
  let poseTimer = 0;
  let frame = 0;

  // The display you're near and looking towards: close and straight ahead wins.
  const nearestZone = () => {
    let best: SizeKey | null = null;
    let bestScore = Infinity;
    const fx = -Math.sin(player.yaw);
    const fz = -Math.cos(player.yaw);
    for (const [key, info] of Object.entries(manifest.zones) as [SizeKey, Manifest["zones"][SizeKey]][]) {
      const dx = info.anchor[0] - player.x;
      const dz = info.anchor[2] - player.z;
      const d = Math.hypot(dx, dz);
      if (d > 6.5) continue;
      const angle = Math.acos(Math.max(-1, Math.min(1, (dx * fx + dz * fz) / Math.max(d, 1e-6))));
      if (angle > 1.1 && d > 2) continue;
      const score = d * (1 + angle * 1.5);
      if (score < bestScore) {
        bestScore = score;
        best = key;
      }
    }
    return best;
  };

  const tick = (time?: number) => {
    frame = requestAnimationFrame(tick);
    timer.update(time);
    const dt = Math.min(timer.getDelta(), 0.05);
    if (!active) return;

    let forward = joystick.y;
    let strafe = joystick.x;
    if (keys.has("w") || keys.has("arrowup")) forward += 1;
    if (keys.has("s") || keys.has("arrowdown")) forward -= 1;
    if (keys.has("d")) strafe += 1;
    if (keys.has("a")) strafe -= 1;
    if (keys.has("arrowleft")) player.yaw += 1.8 * dt;
    if (keys.has("arrowright")) player.yaw -= 1.8 * dt;

    if (forward || strafe) {
      flight?.kill();
      flight = null;
      const length = Math.max(1, Math.hypot(forward, strafe));
      const step = (WALK_SPEED * dt) / length;
      const sin = Math.sin(player.yaw);
      const cos = Math.cos(player.yaw);
      const next = resolve(player.x + (-sin * forward + cos * strafe) * step, player.z + (-cos * forward - sin * strafe) * step);
      player.x = next.x;
      player.z = next.z;
    }

    camera.position.set(player.x, EYE, player.z);
    camera.rotation.set(player.pitch, player.yaw, 0);
    renderer.render(scene, camera);

    const nextZone = nearestZone();
    if (nextZone !== zone) {
      zone = nextZone;
      callbacks.onZone(zone);
    }
    poseTimer += dt;
    if (poseTimer > 0.1) {
      poseTimer = 0;
      callbacks.onPose(player.x, player.z, player.yaw);
    }
  };

  // Compile everything before the first frame shows, so walking in doesn't stutter.
  camera.position.set(player.x, EYE, player.z);
  camera.rotation.set(player.pitch, player.yaw, 0);
  await renderer.compileAsync(scene, camera);
  renderer.render(scene, camera);
  tick();

  const api: WalkApi = {
    manifest,
    goToZone: (size) => {
      current = null;
      callbacks.onSelect(null);
      flyTo(manifest.zones[size].stand);
    },
    select: (size, index) => choose(size, index),
    step: (size, direction) => {
      const count = tilesBySize(size).length;
      const index = current && current.size === size ? (current.index + direction + count) % count : 0;
      choose(size, index);
    },
    enter: () => {
      flight?.kill();
      flight = null;
      current = null;
      callbacks.onSelect(null);
      Object.assign(player, { x: START.position[0], z: START.position[2] }, lookAngles(START));
      gsap.killTweensOf(opening);
      opening.video = reduceMotion ? 0 : 1;
      resize();
      // Wait out the fade from the video, so the two never show at different zooms.
      gsap.to(opening, { video: 0, duration: reduceMotion ? 0 : 1.6, delay: reduceMotion ? 0 : 1.4, ease: "power2.inOut", onUpdate: resize });
    },
    setMove: (x, y) => {
      joystick.x = x;
      joystick.y = y;
    },
    setActive: (value) => {
      active = value;
      if (!value) keys.clear();
    },
    dispose: () => {
      cancelAnimationFrame(frame);
      flight?.kill();
      gsap.killTweensOf(opening);
      for (const tween of moving.values()) tween.kill();
      observer.disconnect();
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", onBlur);
      canvas.removeEventListener("pointerdown", onPointerDown);
      canvas.removeEventListener("pointermove", onPointerMove);
      canvas.removeEventListener("pointerup", onPointerUp);
      canvas.removeEventListener("pointercancel", onPointerUp);
      for (const item of disposables) item.dispose();
      canvas.remove();
    },
  };
  return api;
}

// The default spot for a slab that doesn't move: straight in front of it, far
// enough back to see it whole.
function standFor(size: SizeKey, [x, , z]: Vec3): [number, number] | null {
  if (size === "1200x2400") return [x < -10 ? x + 2.5 : x < -7.05 ? x - 2.5 : x + 2.85, z];
  if (size === "800x3200") return [x < 4.4 ? x - 2.7 : x + 2.7, z];
  return null;
}

// Takes the parts in front of the room (z beyond the wall) out of a mesh.
function dropFront(geometry: T.BufferGeometry) {
  const index = geometry.getIndex();
  if (!index) return;
  const position = geometry.getAttribute("position");
  const kept: number[] = [];
  for (let i = 0; i < index.count; i += 3) {
    const corners = [index.getX(i), index.getX(i + 1), index.getX(i + 2)];
    if (corners.some((corner) => position.getZ(corner) < -1.98)) kept.push(...corners);
  }
  if (kept.length < index.count) geometry.setIndex(kept);
}
