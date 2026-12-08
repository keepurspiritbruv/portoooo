import test from 'node:test';
import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { poseJoint, poseJointQuat, solveTwoBoneArm } from '../src/components/spatial/rig.ts';
import { loadBlenderAssets } from '../src/components/spatial/glb-loader.ts';

function scene(material = new THREE.MeshStandardMaterial()) {
  const root = new THREE.Group();
  const body = new THREE.Group();
  body.name = 'Body';
  root.add(body);
  body.add(new THREE.Mesh(new THREE.BoxGeometry(), material));
  body.add(new THREE.Mesh(new THREE.BoxGeometry(), material));
  return root;
}

function trackDisposal(context: test.TestContext, resource: THREE.EventDispatcher<{ dispose: object }>) {
  const disposed = context.mock.fn();
  resource.addEventListener('dispose', disposed);
  return disposed;
}

test('a failed GLB load releases scenes that finish before and after the failure', async (context) => {
  const first = scene();
  const late = scene();
  const map = new THREE.Texture();
  const mesh = first.getObjectByProperty('type', 'Mesh') as THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
  mesh.material.map = map;
  const disposed = [mesh.geometry, mesh.material, map, (late.children[0].children[0] as THREE.Mesh).geometry]
    .map((resource) => trackDisposal(context, resource));
  let finishLate!: (value: { scene: THREE.Group }) => void;
  context.mock.method(GLTFLoader.prototype, 'loadAsync', (path: string) => {
    if (path.includes('character')) return Promise.resolve({ scene: first });
    if (path.includes('hero-room')) return Promise.reject(new Error('missing room'));
    return new Promise((resolve) => { finishLate = resolve; });
  });
  const loading = loadBlenderAssets();
  const rejected = assert.rejects(loading, /missing room/);
  finishLate({ scene: late });
  await rejected;
  for (const dispose of disposed) assert.equal(dispose.mock.callCount(), 1);
});

test('shared materials get maps once and bundle cleanup owns originals, clones, and textures', async (context) => {
  const originalWindow = globalThis.window;
  const originalImage = globalThis.Image;
  Object.assign(globalThis, { window: {}, Image: class {} });
  context.after(() => {
    if (originalWindow === undefined) delete (globalThis as Record<string, unknown>).window;
    else globalThis.window = originalWindow;
    if (originalImage === undefined) delete (globalThis as Record<string, unknown>).Image;
    else globalThis.Image = originalImage;
  });
  const material = new THREE.MeshStandardMaterial();
  material.name = 'Tee';
  const originalMap = new THREE.Texture();
  material.normalMap = originalMap;
  const roots = [scene(material), scene(), scene()];
  let index = 0;
  context.mock.method(GLTFLoader.prototype, 'loadAsync', async () => ({ scene: roots[index++] }));
  const textures: THREE.Texture[] = [];
  context.mock.method(THREE.TextureLoader.prototype, 'load', () => {
    const texture = new THREE.Texture();
    textures.push(texture);
    return texture;
  });
  const originalDisposal = trackDisposal(context, material);
  const originalMapDisposal = trackDisposal(context, originalMap);
  const bundle = await loadBlenderAssets();
  assert.equal(textures.length, 3);
  const mesh = roots[0].children[0].children[0] as THREE.Mesh;
  const cloneDisposal = trackDisposal(context, mesh.material as THREE.Material);
  const geometryDisposal = trackDisposal(context, mesh.geometry);
  const roomMesh = roots[1].children[0].children[0] as THREE.Mesh;
  roomMesh.material = (roomMesh.material as THREE.Material).clone();
  const laterCloneDisposal = trackDisposal(context, roomMesh.material);
  const textureDisposals = textures.map((texture) => trackDisposal(context, texture));
  bundle.dispose();
  bundle.dispose();
  for (const dispose of [originalDisposal, originalMapDisposal, cloneDisposal, geometryDisposal, laterCloneDisposal, ...textureDisposals]) {
    assert.equal(dispose.mock.callCount(), 1);
  }
});

test('processing failure releases original resources and already-created overlays and clones', async (context) => {
  const material = new THREE.MeshStandardMaterial();
  const roots = [scene(material), scene(), scene()];
  let index = 0;
  context.mock.method(GLTFLoader.prototype, 'loadAsync', async () => ({ scene: roots[index++] }));
  const originalDisposal = trackDisposal(context, material);
  const geometryDisposal = trackDisposal(context, (roots[0].children[0].children[0] as THREE.Mesh).geometry);
  const overlayDisposal = context.mock.method(THREE.ShaderMaterial.prototype, 'dispose');
  const clone = material.clone.bind(material);
  let cloneDisposal: ReturnType<typeof trackDisposal>;
  context.mock.method(material, 'clone', () => {
    if (cloneDisposal) throw new Error('processing failed');
    const cloned = clone();
    cloneDisposal = trackDisposal(context, cloned);
    return cloned;
  });
  await assert.rejects(loadBlenderAssets(), /processing failed/);
  for (const dispose of [originalDisposal, geometryDisposal, cloneDisposal!, overlayDisposal]) {
    assert.equal(dispose.mock.callCount(), 1);
  }
});


