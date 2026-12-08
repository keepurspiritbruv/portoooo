import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

type Point = [number, number, number];

export const material = (
  color: THREE.ColorRepresentation,
  roughness = 0.76,
  metalness = 0,
) => new THREE.MeshStandardMaterial({ color, roughness, metalness, envMapIntensity: 0.85 });

function loadTextureOwned(owned: Set<THREE.Texture>, path: string, repeat = 1) {
  if (typeof window === 'undefined' || typeof Image === 'undefined') return null;
  const tex = new THREE.TextureLoader().load(path);
  tex.colorSpace = THREE.NoColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeat, repeat);
  owned.add(tex);
  return tex;
}

const PBR_BINDINGS: Record<string, { folder: string; prefix: string; repeat: number; metalness?: number; roughness?: number; normalScale?: number }> = {
  Tee: { folder: 'cotton-tee', prefix: 'cotton_tee', repeat: 2, roughness: 0.78, normalScale: 0.08 },
  Trousers: { folder: 'denim-trousers', prefix: 'denim_trousers', repeat: 2, roughness: 0.84, normalScale: 0.08 },
  Blue_Desk: { folder: 'blue-desk', prefix: 'blue_desk', repeat: 1, roughness: 0.38, metalness: 0.05, normalScale: 0.08 },
  Corkboard: { folder: 'corkboard', prefix: 'corkboard', repeat: 2, roughness: 0.88, normalScale: 0.26 },
  Gibson_Red: { folder: 'gibson-cherry', prefix: 'gibson_cherry', repeat: 1, roughness: 0.22, metalness: 0.08, normalScale: 0.08 },
};

function attachPbrMaps(mat: THREE.MeshStandardMaterial, owned: Set<THREE.Texture>, base: string, repeat: number, normalScale = 0.10) {
  const normal = loadTextureOwned(owned, `${base}_normal.webp`, repeat);
  if (normal) {
    mat.normalMap = normal;
    mat.normalScale.set(normalScale, normalScale);
  }
  const roughness = loadTextureOwned(owned, `${base}_roughness.webp`, repeat);
  const occlusion = loadTextureOwned(owned, `${base}_ambientocclusion.webp`, repeat);
  if (roughness) mat.roughnessMap = roughness;
  if (occlusion) mat.aoMap = occlusion;
  if (mat.metalness > 0.1) {
    const metallic = loadTextureOwned(owned, `${base}_metallic.webp`, repeat);
    if (metallic) mat.metalnessMap = metallic;
  }
}

export function applyMaterialCraftMaps(mat: THREE.MeshStandardMaterial, owned: Set<THREE.Texture>) {
  const cfg = PBR_BINDINGS[mat.name];
  if (!cfg) {
    mat.envMapIntensity = mat.metalness > 0.4 ? 1.15 : 0.82;
    return mat;
  }
  if (cfg.roughness !== undefined) mat.roughness = cfg.roughness;
  if (cfg.metalness !== undefined) mat.metalness = cfg.metalness;
  attachPbrMaps(mat, owned, `/textures/pbr/${cfg.folder}/${cfg.prefix}`, cfg.repeat, cfg.normalScale ?? 0.10);
  mat.envMapIntensity = (cfg.metalness ?? 0) > 0.4 || cfg.folder === 'gibson-cherry' ? 1.15 : 0.85;
  return mat;
}

function pbrMaterial(
  owned: Set<THREE.Texture>,
  folder: string,
  prefix: string,
  color: THREE.ColorRepresentation,
  { roughness = 0.78, metalness = 0, repeat = 1, normalScale = 0.10 }: { roughness?: number; metalness?: number; repeat?: number; normalScale?: number } = {},
) {
  const mat = new THREE.MeshStandardMaterial({ color, roughness, metalness, envMapIntensity: metalness > 0.4 ? 1.15 : 0.85 });
  attachPbrMaps(mat, owned, `/textures/pbr/${folder}/${prefix}`, repeat, normalScale);
  return mat;
}

