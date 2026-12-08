import * as THREE from 'three';
import { clamp } from './scene-math';

export type HeroDeskLamp = {
  group: THREE.Group;
  hitTarget: THREE.Mesh;
  setLit: (lit: boolean, opacityMultiplier?: number) => void;
  setHovered: (hovered: boolean) => void;
  setFade: (alpha: number) => void;
  dispose: () => void;
};

export function createHeroDeskLamp(): HeroDeskLamp {
  const group = new THREE.Group();
  group.name = 'HeroDeskLamp';
  group.position.set(-1.42, 1.08, 1.22);

  const geometries: THREE.BufferGeometry[] = [];
  const materials: THREE.Material[] = [];
  const fadeMats: THREE.MeshStandardMaterial[] = [];
  const solidMeshes: THREE.Mesh[] = [];

  const trackGeo = <T extends THREE.BufferGeometry>(geo: T): T => {
    geometries.push(geo);
    return geo;
  };
  const trackMat = <T extends THREE.Material>(mat: T, fadesWithRoom = false): T => {
    materials.push(mat);
    if (fadesWithRoom && mat instanceof THREE.MeshStandardMaterial) fadeMats.push(mat);
    return mat;
  };
  const registerSolid = (mesh: THREE.Mesh, cast = true, receive = true) => {
    mesh.castShadow = cast;
    mesh.receiveShadow = receive;
    solidMeshes.push(mesh);
    return mesh;
  };

  // Pixar/soft-clay cobalt palette
  const baseMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#2C4983',
      roughness: 0.42,
      metalness: 0.06,
      envMapIntensity: 0.9,
    }),
    true,
  );
  const neckMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#213868',
      roughness: 0.36,
      metalness: 0.14,
      envMapIntensity: 0.95,
    }),
    true,
  );
  const shadeMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#2C4983',
      roughness: 0.44,
      metalness: 0.06,
      envMapIntensity: 0.9,
    }),
    true,
  );
  const bulbMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#FFF6D6',
      emissive: '#FFE48C',
      emissiveIntensity: 1.45,
      roughness: 0.25,
      metalness: 0,
    }),
    true,
  );
  const switchRingMat = trackMat(
    new THREE.MeshStandardMaterial({
      color: '#FFE89E',
      emissive: '#FFD466',
      emissiveIntensity: 1.2,
      roughness: 0.3,
      metalness: 0.05,
    }),
    true,
  );
  const coneMat = trackMat(
    new THREE.MeshBasicMaterial({
      color: '#FFE58F',
      transparent: true,
      opacity: 0.20,
      depthWrite: false,
      side: THREE.DoubleSide,
    }),
  );
  const hitMat = trackMat(
    new THREE.MeshBasicMaterial({
      transparent: true,
      opacity: 0,
      depthWrite: false,
    }),
  );

  // Weighted cobalt-blue rounded circular base sitting on tabletop y = 0 (room y = 1.08)
  const baseProfile = [
    new THREE.Vector2(0.001, 0),
    new THREE.Vector2(0.155, 0),
    new THREE.Vector2(0.168, 0.011),
    new THREE.Vector2(0.165, 0.028),
    new THREE.Vector2(0.142, 0.044),
    new THREE.Vector2(0.078, 0.050),
    new THREE.Vector2(0.001, 0.052),
  ];
  const baseMesh = registerSolid(
    new THREE.Mesh(trackGeo(new THREE.LatheGeometry(baseProfile, 28)), baseMat),
  );
  group.add(baseMesh);

  const socketCollar = registerSolid(
    new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.028, 0.036, 0.026, 20)), neckMat),
  );
  socketCollar.position.set(0, 0.054, 0);
  group.add(socketCollar);

  // Small toggle switch nub + warm indicator ring on front-right of base
  const switchRing = registerSolid(
    new THREE.Mesh(trackGeo(new THREE.TorusGeometry(0.020, 0.0045, 8, 24)), switchRingMat),
    false,
    true,
  );
  switchRing.rotation.x = Math.PI / 2;
  switchRing.position.set(0.078, 0.049, 0.058);
  group.add(switchRing);

  const switchPivot = new THREE.Group();
  switchPivot.position.set(0.078, 0.049, 0.058);
  group.add(switchPivot);
  const switchNub = registerSolid(
    new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.009, 0.011, 0.024, 14)), neckMat),
    false,
    true,
  );
  switchNub.position.y = 0.012;
  switchPivot.add(switchNub);

  // Sleek articulated cobalt/dark-blue neck tubes:
  // (-1.42, 1.11, 1.22) -> elbow (-1.48, 1.56, 1.28) -> shade pivot (-1.26, 1.68, 1.10)
  const addTube = (from: THREE.Vector3, to: THREE.Vector3, radius: number) => {
    const dir = to.clone().sub(from);
    const len = dir.length();
    const mesh = registerSolid(
      new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(radius, radius, len, 18)), neckMat),
    );
    mesh.position.copy(from).add(to).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
    group.add(mesh);
  };

  const pStart = new THREE.Vector3(0, 0.03, 0);
  const pElbow = new THREE.Vector3(-0.06, 0.48, 0.06);
  const pHead = new THREE.Vector3(0.16, 0.60, -0.12);

  addTube(pStart, pElbow, 0.019);
  addTube(pElbow, pHead, 0.017);

  const elbowJoint = registerSolid(
    new THREE.Mesh(trackGeo(new THREE.SphereGeometry(0.027, 18, 14)), baseMat),
  );
  elbowJoint.position.copy(pElbow);
  group.add(elbowJoint);

  const headJoint = registerSolid(
    new THREE.Mesh(trackGeo(new THREE.SphereGeometry(0.025, 16, 12)), neckMat),
  );
  headJoint.position.copy(pHead);
  group.add(headJoint);

  // Dome shade, diffuser bulb, downward light cone, and local point light
  const headGroup = new THREE.Group();
  headGroup.position.copy(pHead);
  const aimDir = new THREE.Vector3(0.42, -0.90, -0.14).normalize();
  headGroup.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), aimDir);
  group.add(headGroup);

  const shadeCap = registerSolid(
    new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.024, 0.032, 0.028, 18)), neckMat),
  );
  shadeCap.position.y = 0.028;
  headGroup.add(shadeCap);

  // Closed dome profile with wall thickness so inner reflector and outer curve stay clean
  const shadeProfile = [
    new THREE.Vector2(0.001, -0.015),
    new THREE.Vector2(0.048, -0.022),
    new THREE.Vector2(0.098, -0.064),
    new THREE.Vector2(0.128, -0.122),
    new THREE.Vector2(0.135, -0.164),
    new THREE.Vector2(0.144, -0.170),
    new THREE.Vector2(0.151, -0.160),
    new THREE.Vector2(0.142, -0.112),
    new THREE.Vector2(0.108, -0.048),
    new THREE.Vector2(0.052, 0.006),
    new THREE.Vector2(0.001, 0.020),
  ];
  const shadeMesh = registerSolid(
    new THREE.Mesh(trackGeo(new THREE.LatheGeometry(shadeProfile, 30)), shadeMat),
  );
  headGroup.add(shadeMesh);

  const bulbMesh = registerSolid(
    new THREE.Mesh(trackGeo(new THREE.SphereGeometry(0.064, 22, 16)), bulbMat),
    false,
    false,
  );
  bulbMesh.position.y = -0.168;
  headGroup.add(bulbMesh);

  const coneMesh = new THREE.Mesh(
    trackGeo(new THREE.CylinderGeometry(0.12, 0.37, 0.56, 28, 1, true)),
    coneMat,
  );
  coneMesh.position.y = -0.44;
  coneMesh.castShadow = false;
  coneMesh.receiveShadow = false;
  coneMesh.renderOrder = 2;
  headGroup.add(coneMesh);

  const poolMat = trackMat(
    new THREE.MeshBasicMaterial({
      color: '#FFF0A8',
      transparent: true,
      opacity: 0.22,
      depthWrite: false,
    }),
  );
  const poolMesh = new THREE.Mesh(trackGeo(new THREE.CircleGeometry(0.38, 28)), poolMat);
  poolMesh.rotation.x = -Math.PI / 2;
  poolMesh.position.set(0.32, 0.004, -0.18);
  poolMesh.castShadow = false;
  poolMesh.receiveShadow = false;
  poolMesh.renderOrder = 2;
  group.add(poolMesh);

  const pointLight = new THREE.PointLight('#FFE38A', 2.2, 3.8, 1.5);
  pointLight.position.y = -0.24;
  pointLight.castShadow = false;
  headGroup.add(pointLight);

  // Generous invisible raycast cylinder centered on the lamp (-1.35, 1.42, 1.18 in room space)
  const hitTarget = new THREE.Mesh(
    trackGeo(new THREE.CylinderGeometry(0.34, 0.34, 0.78, 16)),
    hitMat,
  );
  hitTarget.name = 'HeroDeskLampHitTarget';
  hitTarget.position.set(0.07, 0.34, -0.04);
  hitTarget.castShadow = false;
  hitTarget.receiveShadow = false;
  group.add(hitTarget);

  // Tag every node so room material cloning in scene-engine skips the lamp cleanly
  group.traverse((node) => {
    node.userData.isDeskLamp = true;
  });

  let currentLit = true;
  let currentFade = 1;
  let currentHovered = false;
  let disposed = false;

  function applyVisualState() {
    if (disposed) return;
    const fade = clamp(currentFade);
    const transparent = fade < 0.995;

    group.scale.setScalar(currentHovered ? 1.04 : 1);
    switchPivot.rotation.z = currentLit ? -0.25 : 0.25;

    for (const mat of fadeMats) {
      if (mat.transparent !== transparent) {
        mat.transparent = transparent;
        mat.needsUpdate = true;
      }
      mat.opacity = fade;
      mat.depthWrite = !transparent;
    }

    for (const mesh of solidMeshes) {
      mesh.visible = fade > 0.002;
      if (mesh === switchRing || mesh === switchNub || mesh === bulbMesh) continue;
      mesh.castShadow = fade > 0.98;
      mesh.receiveShadow = fade > 0.98;
    }

    const hoverShadeLift = currentHovered ? 0.2 : 0;
    baseMat.emissive.set(currentHovered ? '#233D72' : '#000000');
    baseMat.emissiveIntensity = hoverShadeLift * fade;
    shadeMat.emissive.set(currentHovered ? '#284682' : '#000000');
    shadeMat.emissiveIntensity = hoverShadeLift * fade;

    if (currentLit) {
      bulbMat.color.set('#FFF4B8');
      bulbMat.emissive.set('#FFDF70');
      bulbMat.emissiveIntensity = (currentHovered ? 2.15 : 1.9) * fade;

      switchRingMat.color.set('#FFE89E');
      switchRingMat.emissive.set('#FFD466');
      switchRingMat.emissiveIntensity = (currentHovered ? 1.5 : 1.2) * fade;

      coneMat.color.set('#FFE58F');
      coneMesh.visible = fade > 0.02;
      coneMat.opacity = (currentHovered ? 0.24 : 0.20) * fade;
      poolMat.color.set('#FFF0A8');
      poolMesh.visible = fade > 0.02;
      poolMat.opacity = (currentHovered ? 0.24 : 0.18) * fade;
      pointLight.color.set('#FFE38A');
      pointLight.intensity = (currentHovered ? 2.35 : 2.15) * fade;
    } else {
      bulbMat.color.set('#E2F1FF');
      bulbMat.emissive.set('#80C4FF');
      bulbMat.emissiveIntensity = (currentHovered ? 2.3 : 2.05) * fade;

      switchRingMat.color.set('#9CD0FF');
      switchRingMat.emissive.set('#63B2FF');
      switchRingMat.emissiveIntensity = (currentHovered ? 1.55 : 1.25) * fade;

      coneMat.color.set('#80C8FF');
      coneMesh.visible = fade > 0.02;
      coneMat.opacity = (currentHovered ? 0.24 : 0.19) * fade;
      poolMat.color.set('#96D2FF');
      poolMesh.visible = fade > 0.02;
      poolMat.opacity = (currentHovered ? 0.24 : 0.19) * fade;
      pointLight.color.set('#7EC4FF');
      pointLight.intensity = (currentHovered ? 2.4 : 2.15) * fade;
    }
  }

  applyVisualState();

  return {
    group,
    hitTarget,
    setLit(lit: boolean, opacityMultiplier?: number) {
      currentLit = lit;
      if (opacityMultiplier !== undefined) currentFade = clamp(opacityMultiplier);
      applyVisualState();
    },
    setHovered(hovered: boolean) {
      if (currentHovered === hovered) return;
      currentHovered = hovered;
      applyVisualState();
    },
    setFade(alpha: number) {
      currentFade = clamp(alpha);
      applyVisualState();
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      for (const geo of geometries) geo.dispose();
      for (const mat of materials) mat.dispose();
    },
  };
}
