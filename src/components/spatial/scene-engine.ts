import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createCharacter } from './character';
import { createRoom, createContactDesk } from './room';
import { cylinder, createPalette } from './geometry';
import { loadBlenderAssets, type LoadedCharacter } from './glb-loader';
import { poseJoint, poseJointQuat, solveTwoBoneArm } from './rig.ts';
import { aboutScanProgress, advanceWave, clamp, smooth, startWave, scanOpacity } from './scene-math';
import { createSceneFallback } from './scene-fallback';

type Options = { paused: boolean; reducedMotion: boolean };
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
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'low-power' });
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

  scene.add(new THREE.HemisphereLight('#ffffff', '#DCE6F5', 0.95));
  const sun = new THREE.DirectionalLight('#fffcf8', 1.55);
  sun.position.set(-4.0, 8.5, 6.2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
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

  const scanMat = new THREE.MeshStandardMaterial({ color: '#A5DAFF', emissive: '#7AC4FF', emissiveIntensity: 1.85, roughness: 0.2 });
  const scan = new THREE.Mesh(new THREE.TorusGeometry(0.72, 0.014, 10, 80), scanMat);
  scan.rotation.x = Math.PI / 2;
  platform.add(scan);

  const headHalo = new THREE.Mesh(
    new THREE.TorusGeometry(0.27, 0.014, 10, 64),
    new THREE.MeshStandardMaterial({ color: '#FFF1BE', emissive: '#F6D981', emissiveIntensity: 1.2, roughness: 0.3 }),
  );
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
      if (!(node instanceof THREE.Mesh)) return;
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
    studio.remove(room, contact, person.character);
    disposeGroup(room);
    disposeGroup(contact);
    disposeGroup(person.character);
    person = loadedAssets.person;
    room = loadedAssets.room;
    contact = loadedAssets.contact;
    bindRoom(room);
    studio.add(room, contact, person.character);
    assetsApplied = true;
    host.dataset.assets = 'ready';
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
  let frozenStage: Stage = 'none';
  let raf = 0;
  let previous = 0;
  let time = 0;
  let frameCount = 0;
  let pointerX = 0;
  let pointerY = 0;
  let gazeX = 0;
  let gazeY = 0;
  let waveElapsed = 2;
  let wavingNotified = false;
  let hoveringCharacter = false;
  const finePointer = matchMedia('(hover: hover) and (pointer: fine)');
  const raycaster = new THREE.Raycaster();
  const pointerNdc = new THREE.Vector2();
  const tmpVecA = new THREE.Vector3();
  const tmpVecB = new THREE.Vector3();
  const tmpVecC = new THREE.Vector3();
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

  function setHoveringCharacter(next: boolean) {
    if (hoveringCharacter === next) return;
    hoveringCharacter = next;
    window.dispatchEvent(new CustomEvent('portfolio:character-hover', { detail: { hovering: next } }));
  }

  function isObjectVisible(obj: THREE.Object3D | null) {
    let cur = obj;
    while (cur) {
      if (!cur.visible) return false;
      cur = cur.parent;
    }
    return true;
  }

  function hitContactCharacter(event: MouseEvent | PointerEvent) {
    if (disposed || failed || active !== 'contact' || viewportWidth <= 0 || viewportHeight <= 0) return false;
    if (event.target instanceof Element && event.target.closest('a, button, dialog')) return false;
    pointerNdc.set((event.clientX / viewportWidth) * 2 - 1, -(event.clientY / viewportHeight) * 2 + 1);
    raycaster.setFromCamera(pointerNdc, camera);
    return raycaster.intersectObject(person.character, true).some((hit) => isObjectVisible(hit.object));
  }

  function triggerWave() {
    if (disposed || failed || options.paused || options.reducedMotion || active !== 'contact') return;
    const next = startWave(waveElapsed);
    if (next !== waveElapsed) {
      waveElapsed = next;
      if (!wavingNotified) {
        wavingNotified = true;
        window.dispatchEvent(new CustomEvent('portfolio:wave-state', { detail: { waving: true } }));
      }
      requestRender();
    }
  }

  function measure() {
    slots = (['hero', 'about', 'contact'] as const).flatMap((stage) => {
      const element = document.querySelector<HTMLElement>(`[data-scene-slot="${stage}"]`);
      if (!element) return [];
      const rect = element.getBoundingClientRect();
      return [{ stage, element, rect, docTop: rect.top + window.scrollY }];
    });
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
    place(slot, stage);
    const heroSlot = slots.find((s) => s.stage === 'hero');
    const aboutSlot = slots.find((s) => s.stage === 'about');
    const aboutRect = document.querySelector('#about')?.getBoundingClientRect();
    const aboutTop = aboutRect ? aboutRect.top + window.scrollY : aboutSlot?.docTop ?? Infinity;
    const progress = smooth((window.scrollY - aboutTop + viewportHeight * 0.9) / (viewportHeight * 0.8));

    if (stage !== 'contact' && heroSlot && aboutSlot) {
      place(heroSlot, 'hero');
      const heroPosition = studio.position.clone();
      const heroScale = studio.scale.x;
      place(aboutSlot, 'about');
      studio.position.lerpVectors(heroPosition, studio.position.clone(), progress);
      studio.scale.setScalar(THREE.MathUtils.lerp(heroScale, studio.scale.x, progress));
    }

    underDeskGlow.visible = stage !== 'contact' && progress < 0.7;
    room.visible = stage !== 'contact' && progress < 0.995;
    contact.visible = stage === 'contact';
    platform.visible = stage === 'about' && progress > 0.68;

    room.position.y = progress * 2.6;
    room.scale.setScalar(1 - progress * 0.18);
    roomMaterials.forEach((mat) => {
      const fading = progress > 0;
      const transparent = fading || Boolean(mat.userData.roomTransparent);
      if (mat.transparent !== transparent) {
        mat.transparent = transparent;
        mat.needsUpdate = true;
      }
      mat.opacity = mat.userData.roomOpacity * (1 - progress);
      mat.depthWrite = !fading && Boolean(mat.userData.roomDepthWrite);
    });
    roomSurfaces.forEach((mesh) => {
      mesh.castShadow = progress < 0.02;
    });

    const seated = stage === 'contact' ? 0 : 1 - progress;
    const standing = 1 - seated;
    const breath = options.reducedMotion ? 0 : Math.sin(time * 1.45);
    const breathY = breath * 0.012 * standing;

    if (waveElapsed < 2) {
      waveElapsed = advanceWave(waveElapsed, delta, options.paused);
      if (waveElapsed >= 2 && wavingNotified) {
        wavingNotified = false;
        window.dispatchEvent(new CustomEvent('portfolio:wave-state', { detail: { waving: false } }));
      }
    }

    const follows = stage === 'contact' && finePointer.matches && !options.reducedMotion;
    const blend = options.reducedMotion ? 1 : 1 - Math.exp(-Math.max(delta, 0.016) * 7);
    gazeX += ((follows ? pointerX * 0.36 : 0) - gazeX) * blend;
    gazeY += ((follows ? clamp(pointerY, -0.5, 0.7) * -0.15 : 0) - gazeY) * blend;

    if (stage === 'contact') {
      person.character.position.set(-2.35, breathY, 0.12);
    } else {
      person.character.position.set(-0.06 * seated, -0.30 * seated + breathY, -0.20 * seated);
    }
    person.character.rotation.y = stage === 'contact' ? frontAngle : THREE.MathUtils.lerp(-Math.PI / 2, frontAngle, progress);
    headHalo.visible = stage === 'about' && progress > 0.68;
    headHalo.position.copy(person.character.position);
    headHalo.position.y += 2.72;

    const bodyPitch = 0.10 * seated + (options.reducedMotion ? 0 : breath * 0.02 * standing);
    const bodyYaw =
      (options.reducedMotion ? 0 : Math.sin(time * 0.52) * 0.05 * standing) +
      (stage === 'contact' ? gazeX * 0.16 : 0);
    const bodyRoll =
      (options.reducedMotion ? 0 : Math.sin(time * 0.78) * 0.032 * standing) -
      (stage === 'contact' ? gazeX * 0.045 : 0);
    poseJoint(person.rest, person.body, bodyPitch, bodyYaw, bodyRoll);

    const kneeRelax = options.reducedMotion ? 0 : (0.04 + breath * 0.01) * standing;
    person.legs.forEach(({ leg, shin }, i) => {
      poseJoint(person.rest, leg, -1.22 * seated - kneeRelax * (i === 0 ? 1.2 : 0.6));
      poseJoint(person.rest, shin, 1.22 * seated + kneeRelax * (i === 0 ? 2.0 : 1.0));
    });

    const aboutProgress = stage === 'about' ? aboutScanProgress(window.scrollY, aboutTop, aboutRect?.height ?? viewportHeight, viewportHeight) : 0;
    const opacity = scanOpacity(aboutProgress, options.reducedMotion);
    person.scan(opacity);
    scan.position.y = 0.15 + aboutProgress * 2.35;
    scan.visible = stage === 'about' && !options.reducedMotion && aboutProgress > 0 && aboutProgress < 1;
    const aboutEl = document.getElementById('about');
    if (aboutEl) {
      aboutEl.dataset.scanning = String(scan.visible);
      aboutEl.style.setProperty('--about-scan-progress', aboutProgress.toFixed(4));
    }

    const headPitch =
      stage === 'contact'
        ? gazeY
        : stage === 'about'
          ? options.reducedMotion
            ? 0
            : Math.sin(time * 1.18) * 0.04
          : 0;
    const headYaw =
      stage === 'contact'
        ? gazeX
        : stage === 'about'
          ? options.reducedMotion
            ? 0
            : Math.sin(time * 0.62) * 0.11
          : options.reducedMotion
            ? 0
            : Math.sin(time * 0.48) * 0.09 * seated;
    const headRoll =
      stage === 'contact'
        ? options.reducedMotion
          ? 0
          : Math.sin(time * 0.65) * 0.025
        : stage === 'about'
          ? options.reducedMotion
            ? 0
            : Math.sin(time * 0.84) * 0.048
          : 0;
    poseJoint(person.rest, person.head, headPitch, headYaw, headRoll);

    for (const eye of person.eyes) {
      const bx = typeof eye.userData.baseX === 'number' ? eye.userData.baseX : Math.sign(eye.position.x) * 0.2;
      const by = typeof eye.userData.baseY === 'number' ? eye.userData.baseY : 0.015;
      eye.position.x = bx + (follows ? pointerX * 0.014 : 0);
      eye.position.y = by + (follows ? clamp(pointerY, -0.5, 0.7) * 0.01 : 0);
    }

    const activeMotion = !options.reducedMotion && !options.paused;
    const ikWeight = stage === 'contact' ? 0 : smooth(clamp(seated * 1.15 - 0.15));
    let invBodyInStudio: THREE.Quaternion | null = null;
    if (ikWeight > 0.001) {
      studio.updateMatrixWorld(true);
      tmpQuatA.setFromEuler(tmpEuler.set(bodyPitch, bodyYaw, bodyRoll));
      invBodyInStudio = tmpQuatB.copy(person.character.quaternion).multiply(tmpQuatA).invert();
    }

    person.arms.forEach(({ arm, forearm }, i) => {
      const idleArmX = -0.02 + (options.reducedMotion ? 0 : Math.sin(time * 1.45 + i * 0.7) * 0.025 * standing);
      const idleArmZ = (i ? 1 : -1) * 0.055 * standing;
      const idleForeX = -0.06 + (options.reducedMotion ? 0 : Math.sin(time * 1.45 - 0.6 + i * 0.9) * 0.03 * standing);
      const idleForeZ = (i ? -1 : 1) * 0.02 * standing;

      tmpQuatC.setFromEuler(tmpEuler.set(idleArmX, 0, idleArmZ));
      tmpQuatD.setFromEuler(tmpEuler.set(idleForeX, 0, idleForeZ));

      if (stage === 'contact' && i === 0 && waveElapsed < 2 && !options.reducedMotion) {
        const waveEnv = smooth(waveElapsed / 0.35) * smooth((2 - waveElapsed) / 0.35);
        const waveOsc = Math.sin(waveElapsed * Math.PI * 3);
        tmpQuatA.setFromEuler(tmpEuler.set(0.28, 0, -2.30));
        tmpQuatC.slerp(tmpQuatA, waveEnv);
        tmpQuatA.setFromEuler(tmpEuler.set(0, 0, 0.45 + waveOsc * 0.35));
        tmpQuatD.slerp(tmpQuatA, waveEnv);
      }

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
        const lowerRestDirection = reach.lowerRestDirection?.clone().applyQuaternion(tmpQuatA);
        const sol = solveTwoBoneArm(tmpVecC.set(0, 0, 0), tmpVecB, reach.l1, reach.l2, i === 0 ? poleR : poleL, lowerRestDirection);
        sol.lowerQuat.multiply(tmpQuatA);
        tmpQuatC.slerp(sol.upperQuat, ikWeight);
        tmpQuatD.slerp(sol.lowerQuat, ikWeight);
      }

      poseJointQuat(person.rest, arm, tmpQuatC);
      poseJointQuat(person.rest, forearm, tmpQuatD);
    });

    host.dataset.stage = stage;
    host.dataset.scanOpacity = opacity.toFixed(4);
    host.dataset.brainVisible = String(person.brain.visible);
    host.dataset.haloVisible = String(headHalo.visible);
    host.dataset.headYaw = gazeX.toFixed(4);
  }

  function draw() {
    if (disposed || failed) return;
    renderer.render(scene, camera);
    host.dataset.frameCount = String(++frameCount);
  }

  function shouldAnimate() {
    return !disposed && !failed && !options.paused && !options.reducedMotion && !document.hidden && active !== 'none';
  }

  function animate(now: number) {
    raf = 0;
    if (!shouldAnimate()) {
      previous = 0;
      return;
    }
    const activeDelta = previous ? Math.max(0, (now - previous) / 1000) : 0;
    const delta = Math.min(activeDelta, 0.05);
    previous = now;
    time += delta;
    compose(activeDelta);
    draw();
    raf = requestAnimationFrame(animate);
  }

  function requestRender() {
    if (disposed) return;
    if (failed) return;
    measure();
    if (viewportWidth !== innerWidth || viewportHeight !== innerHeight) resize();
    const visible = !document.hidden && active !== 'none' && (!options.paused || active === frozenStage);
    if (active !== 'contact' || !visible || options.paused) setHoveringCharacter(false);
    host.style.visibility = visible ? 'visible' : 'hidden';
    if (!options.paused && visible) {
      compose();
      draw();
    } else if (options.paused && visible) {
      draw();
    }
    if (!visible || !shouldAnimate()) {
      cancelAnimationFrame(raf);
      raf = 0;
      previous = 0;
    } else if (!raf) {
      previous = 0;
      raf = requestAnimationFrame(animate);
    }
  }

  function move(event: PointerEvent) {
    if (failed || options.paused || active !== 'contact' || !finePointer.matches || !event.isPrimary) {
      setHoveringCharacter(false);
      return;
    }
    setHoveringCharacter(hitContactCharacter(event));
    const slot = slots.find((s) => s.stage === 'contact');
    if (!slot) return;
    const anchorX = slot.rect.left + slot.rect.width * 0.28;
    const spanX = Math.max(slot.rect.width * 0.65, viewportWidth * 0.42);
    const anchorY = slot.rect.top + slot.rect.height * 0.36;
    const spanY = Math.max(slot.rect.height * 0.55, viewportHeight * 0.35);
    pointerX = clamp((event.clientX - anchorX) / spanX, -1, 1);
    pointerY = clamp((anchorY - event.clientY) / spanY, -1, 1);
    if (options.reducedMotion) requestRender();
  }

  function pointerLeave() {
    setHoveringCharacter(false);
    if (!options.paused) {
      pointerX = 0;
      pointerY = 0;
      if (options.reducedMotion) requestRender();
    }
  }

  function onDocumentClick(event: MouseEvent) {
    if (options.paused || options.reducedMotion || active !== 'contact') return;
    if (hitContactCharacter(event)) triggerWave();
  }

  function visibility() {
    previous = 0;
    requestRender();
  }

  function contextLost(event: Event) {
    event.preventDefault();
    cancelAnimationFrame(raf);
    waveElapsed = 2;
    setHoveringCharacter(false);
    if (wavingNotified) {
      wavingNotified = false;
      window.dispatchEvent(new CustomEvent('portfolio:wave-state', { detail: { waving: false } }));
    }
    showFallback();
  }

  window.addEventListener('resize', requestRender);
  window.addEventListener('scroll', requestRender, { passive: true });
  window.addEventListener('portfolio:wave', triggerWave);
  document.addEventListener('pointermove', move, { passive: true });
  document.addEventListener('pointerleave', pointerLeave);
  document.addEventListener('click', onDocumentClick, { passive: true });
  document.addEventListener('visibilitychange', visibility);
  renderer.domElement.addEventListener('webglcontextlost', contextLost);
  const resizeObserver = new ResizeObserver(requestRender);
  const intersectionObserver = new IntersectionObserver(requestRender, { threshold: [0, 0.1, 0.5, 1] });
  function observeSlots() {
    for (const element of document.querySelectorAll('[data-scene-slot],#home,#about,#contact')) {
      resizeObserver.observe(element);
      intersectionObserver.observe(element);
    }
  }
  const mutationObserver = new MutationObserver(() => {
    observeSlots();
    requestRender();
  });
  mutationObserver.observe(document.body, { childList: true, subtree: true });
  document.fonts?.ready.then(() => {
    if (!disposed) requestRender();
  });
  observeSlots();
  resize();
  measure();
  frozenStage = active;
  compose();
  draw();
  requestRender();

  return {
    setOptions(next) {
      if (failed) { fallback?.setOptions(next); return; }
      if (next.paused && !options.paused) frozenStage = active;
      options = next;
      if (options.paused) setHoveringCharacter(false);
      if (options.reducedMotion && waveElapsed < 2) {
        waveElapsed = 2;
        if (wavingNotified) {
          wavingNotified = false;
          window.dispatchEvent(new CustomEvent('portfolio:wave-state', { detail: { waving: false } }));
        }
      }
      if (!options.paused) applyLoadedAssets();
      previous = 0;
      requestRender();
    },
    dispose() {
      disposed = true;
      cancelAnimationFrame(raf);
      setHoveringCharacter(false);
      if (wavingNotified) {
        wavingNotified = false;
        window.dispatchEvent(new CustomEvent('portfolio:wave-state', { detail: { waving: false } }));
      }
      fallback?.dispose();
      resizeObserver.disconnect();
      intersectionObserver.disconnect();
      mutationObserver.disconnect();
      window.removeEventListener('resize', requestRender);
      window.removeEventListener('scroll', requestRender);
      window.removeEventListener('portfolio:wave', triggerWave);
      document.removeEventListener('pointermove', move);
      document.removeEventListener('pointerleave', pointerLeave);
      document.removeEventListener('click', onDocumentClick);
      document.removeEventListener('visibilitychange', visibility);
      renderer.domElement.removeEventListener('webglcontextlost', contextLost);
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
