import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { applyMaterialCraftMaps } from './geometry.ts';
import { captureRest, type RigRest } from './rig.ts';

export type LoadedCharacter = {
  character: THREE.Group;
  body: THREE.Object3D;
  head: THREE.Object3D;
  eyes: THREE.Mesh[];
  arms: { arm: THREE.Object3D; forearm: THREE.Object3D }[];
  armReach?: { l1: number; l2: number; lowerRestDirection?: THREE.Vector3 }[];
  legs: { leg: THREE.Object3D; shin: THREE.Object3D }[];
  brain: THREE.Object3D;
  rest: RigRest;
  scan: (opacity: number, xray?: boolean) => void;
};

function createXrayMaterial() {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.FrontSide,
    uniforms: {
      uOpacity: { value: 0 },
    },
    vertexShader: `
      #include <common>
      #include <skinning_pars_vertex>
      varying vec3 vNormalView;
      varying vec3 vViewDir;
      void main() {
        #include <beginnormal_vertex>
        #include <skinbase_vertex>
        #include <skinnormal_vertex>
        #include <begin_vertex>
        #include <skinning_vertex>
        vec4 mvPos = modelViewMatrix * vec4(transformed, 1.0);
        vNormalView = normalize(normalMatrix * objectNormal);
        vViewDir = normalize(-mvPos.xyz);
        gl_Position = projectionMatrix * mvPos;
      }
    `,
    fragmentShader: `
      uniform float uOpacity;
      varying vec3 vNormalView;
      varying vec3 vViewDir;
      void main() {
        float ndotv = abs(dot(normalize(vNormalView), normalize(vViewDir)));
        float fresnel = pow(1.0 - clamp(ndotv, 0.0, 1.0), 1.85);
        vec3 core = vec3(0.16, 0.38, 0.72);
        vec3 rim = vec3(0.58, 0.86, 1.0);
        vec3 color = mix(core, rim, fresnel);
        float alpha = uOpacity * mix(0.13, 0.72, fresnel);
        gl_FragColor = vec4(color, alpha);
      }
    `,
  });
}

function findNode(root: THREE.Object3D, name: string): THREE.Object3D | undefined {
  return root.getObjectByName(name) ?? undefined;
}

function asObject(obj: THREE.Object3D | undefined): THREE.Object3D {
  return obj ?? new THREE.Group();
}

function findFirstMesh(obj: THREE.Object3D | undefined): THREE.Mesh | null {
  let found: THREE.Mesh | null = null;
  obj?.traverse((n) => {
    if (!found && n instanceof THREE.Mesh) found = n;
  });
  return found;
}

const NO_FACE_SHADOW_PREFIXES = [
  'HeadMesh',
  'Glasses',
  'GlassesFrame',
  'GlassesLens',
  'Ear_',
  'Brow',
  'EyeR',
  'EyeL',
  'Nose',
  'Smile',
  'Hair',
  'UpperArm',
  'LowerArm',
  'Sleeve',
  'Palm',
  'Thumb',
  'Finger',
];

export type LoadedAssets = {
  person: LoadedCharacter;
  room: THREE.Group;
  contact: THREE.Group;
  dispose: () => void;
};

