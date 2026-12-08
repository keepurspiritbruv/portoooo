import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createCharacter } from './character';
import { createHeroDeskLamp } from './desk-lamp';
import { createRoom, createContactDesk } from './room';
import { cylinder, createPalette } from './geometry';
import { loadBlenderAssets, type LoadedCharacter } from './glb-loader';
import { poseJoint, poseJointQuat, solveTwoBoneArm } from './rig.ts';
import {
  aboutAccessoryFade,
  aboutScanProgress,
  aboutStageExitFade,
  clamp,
  contactSceneFade,
  heroRoomOpacity,
  PAUSED_HERO_ABOUT_HANDOFF,
  pausedAboutFade,
  pausedHeroFade,
  scanOpacity,
  scanRingFade,
  smooth,
} from './scene-math';
import { isSmoothScrollDriving, subscribeFrameTick } from '../../utils/smoothScrollBus';
import { createSceneFallback } from './scene-fallback';

type Options = {
  paused: boolean;
  reducedMotion: boolean;
  theme: 'light' | 'dark';
  onToggleTheme: () => void;
};
type Stage = 'hero' | 'about' | 'contact' | 'none';
export type SceneController = { setOptions(options: Options): void; dispose(): void };
type Slot = { stage: Exclude<Stage, 'none'>; element: HTMLElement; rect: DOMRect; docTop: number };