test('exported skinned character keeps scan shells posed and lands offset hand markers on desk targets', async (context) => {
  const stubTexture = async () => new THREE.Texture();
  const loader = new GLTFLoader()
    .register(() => ({ name: 'EXT_texture_webp', loadTexture: stubTexture }))
    .register(() => ({ name: 'node-test-textures', loadTexture: stubTexture }));
  const roots = await Promise.all(['murguy-character', 'murguy-hero-room', 'murguy-contact-desk'].map(async (name) => {
    const bytes = await readFile(new URL(`../public/models/${name}.glb`, import.meta.url));
    return (await loader.parseAsync(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), '')).scene;
  }));
  let index = 0;
  context.mock.method(GLTFLoader.prototype, 'loadAsync', async () => ({ scene: roots[index++] }));
  const bundle = await loadBlenderAssets();
  context.after(() => bundle.dispose());
  const person = bundle.person;
  const skins: THREE.SkinnedMesh[] = [];
  person.character.traverse((node) => { if (node instanceof THREE.SkinnedMesh && !node.name.startsWith('Xray_')) skins.push(node); });
  assert.ok(skins.length > 0, 'exercise actual exported skin');
  assert.equal(person.body.getObjectById(skins[0].id), undefined, 'body mesh is a sibling of the Body bone');
  const boneTexture = new THREE.DataTexture();
  skins[0].skeleton.boneTexture = boneTexture;
  const boneTextureDisposal = trackDisposal(context, boneTexture);
  person.character.position.set(-0.06, -0.3, -0.2);
  person.character.rotation.y = -Math.PI / 2;
  poseJoint(person.rest, person.body, 0.1);
  const targets = ['Mouse', 'Keyboard'].map((name) => {
    const marker = bundle.room.getObjectByName(`${name}Contact`);
    assert.ok(marker, `exported room preserves ${name}Contact`);
    return marker.getWorldPosition(new THREE.Vector3());
  });
  const invBody = person.character.quaternion.clone().multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(0.1, 0, 0))).invert();
  person.arms.forEach(({ arm, forearm }, i) => {
    person.character.updateMatrixWorld(true);
    const target = targets[i].clone().sub(arm.getWorldPosition(new THREE.Vector3())).applyQuaternion(invBody);
    const reach = person.armReach![i];
    const twist = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, -1, 0), (i === 0 ? -1 : 1) * 0.65);
    const lowerRestDirection = reach.lowerRestDirection?.clone().applyQuaternion(twist);
    const solution = solveTwoBoneArm(new THREE.Vector3(), target, reach.l1, reach.l2, new THREE.Vector3(i === 0 ? -0.65 : 0.65, -0.55, -0.6), lowerRestDirection);
    solution.lowerQuat.multiply(twist);
    poseJointQuat(person.rest, arm, solution.upperQuat);
    poseJointQuat(person.rest, forearm, solution.lowerQuat);
    person.character.updateMatrixWorld(true);
    const hand = person.character.getObjectByName(i === 0 ? 'HandContactR' : 'HandContactL')!;
    const error = hand.getWorldPosition(new THREE.Vector3()).distanceTo(targets[i]);
    assert.ok(error < 1e-5, `exported hand ${i} contact error ${error}`);
    context.diagnostic(`exported hand ${i} contact error: ${error}`);
  });
  person.scan(0);
  assert.equal(person.brain.visible, false);
  for (const skin of skins) {
    assert.equal(skin.visible, false);
    const overlay = person.character.getObjectByName(`Xray_${skin.name}`) as THREE.SkinnedMesh;
    assert.ok(overlay instanceof THREE.SkinnedMesh);
    assert.equal(overlay.skeleton, skin.skeleton);
    assert.equal(overlay.visible, true);
    assert.ok(overlay.applyBoneTransform(0, new THREE.Vector3().fromBufferAttribute(skin.geometry.attributes.position, 0))
      .distanceTo(skin.applyBoneTransform(0, new THREE.Vector3().fromBufferAttribute(skin.geometry.attributes.position, 0))) < 1e-8);
    assert.match((overlay.material as THREE.ShaderMaterial).vertexShader, /#include <skinning_vertex>/);
  }
  person.scan(1);
  assert.equal(person.brain.visible, false);
  assert.ok(skins.every((skin) => skin.visible));
  person.scan(0.5, false);
  assert.equal(person.brain.visible, false);
  for (const skin of skins) {
    assert.equal(skin.visible, true);
    assert.equal(skin.castShadow, false);
    const mat = skin.material as THREE.MeshStandardMaterial;
    assert.equal(mat.transparent, true);
    assert.equal(mat.depthWrite, false);
    assert.equal(mat.opacity, 0.5);
    const overlay = person.character.getObjectByName(`Xray_${skin.name}`) as THREE.SkinnedMesh;
    assert.equal(overlay.visible, false);
    assert.equal((overlay.material as THREE.ShaderMaterial).uniforms.uOpacity.value, 0);
  }
  bundle.dispose();
  assert.equal(boneTextureDisposal.mock.callCount(), 1);
});