export async function loadBlenderAssets(): Promise<LoadedAssets> {
  const ownedTextures = new Set<THREE.Texture>();
  const materials = new Set<THREE.Material>();
  const geometries = new Set<THREE.BufferGeometry>();
  const roots: THREE.Group[] = [];
  const skeletons = new Set<THREE.Skeleton>();
  let disposed = false;

  function collectResources() {
    for (const root of roots) {
      root.traverse((node) => {
        if (!(node instanceof THREE.Mesh)) return;
        geometries.add(node.geometry);
        if (node instanceof THREE.SkinnedMesh) skeletons.add(node.skeleton);
        for (const material of Array.isArray(node.material) ? node.material : [node.material]) {
          materials.add(material);
          for (const value of Object.values(material)) {
            if (value instanceof THREE.Texture) ownedTextures.add(value);
          }
        }
      });
    }
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    collectResources();
    for (const skeleton of skeletons) skeleton.dispose();
    skeletons.clear();
    for (const geometry of geometries) geometry.dispose();
    for (const material of materials) material.dispose();
    for (const texture of ownedTextures) texture.dispose();
    geometries.clear();
    materials.clear();
    ownedTextures.clear();
    roots.length = 0;
  }

  const loader = new GLTFLoader();
  const results = await Promise.allSettled([
    loader.loadAsync('/models/murguy-character.glb'),
    loader.loadAsync('/models/murguy-hero-room.glb'),
    loader.loadAsync('/models/murguy-contact-desk.glb'),
  ]);
  for (const result of results) {
    if (result.status === 'fulfilled') roots.push(result.value.scene);
  }
  collectResources();
  const failure = results.find((result) => result.status === 'rejected');
  if (failure) {
    dispose();
    throw failure.reason;
  }

  try {
    // Capture original maps before craft maps replace them, and process shared materials once.
    for (const material of materials) {
      if (material instanceof THREE.MeshStandardMaterial) applyMaterialCraftMaps(material, ownedTextures);
    }
    const [character, room, contact] = roots;

    const body = asObject(findNode(character, 'Body'));
    const head = asObject(findNode(body, 'Head'));
    const brain = asObject(findNode(head, 'Brain'));
    brain.visible = false;

    const armR = asObject(findNode(body, 'ArmR'));
    const forearmR = asObject(findNode(armR, 'ForearmR'));
    const armL = asObject(findNode(body, 'ArmL'));
    const forearmL = asObject(findNode(armL, 'ForearmL'));
    const legR = asObject(findNode(body, 'LegR'));
    const shinR = asObject(findNode(legR, 'ShinR'));
    const legL = asObject(findNode(body, 'LegL'));
    const shinL = asObject(findNode(legL, 'ShinL'));
    const handContactR = findNode(forearmR, 'HandContactR') ?? findNode(character, 'HandContactR');
    const handContactL = findNode(forearmL, 'HandContactL') ?? findNode(character, 'HandContactL');
    character.updateMatrixWorld(true);
    const measureArmReach = (arm: THREE.Object3D, forearm: THREE.Object3D, handContact?: THREE.Object3D) => {
      if (!handContact) return { l1: 0.34, l2: 0.36 };
      const pArm = arm.getWorldPosition(new THREE.Vector3());
      const pFore = forearm.getWorldPosition(new THREE.Vector3());
      const pHand = handContact.getWorldPosition(new THREE.Vector3());
      const l1 = pArm.distanceTo(pFore);
      const l2 = pFore.distanceTo(pHand);
      const lowerRestDirection = pHand.sub(pFore).normalize()
        .applyQuaternion(character.getWorldQuaternion(new THREE.Quaternion()).invert());
      return l1 > 1e-3 && l2 > 1e-3 ? { l1, l2, lowerRestDirection } : { l1: 0.34, l2: 0.36 };
    };
    const armReach = [
      measureArmReach(armR, forearmR, handContactR),
      measureArmReach(armL, forearmL, handContactL),
    ];
    const rest = captureRest(character, [body, head, armR, forearmR, armL, forearmL, legR, shinR, legL, shinL]);

    const eyes: THREE.Mesh[] = [];
    for (const eyeName of ['EyeR', 'EyeL']) {
      const eyeNode = findNode(head, eyeName);
      const mesh = eyeNode instanceof THREE.Mesh ? eyeNode : findFirstMesh(eyeNode);
      if (mesh) {
        mesh.userData.baseX = mesh.position.x;
        mesh.userData.baseY = mesh.position.y;
        eyes.push(mesh);
      }
    }

    const xrayMat = createXrayMaterial();
    materials.add(xrayMat);
    const xrayMeshes: THREE.Mesh[] = [];
    const surfaces: THREE.Mesh[] = [];
    const shadowCasters = new Set<THREE.Mesh>();
    const shadowReceivers = new Set<THREE.Mesh>();
    const bodyMaterials: THREE.MeshStandardMaterial[] = [];

    // Collect real meshes first so adding X-ray overlay siblings never recurses
    const originalMeshes: THREE.Mesh[] = [];
    character.traverse((node) => {
      if (node instanceof THREE.Mesh) originalMeshes.push(node);
    });

    for (const mesh of originalMeshes) {
      const inBrain = Boolean(brain.getObjectById(mesh.id));
      if (inBrain) {
        mesh.castShadow = false;
        mesh.receiveShadow = false;
        mesh.renderOrder = 1;
        continue;
      }

      if (mesh instanceof THREE.SkinnedMesh) {
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        mesh.frustumCulled = false;
        shadowCasters.add(mesh);
        shadowReceivers.add(mesh);
      } else {
        const skipFaceShadow = NO_FACE_SHADOW_PREFIXES.some((p) => mesh.name.startsWith(p));
        mesh.castShadow = !skipFaceShadow || mesh.name.startsWith('UpperArm') || mesh.name.startsWith('LowerArm') || mesh.name.startsWith('Sleeve');
        mesh.receiveShadow = !skipFaceShadow;
        if (mesh.castShadow) shadowCasters.add(mesh);
        if (mesh.receiveShadow) shadowReceivers.add(mesh);
      }

      const clonedMat = (mesh.material as THREE.MeshStandardMaterial).clone();
      materials.add(clonedMat);
      const originallyTransparent = clonedMat.transparent || Boolean(clonedMat.alphaMap) || clonedMat.opacity < 0.99;
      clonedMat.userData.originallyTransparent = originallyTransparent;
      clonedMat.transparent = originallyTransparent;
      clonedMat.depthWrite = !originallyTransparent;
      mesh.material = clonedMat;
      bodyMaterials.push(clonedMat);
      surfaces.push(mesh);

      // Attach matching translucent icy-blue Fresnel X-ray shell on major silhouette parts
      if (!['Catchlight', 'Eye', 'Eyelash', 'Eyebrow', 'Lens', 'Teeth', 'Tongue'].some((skip) => mesh.name.includes(skip))) {
        const xray = mesh instanceof THREE.SkinnedMesh
          ? new THREE.SkinnedMesh(mesh.geometry, xrayMat)
          : new THREE.Mesh(mesh.geometry, xrayMat);
        xray.name = `Xray_${mesh.name}`;
        xray.position.copy(mesh.position);
        xray.rotation.copy(mesh.rotation);
        xray.scale.copy(mesh.scale);
        xray.castShadow = false;
        xray.receiveShadow = false;
        xray.renderOrder = 2;
        xray.visible = false;
        mesh.parent?.add(xray);
        if (xray instanceof THREE.SkinnedMesh && mesh instanceof THREE.SkinnedMesh) {
          xray.bind(mesh.skeleton, mesh.bindMatrix);
          xray.frustumCulled = false;
        }
        xrayMeshes.push(xray);
      }
    }

    function scan(opacity: number, xray = true) {
      body.visible = true;
      const fading = opacity <= 0.98;
      const xrayAlpha = xray && opacity < 0.98 ? Math.min(1, (0.98 - opacity) * 2.1) : 0;
      xrayMat.uniforms.uOpacity.value = xrayAlpha;
      for (const xm of xrayMeshes) {
        xm.visible = xray && xrayAlpha > 0.01;
      }
      if (!xray) brain.visible = false;
      for (const surface of surfaces) {
        surface.visible = opacity > 0.002;
        surface.castShadow = opacity > 0.98 && shadowCasters.has(surface);
        surface.receiveShadow = opacity > 0.98 && shadowReceivers.has(surface);
      }
      for (const mat of bodyMaterials) {
        const originallyTransparent = Boolean(mat.userData.originallyTransparent);
        const needTransparent = fading || originallyTransparent;
        if (mat.transparent !== needTransparent) {
          mat.transparent = needTransparent;
          mat.needsUpdate = true;
        }
        mat.opacity = originallyTransparent ? Math.min(opacity, 0.25) : opacity;
        mat.depthWrite = opacity > 0.98 && !originallyTransparent;
      }
    }

    const processPropScene = (root: THREE.Group) => {
      root.traverse((node) => {
        if (!(node instanceof THREE.Mesh)) return;
        node.castShadow = true;
        node.receiveShadow = true;
      });
      return root;
    };

    return {
      person: {
        character,
        body,
        head,
        eyes,
        arms: [
          { arm: armR, forearm: forearmR },
          { arm: armL, forearm: forearmL },
        ],
        armReach,
        legs: [
          { leg: legR, shin: shinR },
          { leg: legL, shin: shinL },
        ],
        brain,
        rest,
        scan,
      },
      room: processPropScene(room),
      contact: processPropScene(contact),
      dispose,
    };
  } catch (error) {
    dispose();
    throw error;
  }
}