export function createScene(host: HTMLDivElement, initialOptions: Options): SceneController {
  let options = initialOptions;
  let disposed = false;
  let failed = false;
  let renderer: THREE.WebGLRenderer;
  let fallback: ReturnType<typeof createSceneFallback> | undefined;

  function showFallback() {
    failed = true;
    fallback = createSceneFallback(host, options);
  }

  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  } catch {
    showFallback();
    return fallback!;
  }

  host.dataset.webgl = 'ready';
  renderer.domElement.setAttribute('aria-hidden', 'true');
  renderer.domElement.style.pointerEvents = 'none';
  host.append(renderer.domElement);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.06;

  const style = getComputedStyle(document.documentElement);
  const color = (name: string, fallback: string) => style.getPropertyValue(name).trim() || fallback;
  const { colors, disposeTextures } = createPalette(color('--portfolio-blue', '#2C4983'), color('--portfolio-blue-soft', '#E8EFF9'), color('--portfolio-stage-dark', '#0B162C'));
  let loadedAssets: Awaited<ReturnType<typeof loadBlenderAssets>> | null = null;
  let assetsApplied = false;
  const scene = new THREE.Scene();

  // Studio IBL soft GI matching Pixar/Blender clay studio lighting
  const pmrem = new THREE.PMREMGenerator(renderer);
  const roomEnv = new RoomEnvironment();
  const envRT = pmrem.fromScene(roomEnv, 0.04);
  roomEnv.dispose();
  scene.environment = envRT.texture;
  scene.environmentIntensity = 0.74;

  const camera = new THREE.OrthographicCamera(-6, 6, 4, -4, 0.1, 80);
  camera.position.set(7, 5.2, 9);
  camera.lookAt(0, 1.35, 0);
  camera.updateMatrixWorld();
  const cameraRight = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
  const cameraUp = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);
  const frontAngle = Math.atan2(camera.position.x, camera.position.z);

  const hemi = new THREE.HemisphereLight('#ffffff', '#DCE6F5', 0.95);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight('#fffcf8', 1.55);
  sun.position.set(-4.0, 8.5, 6.2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, { left: -7, right: 7, top: 7, bottom: -6, near: 0.5, far: 30 });
  sun.shadow.normalBias = 0.025;
  sun.shadow.bias = -0.0002;
  scene.add(sun);

  const fill = new THREE.DirectionalLight('#E6F0FF', 0.78);
  fill.position.set(7.5, 4.5, 7.0);
  scene.add(fill);

  const rimLight = new THREE.DirectionalLight('#9BC8FF', 0.55);
  rimLight.position.set(0.5, 5.5, -6.5);
  scene.add(rimLight);

  const underDeskGlow = new THREE.PointLight('#74A4F4', 1.55, 4.5, 1.6);
  underDeskGlow.position.set(-1.0, 0.55, -0.25);

  const studio = new THREE.Group();
  scene.add(studio);
  studio.add(underDeskGlow);

  // Instant procedural stage while Blender .glb assets load asynchronously
  let room: THREE.Group = createRoom(colors);
  let contact: THREE.Group = createContactDesk(colors);
  let person: LoadedCharacter = createCharacter(colors);
  const deskLamp = createHeroDeskLamp();
  room.add(deskLamp.group);
  studio.add(room, contact, person.character);

  // Dark About circular floor disc + luminous icy-blue edge halo & sweeping scan ring (User Image #1)
  const platform = new THREE.Group();
  studio.add(platform);
  const platformMat = new THREE.MeshStandardMaterial({ color: '#112242', roughness: 0.72, metalness: 0.08 });
  cylinder(platform, 1.02, 1.06, 0.055, [0, -0.04, 0], platformMat);
  const haloMat = new THREE.MeshStandardMaterial({ color: '#9BD2FF', emissive: '#6EB8FF', emissiveIntensity: 1.5, roughness: 0.25 });
  const platformHalo = new THREE.Mesh(new THREE.TorusGeometry(1.16, 0.018, 10, 80), haloMat);
  platformHalo.rotation.x = Math.PI / 2;
  platformHalo.position.y = -0.01;
  platform.add(platformHalo);

  const scanMat = new THREE.MeshStandardMaterial({
    color: '#A5DAFF',
    emissive: '#7AC4FF',
    emissiveIntensity: 1.85,
    roughness: 0.2,
    transparent: true,
    depthWrite: false,
  });
  const scan = new THREE.Mesh(new THREE.TorusGeometry(0.72, 0.014, 10, 80), scanMat);
  scan.rotation.x = Math.PI / 2;
  platform.add(scan);

  const headHaloMat = new THREE.MeshStandardMaterial({
    color: '#FFF1BE',
    emissive: '#F6D981',
    emissiveIntensity: 1.2,
    roughness: 0.3,
    transparent: true,
    depthWrite: false,
  });
  const headHalo = new THREE.Mesh(new THREE.TorusGeometry(0.27, 0.014, 10, 64), headHaloMat);
  headHalo.rotation.x = Math.PI / 2;
  headHalo.visible = false;
  studio.add(headHalo);

  const heroHandTargets = [new THREE.Vector3(-0.62, 1.152, -0.56), new THREE.Vector3(-0.64, 1.148, 0.08)];
  let roomMaterials: THREE.MeshStandardMaterial[] = [];
  let roomSurfaces: THREE.Mesh[] = [];
  function bindRoom(targetRoom: THREE.Group) {
    roomMaterials = [];
    roomSurfaces = [];
    targetRoom.updateWorldMatrix(true, true);
    ['Mouse', 'Keyboard'].forEach((name, i) => {
      const marker = targetRoom.getObjectByName(`${name}Contact`);
      const prop = targetRoom.getObjectByName(name);
      if (marker) targetRoom.worldToLocal(marker.getWorldPosition(heroHandTargets[i]));
      else if (prop) {
        const bounds = new THREE.Box3().setFromObject(prop);
        bounds.getCenter(heroHandTargets[i]);
        heroHandTargets[i].y = bounds.max.y;
        targetRoom.worldToLocal(heroHandTargets[i]);
      }
    });
    targetRoom.traverse((node) => {
      if (node.userData.isDeskLamp || !(node instanceof THREE.Mesh)) return;
      node.material = (node.material as THREE.MeshStandardMaterial).clone();
      node.material.userData.roomOpacity = node.material.opacity;
      node.material.userData.roomTransparent = node.material.transparent;
      node.material.userData.roomDepthWrite = node.material.depthWrite;
      roomMaterials.push(node.material as THREE.MeshStandardMaterial);
      roomSurfaces.push(node);
    });
  }
  bindRoom(room);

  function disposeGroup(root: THREE.Object3D) {
    const geoms = new Set<THREE.BufferGeometry>();
    const mats = new Set<THREE.Material>();
    root.traverse((n) => {
      if (!(n instanceof THREE.Mesh)) return;
      geoms.add(n.geometry);
      for (const m of Array.isArray(n.material) ? n.material : [n.material]) mats.add(m);
    });
    for (const g of geoms) g.dispose();
    for (const m of mats) m.dispose();
  }

  function applyLoadedAssets() {
    if (!loadedAssets || assetsApplied) return;
    room.remove(deskLamp.group);
    studio.remove(room, contact, person.character);
    disposeGroup(room);
    disposeGroup(contact);
    disposeGroup(person.character);
    person = loadedAssets.person;
    room = loadedAssets.room;
    contact = loadedAssets.contact;
    bindRoom(room);
    room.add(deskLamp.group);
    studio.add(room, contact, person.character);
    assetsApplied = true;
    host.dataset.assets = 'ready';
    prewarmShaders();
  }

  function prewarmShaders() {
    if (disposed || failed) return;
    const prevRoomVis = room.visible;
    const prevContactVis = contact.visible;
    const prevPlatformVis = platform.visible;
    const prevScanVis = scan.visible;
    const prevHaloVis = headHalo.visible;
    const prevBrainVis = person.brain.visible;
    const prevCharVis = person.character.visible;

    try {
      room.visible = true;
      contact.visible = true;
      platform.visible = true;
      scan.visible = true;
      headHalo.visible = true;
      person.character.visible = true;
      person.brain.visible = true;

      deskLamp.setFade(0.5);
      deskLamp.setLit(false, 0.5);
      applyRoomFade(0.5);
      applyPlatformFade(0.5);
      applyHaloFade(0.5);
      applyScanRingFade(0.5);
      person.scan(0.45, true);
      renderer.compile(scene, camera);

      deskLamp.setFade(1);
      deskLamp.setLit(options.theme === 'light', 1);
      applyRoomFade(1);
      applyPlatformFade(1);
      applyHaloFade(1);
      applyScanRingFade(1);
      person.scan(1, false);
      renderer.compile(scene, camera);
    } finally {
      room.visible = prevRoomVis;
      contact.visible = prevContactVis;
      platform.visible = prevPlatformVis;
      platform.scale.setScalar(1);
      scan.visible = prevScanVis;
      scan.scale.setScalar(1);
      headHalo.visible = prevHaloVis;
      headHalo.scale.setScalar(1);
      person.brain.visible = prevBrainVis;
      person.character.visible = prevCharVis;
      shadowDirty = true;
      dirty = true;
    }
  }

  host.dataset.assets = 'loading';
  void loadBlenderAssets()
    .then((loaded) => {
      if (disposed || failed) {
        loaded.dispose();
        return;
      }
      loadedAssets = loaded;
      if (options.paused) host.dataset.assets = 'pending';
      else applyLoadedAssets();
      requestRender();
    })
    .catch(() => {
      // Retain procedural geometry silently if GLB assets cannot be fetched
      if (!disposed && !failed) host.dataset.assets = 'procedural';
    });

  let slots: Slot[] = [];
  let active: Stage = 'none';
  let raf = 0;
  let previous = 0;
  let time = 0;
  let frameCount = 0;
  let pointerX = 0;
  let pointerY = 0;
  let gazeX = 0;
  let gazeY = 0;
  let hoveringCharacter = false;
  let hoveringLamp = false;
  let dirty = true;
  let shadowDirty = true;
  let shadowFrameTick = 0;
  let currentOpacity = 1;
  let currentHostAlpha = 1;
  let lastHostOpacityStr = '';
  let dampedProgress = 0;
  let dampedRoomAlpha = 1;
  let dampedAboutProgress = 0;
  let dampedAboutExit = 1;
  let dampedContactAlpha = 1;
  let prevComposeStage: Stage = 'none';
  let measuredAboutRect: DOMRect | null = null;
  let cachedAboutEl: HTMLElement | null = null;
  let lastHostVisibility = '';
  let lastAboutScanning = '';
  let lastAboutScanProgress = '';
  const lastDataset: Record<string, string> = {};
  const finePointer = matchMedia('(hover: hover) and (pointer: fine)');
  const raycaster = new THREE.Raycaster();
  const pointerNdc = new THREE.Vector2();
  const tmpVecA = new THREE.Vector3();
  const tmpVecB = new THREE.Vector3();
  const tmpVecC = new THREE.Vector3();
  const heroPositionTmp = new THREE.Vector3();
  const aboutPositionTmp = new THREE.Vector3();
  const lowerRestDirTmp = new THREE.Vector3();
  const tmpQuatA = new THREE.Quaternion();
  const tmpQuatB = new THREE.Quaternion();
  const tmpQuatC = new THREE.Quaternion();
  const tmpQuatD = new THREE.Quaternion();
  const tmpEuler = new THREE.Euler();
  const downAxis = new THREE.Vector3(0, -1, 0);
  const poleR = new THREE.Vector3(-0.65, -0.55, -0.60);
  const poleL = new THREE.Vector3(0.65, -0.55, -0.60);
  let viewportWidth = 0;
  let viewportHeight = 0;

  function getAboutEl(): HTMLElement | null {
    if (!cachedAboutEl || !cachedAboutEl.isConnected) {
      cachedAboutEl = document.getElementById('about');
    }
    return cachedAboutEl;
  }

  function setHostOpacity(alpha: number) {
    currentHostAlpha = clamp(alpha);
    const str = currentHostAlpha >= 0.999 ? '1' : currentHostAlpha <= 0.001 ? '0' : currentHostAlpha.toFixed(4);
    if (lastHostOpacityStr !== str) {
      lastHostOpacityStr = str;
      host.style.opacity = str;
    }
  }

  function setDatasetIfChanged(key: string, value: string) {
    if (lastDataset[key] === value) return;
    lastDataset[key] = value;
    host.dataset[key] = value;
  }

  function setAboutState(el: HTMLElement | null, scanning: string, scanProg: string) {
    if (!el) return;
    if (lastAboutScanning !== scanning) {
      lastAboutScanning = scanning;
      el.dataset.scanning = scanning;
    }
    if (lastAboutScanProgress !== scanProg) {
      lastAboutScanProgress = scanProg;
      el.style.setProperty('--about-scan-progress', scanProg);
    }
  }

  const lightingPresets = {
    day: {
      hemiSky: new THREE.Color('#ffffff'),
      hemiGround: new THREE.Color('#DCE6F5'),
      hemiIntensity: 0.95,
      sunColor: new THREE.Color('#fffcf8'),
      sunIntensity: 1.55,
      fillColor: new THREE.Color('#E6F0FF'),
      fillIntensity: 0.78,
      rimColor: new THREE.Color('#9BC8FF'),
      rimIntensity: 0.55,
      env: 0.74,
      exposure: 1.06,
    },
    night: {
      hemiSky: new THREE.Color('#84A8E0'),
      hemiGround: new THREE.Color('#132240'),
      hemiIntensity: 0.56,
      sunColor: new THREE.Color('#C8DCFF'),
      sunIntensity: 0.80,
      fillColor: new THREE.Color('#5B8AD8'),
      fillIntensity: 0.50,
      rimColor: new THREE.Color('#82B9FF'),
      rimIntensity: 0.68,
      env: 0.36,
      exposure: 0.98,
    },
    about: {
      hemiSky: new THREE.Color('#ffffff'),
      hemiGround: new THREE.Color('#DCE6F5'),
      hemiIntensity: 0.92,
      sunColor: new THREE.Color('#fffcf8'),
      sunIntensity: 1.50,
      fillColor: new THREE.Color('#E6F0FF'),
      fillIntensity: 0.80,
      rimColor: new THREE.Color('#9BC8FF'),
      rimIntensity: 0.62,
      env: 0.72,
      exposure: 1.05,
    },
  };

  function applySceneLighting(stage: Stage, dark: boolean, aboutMix: number) {
    const base = dark ? lightingPresets.night : lightingPresets.day;
    const about = lightingPresets.about;
    const t = stage === 'contact' ? 0 : clamp(aboutMix);
    hemi.color.copy(base.hemiSky).lerp(about.hemiSky, t);
    hemi.groundColor.copy(base.hemiGround).lerp(about.hemiGround, t);
    hemi.intensity = THREE.MathUtils.lerp(base.hemiIntensity, about.hemiIntensity, t);
    sun.color.copy(base.sunColor).lerp(about.sunColor, t);
    sun.intensity = THREE.MathUtils.lerp(base.sunIntensity, about.sunIntensity, t);
    fill.color.copy(base.fillColor).lerp(about.fillColor, t);
    fill.intensity = THREE.MathUtils.lerp(base.fillIntensity, about.fillIntensity, t);
    rimLight.color.copy(base.rimColor).lerp(about.rimColor, t);
    rimLight.intensity = THREE.MathUtils.lerp(base.rimIntensity, about.rimIntensity, t);
    scene.environmentIntensity = THREE.MathUtils.lerp(base.env, about.env, t);
    renderer.toneMappingExposure = THREE.MathUtils.lerp(base.exposure, about.exposure, t);
  }

  function applyRoomFade(alpha: number) {
    const fading = alpha < 0.995;
    roomMaterials.forEach((mat) => {
      const transparent = fading || Boolean(mat.userData.roomTransparent);
      if (mat.transparent !== transparent) {
        mat.transparent = transparent;
        mat.needsUpdate = true;
      }
      mat.opacity = mat.userData.roomOpacity * alpha;
      mat.depthWrite = !fading && Boolean(mat.userData.roomDepthWrite);
    });
    roomSurfaces.forEach((mesh) => {
      mesh.castShadow = alpha > 0.98;
    });
  }

  function applyPlatformFade(alpha: number) {
    const transparent = alpha < 0.995;
    for (const mat of [platformMat, haloMat]) {
      if (mat.transparent !== transparent) {
        mat.transparent = transparent;
        mat.needsUpdate = true;
      }
      mat.opacity = alpha;
      mat.depthWrite = !transparent;
    }
  }

  function applyHaloFade(alpha: number) {
    headHaloMat.opacity = alpha;
    headHalo.visible = alpha > 0.005;
    headHalo.scale.setScalar(0.82 + 0.18 * alpha);
  }

  function applyScanRingFade(alpha: number) {
    scanMat.opacity = alpha;
    scan.visible = alpha > 0.005;
    scan.scale.setScalar(0.92 + 0.08 * alpha);
  }

  function setHoveringCharacter(next: boolean) {
    if (hoveringCharacter === next) return;
    hoveringCharacter = next;
    window.dispatchEvent(new CustomEvent('portfolio:character-hover', { detail: { hovering: next } }));
  }

  function clearLampHover() {
    if (!hoveringLamp) return;
    hoveringLamp = false;
    deskLamp.setHovered(false);
    document.body.style.cursor = '';
  }

  function isObjectVisible(obj: THREE.Object3D | null) {
    let cur = obj;
    while (cur) {
      if (!cur.visible) return false;
      cur = cur.parent;
    }
    return true;
  }

  function hitHeroLamp(event: MouseEvent | PointerEvent) {
    if (disposed || failed || active !== 'hero' || !room.visible || currentHostAlpha <= 0.15 || viewportWidth <= 0 || viewportHeight <= 0) return false;
    if (event.target instanceof Element && event.target.closest('a, button, nav, dialog')) return false;
    if (!isObjectVisible(deskLamp.hitTarget)) return false;
    studio.updateMatrixWorld(true);
    pointerNdc.set((event.clientX / viewportWidth) * 2 - 1, -(event.clientY / viewportHeight) * 2 + 1);
    raycaster.setFromCamera(pointerNdc, camera);
    return raycaster.intersectObject(deskLamp.hitTarget, false).length > 0;
  }

  function measure() {
    measuredAboutRect = getAboutEl()?.getBoundingClientRect() ?? null;
    slots = (['hero', 'about', 'contact'] as const).flatMap((stage) => {
      const element = document.querySelector<HTMLElement>(`[data-scene-slot="${stage}"]`);
      if (!element) return [];
      const rect = element.getBoundingClientRect();
      return [{ stage, element, rect, docTop: rect.top + window.scrollY }];
    });
    const staticMode = options.paused || options.reducedMotion;
    if (staticMode) {
      const heroSlot = slots.find((slot) => slot.stage === 'hero');
      const aboutSlot = slots.find((slot) => slot.stage === 'about');
      const handoffY = innerHeight * PAUSED_HERO_ABOUT_HANDOFF;
      const aboutTop = measuredAboutRect?.top ?? aboutSlot?.rect.top ?? Infinity;
      const aboutBottom = measuredAboutRect?.bottom ?? aboutSlot?.rect.bottom ?? -Infinity;

      if (
        heroSlot &&
        heroSlot.rect.bottom > 0 &&
        heroSlot.rect.top < innerHeight &&
        heroSlot.rect.width > 0 &&
        heroSlot.rect.height > 0 &&
        aboutTop > handoffY
      ) {
        active = 'hero';
        return;
      }
      if (
        aboutSlot &&
        aboutSlot.rect.bottom > 0 &&
        aboutTop <= handoffY &&
        aboutBottom > 0 &&
        aboutSlot.rect.width > 0 &&
        aboutSlot.rect.height > 0
      ) {
        active = 'about';
        return;
      }
    }
    const visible = slots.filter((slot) => slot.rect.bottom > 0 && slot.rect.top < innerHeight && slot.rect.width > 0 && slot.rect.height > 0);
    visible.sort((a, b) => {
      const area = (slot: Slot) => Math.min(slot.rect.bottom, innerHeight) - Math.max(slot.rect.top, 0);
      return area(b) - area(a);
    });
    active = visible[0]?.stage ?? 'none';
  }

  function resize() {
    viewportWidth = innerWidth;
    viewportHeight = innerHeight;
    const height = 8.2;
    camera.left = (-height * viewportWidth) / viewportHeight / 2;
    camera.right = -camera.left;
    camera.top = height / 2;
    camera.bottom = -height / 2;
    camera.updateProjectionMatrix();
    renderer.setSize(viewportWidth, viewportHeight);
    shadowDirty = true;
    dirty = true;
  }

  function place(slot: Slot, stage: Stage) {
    const worldPerPixel = 8.2 / viewportHeight;
    const mobileAbout = stage === 'about' && viewportWidth < 768;
    const width = stage === 'hero' ? 7.35 : stage === 'contact' ? 5.8 : 2.5;
    const height = stage === 'hero' ? 5.9 : stage === 'contact' ? 3.6 : 3.7;
    const scale = Math.max(0.1, Math.min((slot.rect.width * worldPerPixel) / width, (slot.rect.height * worldPerPixel) / height)) * (mobileAbout ? 0.8 : 1);
    studio.scale.setScalar(scale);
    const x = (slot.rect.left + slot.rect.width / 2 - viewportWidth / 2) * worldPerPixel;
    const y = (viewportHeight / 2 - slot.rect.top - slot.rect.height / 2) * worldPerPixel;
    studio.position.set(0, 1.35, 0).addScaledVector(cameraRight, x).addScaledVector(cameraUp, y);
    studio.position.y -= (stage === 'hero' ? 1.66 : mobileAbout ? 1.85 : stage === 'about' ? 1.4 : 1.25) * scale;
    if (stage === 'contact') studio.position.addScaledVector(cameraRight, -0.08 * scale);
  }

  function compose(delta = 0) {
    const slot = slots.find((s) => s.stage === active);
    if (!slot) return;
    const stage = active;
    const staticMode = options.paused || options.reducedMotion;
    const dark = options.theme === 'dark';
    const lit = !dark;

    const heroSlot = slots.find((s) => s.stage === 'hero');
    const aboutSlot = slots.find((s) => s.stage === 'about');
    const aboutEl = getAboutEl();
    const aboutRect = measuredAboutRect;
    const aboutDocTop = aboutRect ? aboutRect.top + window.scrollY : aboutSlot?.docTop ?? Infinity;

    let progress = 0;
    let seated = 0;
    let opacity = 1;
    let aboutProgress = 0;
    let haloAlpha = 0;
    let hostAlpha = 1;

    if (staticMode) {
      place(slot, stage);
      applySceneLighting(stage, dark, stage === 'about' ? 1 : 0);

      if (stage === 'hero') {
        const heroFade = pausedHeroFade(
          aboutRect?.top ?? aboutSlot?.rect.top ?? heroSlot?.rect.bottom ?? viewportHeight,
          viewportHeight,
        );
        room.visible = true;
        room.position.y = 0;
        room.scale.setScalar(1);
        underDeskGlow.visible = true;
        underDeskGlow.intensity = dark ? 2.2 : 1.55;
        contact.visible = false;
        platform.visible = false;
        platform.scale.setScalar(1);
        applyHaloFade(0);
        applyScanRingFade(0);
        applyRoomFade(1);
        deskLamp.setFade(1);
        deskLamp.setLit(lit, 1);
        seated = 1;
        opacity = heroFade;
        hostAlpha = heroFade;
      } else if (stage === 'about') {
        const aboutFade = pausedAboutFade(
          aboutRect?.top ?? aboutSlot?.rect.top ?? 0,
          viewportHeight,
          aboutRect?.bottom,
        );
        room.visible = false;
        underDeskGlow.visible = false;
        contact.visible = false;
        applyHaloFade(0);
        applyScanRingFade(0);
        person.brain.visible = false;
        platform.visible = true;
        platform.scale.setScalar(1);
        applyPlatformFade(1);
        deskLamp.setFade(0);
        deskLamp.setLit(lit, 0);
        seated = 0;
        opacity = aboutFade;
        hostAlpha = aboutFade;
      } else {
        const contactFade = contactSceneFade(slot.rect.top, slot.rect.bottom, viewportHeight);
        room.visible = false;
        underDeskGlow.visible = false;
        contact.visible = true;
        platform.visible = false;
        platform.scale.setScalar(1);
        applyHaloFade(0);
        applyScanRingFade(0);
        deskLamp.setFade(0);
        deskLamp.setLit(lit, 0);
        seated = 0;
        opacity = contactFade;
        hostAlpha = contactFade;
      }

      person.scan(1, false);
      setHostOpacity(hostAlpha);
      setAboutState(aboutEl, 'false', '0.0000');
      prevComposeStage = stage;
    } else {
      place(slot, stage);

      const targetProgress = smooth((window.scrollY - aboutDocTop + viewportHeight * 0.9) / (viewportHeight * 0.8));
      const targetRoomAlpha = stage === 'contact' ? 0 : heroRoomOpacity(window.scrollY, viewportHeight);
      const targetAboutProgress = stage === 'about'
        ? aboutScanProgress(window.scrollY, aboutDocTop, aboutRect?.height ?? viewportHeight, viewportHeight)
        : 0;
      const targetAboutExit = stage === 'about' && aboutRect
        ? aboutStageExitFade(aboutRect.bottom, viewportHeight)
        : 1;
      const targetContactAlpha = stage === 'contact'
        ? contactSceneFade(slot.rect.top, slot.rect.bottom, viewportHeight)
        : 1;

      const snapOnStageEdge = (stage === 'contact') !== (prevComposeStage === 'contact') || prevComposeStage === 'none';
      const smoothScalar = (current: number, target: number) => {
        if (delta <= 0 || snapOnStageEdge || Math.abs(target - current) > 0.65) return target;
        const follow = 1 - Math.exp(-Math.min(delta, 0.05) * 16);
        return current + (target - current) * follow;
      };

      dampedProgress = smoothScalar(dampedProgress, targetProgress);
      dampedRoomAlpha = smoothScalar(dampedRoomAlpha, targetRoomAlpha);
      dampedAboutProgress = smoothScalar(dampedAboutProgress, targetAboutProgress);
      dampedAboutExit = smoothScalar(dampedAboutExit, targetAboutExit);
      dampedContactAlpha = smoothScalar(dampedContactAlpha, targetContactAlpha);
      prevComposeStage = stage;

      progress = dampedProgress;
      aboutProgress = dampedAboutProgress;

      if (stage !== 'contact' && heroSlot && aboutSlot) {
        place(heroSlot, 'hero');
        heroPositionTmp.copy(studio.position);
        const heroScale = studio.scale.x;
        place(aboutSlot, 'about');
        aboutPositionTmp.copy(studio.position);
        studio.position.lerpVectors(heroPositionTmp, aboutPositionTmp, progress);
        studio.scale.setScalar(THREE.MathUtils.lerp(heroScale, studio.scale.x, progress));
      }

      applySceneLighting(stage, dark, stage === 'contact' ? 0 : progress);

      const roomAlpha = dampedRoomAlpha;
      room.position.y = (1 - roomAlpha) * 0.14;
      room.scale.setScalar(0.96 + roomAlpha * 0.04);
      room.visible = stage !== 'contact' && roomAlpha > 0.005;
      underDeskGlow.visible = stage !== 'contact' && roomAlpha > 0.15;
      underDeskGlow.intensity = (dark ? 2.2 : 1.55) * roomAlpha;
      contact.visible = stage === 'contact';

      const platformAlpha = stage === 'about' ? aboutAccessoryFade(progress, 0.48, 0.36) : 0;
      platform.visible = platformAlpha > 0.005;
      platform.scale.setScalar(0.86 + 0.14 * platformAlpha);
      applyPlatformFade(platformAlpha);

      applyRoomFade(roomAlpha);
      deskLamp.setFade(roomAlpha);
      deskLamp.setLit(lit, roomAlpha);

      seated = stage === 'contact' ? 0 : 1 - progress;
      haloAlpha = stage === 'about' ? aboutAccessoryFade(progress, 0.56, 0.32) : 0;
      applyHaloFade(haloAlpha);

      opacity = scanOpacity(aboutProgress, false);
      person.scan(opacity, true);

      scan.position.y = 0.15 + aboutProgress * 2.35;
      const scanAlpha = stage === 'about' ? scanRingFade(aboutProgress) : 0;
      applyScanRingFade(scanAlpha);

      hostAlpha = stage === 'contact' ? dampedContactAlpha : stage === 'about' ? dampedAboutExit : 1;
      if (stage === 'contact') {
        studio.position.y -= (1 - hostAlpha) * 0.16 * studio.scale.x;
      }
      setHostOpacity(hostAlpha);
      setAboutState(aboutEl, String(scan.visible), aboutProgress.toFixed(4));
    }
    currentOpacity = opacity;

    if (stage !== 'hero' || !room.visible) {
      clearLampHover();
      setHoveringCharacter(false);
    }

    const standing = 1 - seated;
    const breath = staticMode ? 0 : Math.sin(time * 1.45);
    const breathY = breath * 0.012 * standing;

    const follows = !staticMode && stage === 'contact' && finePointer.matches;
    if (staticMode || stage !== 'contact') {
      gazeX = 0;
      gazeY = 0;
    } else {
      const blend = 1 - Math.exp(-Math.max(delta, 0.016) * 7);
      gazeX += ((follows ? pointerX * 0.36 : 0) - gazeX) * blend;
      gazeY += ((follows ? clamp(pointerY, -0.5, 0.7) * -0.15 : 0) - gazeY) * blend;
    }

    if (stage === 'contact') {
      person.character.position.set(-2.35, breathY, 0.12);
    } else {
      person.character.position.set(-0.06 * seated, -0.30 * seated + breathY, -0.20 * seated);
    }
    person.character.rotation.y = stage === 'contact' ? frontAngle : THREE.MathUtils.lerp(-Math.PI / 2, frontAngle, standing);
    headHalo.position.copy(person.character.position);
    headHalo.position.y += 2.72 + (staticMode ? 0 : (1 - haloAlpha) * 0.16);

    const bodyPitch = 0.10 * seated + (staticMode ? 0 : breath * 0.02 * standing);
    const bodyYaw =
      (staticMode ? 0 : Math.sin(time * 0.52) * 0.05 * standing) +
      (stage === 'contact' ? gazeX * 0.16 : 0);
    const bodyRoll =
      (staticMode ? 0 : Math.sin(time * 0.78) * 0.032 * standing) -
      (stage === 'contact' ? gazeX * 0.045 : 0);
    poseJoint(person.rest, person.body, bodyPitch, bodyYaw, bodyRoll);

    const kneeRelax = staticMode ? 0 : (0.04 + breath * 0.01) * standing;
    person.legs.forEach(({ leg, shin }, i) => {
      poseJoint(person.rest, leg, -1.22 * seated - kneeRelax * (i === 0 ? 1.2 : 0.6));
      poseJoint(person.rest, shin, 1.22 * seated + kneeRelax * (i === 0 ? 2.0 : 1.0));
    });

    const headPitch =
      stage === 'contact'
        ? gazeY
        : staticMode
          ? 0
          : Math.sin(time * 1.18) * 0.04 * standing;
    const headYaw =
      stage === 'contact'
        ? gazeX
        : staticMode
          ? 0
          : THREE.MathUtils.lerp(Math.sin(time * 0.48) * 0.09, Math.sin(time * 0.62) * 0.11, standing);
    const headRoll =
      stage === 'contact'
        ? staticMode
          ? 0
          : Math.sin(time * 0.65) * 0.025
        : staticMode
          ? 0
          : Math.sin(time * 0.84) * 0.048 * standing;
    poseJoint(person.rest, person.head, headPitch, headYaw, headRoll);

    for (const eye of person.eyes) {
      const bx = typeof eye.userData.baseX === 'number' ? eye.userData.baseX : Math.sign(eye.position.x) * 0.2;
      const by = typeof eye.userData.baseY === 'number' ? eye.userData.baseY : 0.015;
      eye.position.x = bx + (follows ? pointerX * 0.014 : 0);
      eye.position.y = by + (follows ? clamp(pointerY, -0.5, 0.7) * 0.01 : 0);
    }

    const activeMotion = !staticMode;
    const ikWeight = stage === 'contact' ? 0 : smooth(clamp(seated * 1.15 - 0.15));
    let invBodyInStudio: THREE.Quaternion | null = null;
    if (ikWeight > 0.001) {
      studio.updateMatrixWorld(true);
      tmpQuatA.setFromEuler(tmpEuler.set(bodyPitch, bodyYaw, bodyRoll));
      invBodyInStudio = tmpQuatB.copy(person.character.quaternion).multiply(tmpQuatA).invert();
    }

    person.arms.forEach(({ arm, forearm }, i) => {
      const idleArmX = -0.02 + (staticMode ? 0 : Math.sin(time * 1.45 + i * 0.7) * 0.025 * standing);
      const idleArmZ = (i ? 1 : -1) * 0.055 * standing;
      const idleForeX = -0.06 + (staticMode ? 0 : Math.sin(time * 1.45 - 0.6 + i * 0.9) * 0.03 * standing);
      const idleForeZ = (i ? -1 : 1) * 0.02 * standing;

      tmpQuatC.setFromEuler(tmpEuler.set(idleArmX, 0, idleArmZ));
      tmpQuatD.setFromEuler(tmpEuler.set(idleForeX, 0, idleForeZ));

      if (ikWeight > 0.001 && invBodyInStudio) {
        arm.getWorldPosition(tmpVecA);
        studio.worldToLocal(tmpVecA);
        tmpVecB.copy(heroHandTargets[i]);
        studio.worldToLocal(room.localToWorld(tmpVecB));
        if (activeMotion) {
          if (i === 0) tmpVecB.z += Math.sin(time * 2.1) * 0.006;
          else tmpVecB.y += Math.sin(time * 7.5 + 1.2) * 0.008;
        }
        tmpVecB.sub(tmpVecA).applyQuaternion(invBodyInStudio);
        const reach = person.armReach?.[i] ?? { l1: 0.34, l2: 0.36 };
        const side = i === 0 ? -1 : 1;
        tmpQuatA.setFromAxisAngle(downAxis, side * 0.65);
        const lowerRestDirection = reach.lowerRestDirection
          ? lowerRestDirTmp.copy(reach.lowerRestDirection).applyQuaternion(tmpQuatA)
          : undefined;
        const sol = solveTwoBoneArm(tmpVecC.set(0, 0, 0), tmpVecB, reach.l1, reach.l2, i === 0 ? poleR : poleL, lowerRestDirection);
        sol.lowerQuat.multiply(tmpQuatA);
        tmpQuatC.slerp(sol.upperQuat, ikWeight);
        tmpQuatD.slerp(sol.lowerQuat, ikWeight);
      }

      poseJointQuat(person.rest, arm, tmpQuatC);
      poseJointQuat(person.rest, forearm, tmpQuatD);
    });

    setDatasetIfChanged('stage', stage);
    setDatasetIfChanged('scanOpacity', opacity.toFixed(4));
    setDatasetIfChanged('brainVisible', String(person.brain.visible));
    setDatasetIfChanged('haloVisible', String(headHalo.visible));
    setDatasetIfChanged('headYaw', gazeX.toFixed(4));
    setDatasetIfChanged('lampLit', String(lit));
    setDatasetIfChanged('theme', options.theme);
  }

  function draw(animatedFrame = false) {
    if (disposed || failed) return;
    const shadowsActive =
      active !== 'none' &&
      !(active === 'about' && !options.paused && !options.reducedMotion && currentOpacity < 0.98);
    if (shadowsActive) {
      if (shadowDirty || (animatedFrame && active !== 'about' && (shadowFrameTick++ & 1) === 0)) {
        renderer.shadowMap.needsUpdate = true;
        shadowDirty = false;
      } else {
        renderer.shadowMap.needsUpdate = false;
      }
    } else {
      renderer.shadowMap.needsUpdate = false;
    }
    renderer.render(scene, camera);
    host.dataset.frameCount = String(++frameCount);
  }

  function shouldAnimate() {
    return !disposed && !failed && !options.paused && !options.reducedMotion && !document.hidden && active !== 'none';
  }

  function scheduleStandaloneFrame() {
    if (disposed || failed || isSmoothScrollDriving() || raf || document.hidden) return;
    raf = requestAnimationFrame(standaloneTick);
  }

  function stepFrame(now: number, fromExternalTick: boolean) {
    if (disposed || failed) return;
    if (viewportWidth !== innerWidth || viewportHeight !== innerHeight) resize();
    if (!dirty && !shouldAnimate()) return;

    measure();
    const visible = !document.hidden && active !== 'none';
    setDatasetIfChanged('theme', options.theme);
    setDatasetIfChanged('lampLit', String(options.theme === 'light'));

    if (!visible) {
      setHostOpacity(0);
      if (lastHostVisibility !== 'hidden') {
        lastHostVisibility = 'hidden';
        host.style.visibility = 'hidden';
      }
      clearLampHover();
      setHoveringCharacter(false);
      setDatasetIfChanged('stage', active);
      prevComposeStage = active;
      previous = 0;
      dirty = false;
      if (!fromExternalTick) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
      return;
    }

    if (shouldAnimate()) {
      const activeDelta = previous ? Math.max(0, (now - previous) / 1000) : 0;
      const delta = Math.min(activeDelta, 0.05);
      previous = now;
      time += delta;
      compose(activeDelta);
      const nextVis = currentHostAlpha > 0.002 ? 'visible' : 'hidden';
      if (lastHostVisibility !== nextVis) {
        lastHostVisibility = nextVis;
        host.style.visibility = nextVis;
      }
      draw(true);
    } else {
      previous = 0;
      compose(0);
      const nextVis = currentHostAlpha > 0.002 ? 'visible' : 'hidden';
      if (lastHostVisibility !== nextVis) {
        lastHostVisibility = nextVis;
        host.style.visibility = nextVis;
      }
      draw(false);
    }
    dirty = false;
  }

  function standaloneTick(now: number) {
    raf = 0;
    if (isSmoothScrollDriving()) return;
    stepFrame(now, false);
    if (shouldAnimate() || dirty) {
      scheduleStandaloneFrame();
    }
  }

  function requestRender(immediate = true) {
    if (disposed || failed) return;
    dirty = true;
    shadowDirty = true;
    if (immediate) {
      stepFrame(performance.now(), false);
    }
    if (!isSmoothScrollDriving() && (shouldAnimate() || dirty)) {
      scheduleStandaloneFrame();
    }
  }

  const onScroll = () => {
    if (disposed || failed) return;
    dirty = true;
    shadowDirty = true;
    if (!isSmoothScrollDriving()) {
      scheduleStandaloneFrame();
    }
  };

  const onResize = () => requestRender(false);
  const onDeferredSignal = () => requestRender(false);

  const unsubscribeFrameTick = subscribeFrameTick((now, scrolled) => {
    if (disposed || failed) return;
    if (scrolled) {
      dirty = true;
      shadowDirty = true;
    }
    if (dirty || shouldAnimate()) {
      stepFrame(now, true);
    }
  });

  function move(event: PointerEvent) {
    if (disposed || failed || !event.isPrimary) return;
    if (active === 'hero') {
      if (!finePointer.matches || !room.visible) {
        clearLampHover();
        setHoveringCharacter(false);
        return;
      }
      const hit = hitHeroLamp(event);
      if (hit !== hoveringLamp) {
        hoveringLamp = hit;
        deskLamp.setHovered(hit);
        document.body.style.cursor = hit ? 'pointer' : '';
        setHoveringCharacter(hit);
        if (!shouldAnimate() && !document.hidden) draw(false);
      }
      return;
    }
    clearLampHover();
    setHoveringCharacter(false);
    const staticMode = options.paused || options.reducedMotion;
    if (staticMode || active !== 'contact' || !finePointer.matches) return;
    const slot = slots.find((s) => s.stage === 'contact');
    if (!slot) return;
    const anchorX = slot.rect.left + slot.rect.width * 0.28;
    const spanX = Math.max(slot.rect.width * 0.65, viewportWidth * 0.42);
    const anchorY = slot.rect.top + slot.rect.height * 0.36;
    const spanY = Math.max(slot.rect.height * 0.55, viewportHeight * 0.35);
    pointerX = clamp((event.clientX - anchorX) / spanX, -1, 1);
    pointerY = clamp((anchorY - event.clientY) / spanY, -1, 1);
  }

  function pointerLeave() {
    clearLampHover();
    setHoveringCharacter(false);
    if (!options.paused && !options.reducedMotion) {
      pointerX = 0;
      pointerY = 0;
    }
  }

  function onDocumentClick(event: MouseEvent) {
    if (hitHeroLamp(event)) {
      options.onToggleTheme();
      requestRender();
    }
  }

  function visibility() {
    previous = 0;
    requestRender();
  }

  function contextLost(event: Event) {
    event.preventDefault();
    cancelAnimationFrame(raf);
    clearLampHover();
    setHoveringCharacter(false);
    showFallback();
  }

  window.addEventListener('resize', onResize);
  window.addEventListener('scroll', onScroll, { passive: true });
  document.addEventListener('pointermove', move, { passive: true });
  document.addEventListener('pointerleave', pointerLeave);
  document.addEventListener('click', onDocumentClick, { passive: true });
  document.addEventListener('visibilitychange', visibility);
  renderer.domElement.addEventListener('webglcontextlost', contextLost);
  const resizeObserver = new ResizeObserver(onDeferredSignal);
  const intersectionObserver = new IntersectionObserver(onDeferredSignal, { threshold: [0, 0.1, 0.5, 1] });
  const observedTargets = new Set<Element>();
  function observeSlots() {
    let changed = false;
    for (const el of [...observedTargets]) {
      if (!el.isConnected) {
        observedTargets.delete(el);
        changed = true;
      }
    }
    for (const element of document.querySelectorAll('[data-scene-slot],#home,#about,#contact')) {
      if (!observedTargets.has(element)) {
        resizeObserver.observe(element);
        intersectionObserver.observe(element);
        observedTargets.add(element);
        changed = true;
      }
    }
    return changed;
  }
  const mutationObserver = new MutationObserver(() => {
    if (observeSlots()) {
      onDeferredSignal();
    }
  });
  mutationObserver.observe(document.body, { childList: true, subtree: true });
  document.fonts?.ready.then(() => {
    if (!disposed) onDeferredSignal();
  });
  observeSlots();
  resize();
  prewarmShaders();
  requestRender(true);

  return {
    setOptions(next) {
      if (failed) { fallback?.setOptions(next); return; }
      options = next;
      if (!options.paused) applyLoadedAssets();
      previous = 0;
      requestRender(true);
    },
    dispose() {
      disposed = true;
      cancelAnimationFrame(raf);
      unsubscribeFrameTick();
      clearLampHover();
      setHoveringCharacter(false);
      fallback?.dispose();
      resizeObserver.disconnect();
      intersectionObserver.disconnect();
      mutationObserver.disconnect();
      observedTargets.clear();
      window.removeEventListener('resize', onResize);
      window.removeEventListener('scroll', onScroll);
      document.removeEventListener('pointermove', move);
      document.removeEventListener('pointerleave', pointerLeave);
      document.removeEventListener('click', onDocumentClick);
      document.removeEventListener('visibilitychange', visibility);
      renderer.domElement.removeEventListener('webglcontextlost', contextLost);
      deskLamp.group.removeFromParent();
      deskLamp.dispose();
      if (loadedAssets) {
        if (assetsApplied) studio.remove(room, contact, person.character);
        loadedAssets.dispose();
        loadedAssets = null;
      }
      disposeGroup(scene);
      for (const mat of Object.values(colors)) mat.dispose();
      disposeTextures();
      envRT.dispose();
      pmrem.dispose();
      sun.shadow.map?.dispose();
      renderer.renderLists.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      host.replaceChildren();
    },
  };
}