const sphere = new THREE.SphereGeometry(1, 24, 18);

export function box(parent: THREE.Object3D, size: Point, pos: Point, mat: THREE.Material, radius = 0.07) {
  const mesh = new THREE.Mesh(
    new RoundedBoxGeometry(...size, 3, Math.min(radius, Math.min(...size) / 2)),
    mat,
  );
  mesh.position.set(...pos);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

export function ball(parent: THREE.Object3D, size: Point, pos: Point, mat: THREE.Material) {
  const mesh = new THREE.Mesh(sphere, mat);
  mesh.scale.set(...size);
  mesh.position.set(...pos);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

export function cylinder(
  parent: THREE.Object3D,
  top: number,
  bottom: number,
  height: number,
  pos: Point,
  mat: THREE.Material,
  segments = 24,
) {
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(top, bottom, height, segments), mat);
  mesh.position.set(...pos);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

export function bar(parent: THREE.Object3D, from: Point, to: Point, radius: number, mat: THREE.Material) {
  const a = new THREE.Vector3(...from);
  const b = new THREE.Vector3(...to);
  const mesh = new THREE.Mesh(
    new THREE.CapsuleGeometry(radius, Math.max(0.001, a.distanceTo(b) - radius * 2), 6, 12),
    mat,
  );
  mesh.position.copy(a).add(b).multiplyScalar(0.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.sub(a).normalize());
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

export function createPalette(blue: string, soft: string, dark: string) {
  const ownedTextures = new Set<THREE.Texture>();
  const colors = {
    white: material('#F8FAFD', 0.62),
    tee: pbrMaterial(ownedTextures, 'cotton-tee', 'cotton_tee', '#F7F9FC', { roughness: 0.78, repeat: 2, normalScale: 0.08 }),
    skin: material('#E7B99D', 0.64),
    hair: material('#1C2331', 0.68),
    trousers: pbrMaterial(ownedTextures, 'denim-trousers', 'denim_trousers', '#1B2336', { roughness: 0.82, repeat: 2, normalScale: 0.08 }),
    shoe: material('#343B4A', 0.78),
    sole: material('#F5F7FB', 0.52),
    cream: material('#F7F9FC', 0.72),
    wall: material('#F5F7FB', 0.82),
    dark: material(dark, 0.55),
    blue: pbrMaterial(ownedTextures, 'blue-desk', 'blue_desk', blue, { roughness: 0.38, metalness: 0.05, normalScale: 0.08 }),
    cork: pbrMaterial(ownedTextures, 'corkboard', 'corkboard', '#C29B72', { roughness: 0.86, repeat: 2, normalScale: 0.26 }),
    soft: material(soft, 0.65),
    pink: material('#EF899E', 0.65),
    screen: material('#14274A', 0.32),
    monitorFace: material('#D6DFED', 0.28, 0.12),
    cyan: material('#6D8EC9', 0.55),
    red: pbrMaterial(ownedTextures, 'gibson-cherry', 'gibson_cherry', '#A91A28', { roughness: 0.22, metalness: 0.08, normalScale: 0.08 }),
    creamGuard: material('#F5ECD7', 0.42),
    chrome: material('#DDE5F0', 0.18, 0.92),
    gold: material('#D6AD48', 0.26, 0.86),
    yellow: material('#F2C249', 0.52),
    plant: material('#447A48', 0.66),
    plantDark: material('#254C29', 0.70),
    wood: material('#D8B48A', 0.72),
  };

  let texturesDisposed = false;
  function disposeTextures() {
    if (texturesDisposed) return;
    texturesDisposed = true;
    for (const tex of ownedTextures) tex.dispose();
    ownedTextures.clear();
  }

  return { colors, disposeTextures };
}

export type Palette = ReturnType<typeof createPalette>['colors'];
