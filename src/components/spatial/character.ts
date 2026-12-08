import * as THREE from 'three';
import { ball, bar, box, cylinder, material, type Palette } from './geometry';
import { captureRest } from './rig.ts';

export function createCharacter(c: Palette) {
  const character = new THREE.Group();
  const body = new THREE.Group();
  body.position.set(0, 1.04, 0);
  character.add(body);

  // Sculpted torso in soft-clay rounded profile aligned with murguy-character.glb (Body at y=1.04, total height=2.56).
  const torsoProfile = [
    new THREE.Vector2(0.01, -0.02),
    new THREE.Vector2(0.24, 0.0),
    new THREE.Vector2(0.27, 0.16),
    new THREE.Vector2(0.285, 0.42),
    new THREE.Vector2(0.29, 0.58),
    new THREE.Vector2(0.19, 0.68),
    new THREE.Vector2(0.11, 0.70),
    new THREE.Vector2(0.01, 0.70),
  ];
  const torso = new THREE.Mesh(new THREE.LatheGeometry(torsoProfile, 28), c.tee);
  torso.scale.set(1.04, 1.0, 0.66);
  torso.position.set(0, 0, 0);
  torso.castShadow = true;
  torso.receiveShadow = true;
  body.add(torso);

  // Subtle crewneck rib collar & sculpted neck.
  const collar = new THREE.Mesh(new THREE.TorusGeometry(0.12, 0.018, 10, 24), c.white);
  collar.rotation.x = Math.PI / 2;
  collar.position.set(0, 0.70, 0.01);
  collar.scale.set(1.02, 0.9, 1);
  collar.castShadow = true;
  body.add(collar);
  cylinder(body, 0.095, 0.11, 0.18, [0, 0.77, 0], c.skin);

  // Smooth rounded Pixar/clay head with wavy hair, black glasses, eyes, eyebrows, smile (Head pivot at Body + 0.80 -> y=1.84).
  const head = new THREE.Group();
  head.position.set(0, 0.80, 0);
  body.add(head);

  const headBase = ball(head, [0.248, 0.288, 0.232], [0, 0.30, 0], c.skin);
  headBase.receiveShadow = false;
  ball(head, [0.048, 0.075, 0.036], [-0.252, 0.27, -0.01], c.skin);
  ball(head, [0.048, 0.075, 0.036], [0.252, 0.27, -0.01], c.skin);

  // Dark charcoal-navy wavy hair reaching y = 0.72 relative to Head (2.56 total height).
  ball(head, [0.27, 0.19, 0.25], [0, 0.48, -0.035], c.hair);
  const curls: [number, number, number, number, number][] = [
    [-0.18, 0.51, 0.11, 0.088, 0.3],
    [-0.09, 0.56, 0.12, 0.098, 0.12],
    [0.01, 0.62, 0.11, 0.10, -0.05],
    [0.11, 0.55, 0.11, 0.095, -0.18],
    [0.19, 0.49, 0.09, 0.082, -0.32],
    [-0.14, 0.46, 0.17, 0.07, 0.24],
    [0.13, 0.45, 0.17, 0.072, -0.24],
  ];
  for (const [cx, cy, cz, r, rot] of curls) {
    const lock = ball(head, [r * 1.1, r, r], [cx, cy, cz], c.hair);
    lock.rotation.z = rot;
    lock.castShadow = false;
  }

  const eyes: THREE.Mesh[] = [];
  for (const side of [-1, 1]) {
    ball(head, [0.06, 0.12, 0.08], [side * 0.23, 0.38, -0.03], c.hair).castShadow = false;

    // Matte black rounded rectangular glasses frame + temple (no shadow acne on face).
    const glasses = new THREE.Group();
    glasses.position.set(side * 0.112, 0.275, 0.22);
    head.add(glasses);
    box(glasses, [0.185, 0.02, 0.02], [0, 0.07, 0], c.hair, 0.009).castShadow = false;
    box(glasses, [0.175, 0.019, 0.02], [0, -0.06, 0], c.hair, 0.009).castShadow = false;
    for (const x of [-0.086, 0.086]) {
      box(glasses, [0.02, 0.125, 0.02], [x, 0.005, 0], c.hair, 0.009).castShadow = false;
    }
    bar(head, [side * 0.20, 0.32, 0.215], [side * 0.248, 0.32, -0.02], 0.013, c.hair).castShadow = false;

    // Glossy eyes tracked cleanly via explicit array.
    const eye = ball(head, [0.024, 0.032, 0.014], [side * 0.088, 0.275, 0.22], c.hair);
    eye.userData.baseX = eye.position.x;
    eye.userData.baseY = eye.position.y;
    eye.castShadow = false;
    eye.receiveShadow = false;
    eyes.push(eye);
    const sparkle = ball(eye, [0.32, 0.28, 0.45], [0.28, 0.32, 0.72], c.white);
    sparkle.castShadow = false;
    sparkle.receiveShadow = false;

    // Gentle arched eyebrows.
    const brow = box(head, [0.095, 0.016, 0.016], [side * 0.095, 0.37, 0.205], c.hair, 0.007);
    brow.rotation.z = side * -0.08;
    brow.castShadow = false;
  }
  box(head, [0.056, 0.02, 0.022], [0, 0.31, 0.235], c.hair, 0.006).castShadow = false;
  ball(head, [0.035, 0.04, 0.052], [0, 0.225, 0.232], c.skin).castShadow = false;

  const smile = new THREE.Mesh(new THREE.TorusGeometry(0.05, 0.007, 6, 18, 1.65), c.dark);
  smile.position.set(0.036, 0.165, 0.218);
  smile.rotation.z = 3.88;
  head.add(smile);

  // Arms and sculpted hands (ArmR side=-1, ArmL side=+1; l1=0.34, l2=0.36).
  const arms: { arm: THREE.Group; forearm: THREE.Group }[] = [];
  for (const side of [-1, 1]) {
    const arm = new THREE.Group();
    arm.position.set(side * 0.27, 0.60, 0);
    body.add(arm);

    const sleeve = cylinder(arm, 0.072, 0.088, 0.16, [side * 0.01, -0.07, 0], c.tee);
    sleeve.receiveShadow = false;
    const shoulder = ball(arm, [0.075, 0.075, 0.075], [0, -0.01, 0], c.tee);
    shoulder.receiveShadow = false;

    const upperArm = bar(arm, [0, -0.06, 0], [0, -0.34, 0], 0.052, c.skin);
    upperArm.receiveShadow = false;
    const forearm = new THREE.Group();
    forearm.position.set(0, -0.34, 0);
    arm.add(forearm);
    const lowerArm = bar(forearm, [0, 0, 0], [0, -0.30, 0], 0.046, c.skin);
    lowerArm.receiveShadow = false;

    // Sculpted hand blended smoothly at wrist with contact point at (0, -0.36, 0.01).
    ball(forearm, [0.032, 0.055, 0.04], [0, -0.36, 0.01], c.skin).receiveShadow = false;
    ball(forearm, [0.025, 0.03, 0.022], [0, -0.35, 0.042], c.skin).receiveShadow = false;
    ball(forearm, [0.026, 0.035, 0.032], [0, -0.42, 0.01], c.skin).receiveShadow = false;

    arms.push({ arm, forearm });
  }

  // Trousers + Classic Converse Sneakers (Leg at y=1.04, Shin at y=0.55, sole bottom at y=0.00).
  const legs: { leg: THREE.Group; shin: THREE.Group }[] = [];
  for (const side of [-1, 1]) {
    const leg = new THREE.Group();
    leg.position.set(side * 0.135, 0, 0);
    body.add(leg);
    cylinder(leg, 0.105, 0.092, 0.50, [0, -0.24, 0], c.trousers);
    const shin = new THREE.Group();
    shin.position.set(0, -0.49, 0);
    leg.add(shin);
    cylinder(shin, 0.09, 0.08, 0.42, [0, -0.20, 0], c.trousers);
    const cuff = new THREE.Mesh(new THREE.TorusGeometry(0.078, 0.012, 8, 22), c.trousers);
    cuff.rotation.x = Math.PI / 2;
    cuff.position.set(0, -0.40, 0);
    shin.add(cuff);
    cylinder(shin, 0.06, 0.06, 0.05, [0, -0.43, 0.01], c.sole, 18);

    const shoe = new THREE.Group();
    shoe.position.set(0, -0.50, 0.05);
    shin.add(shoe);
    box(shoe, [0.18, 0.04, 0.35], [0, -0.03, 0.03], c.sole, 0.018);
    box(shoe, [0.184, 0.008, 0.354], [0, -0.018, 0.03], c.hair, 0.003);
    box(shoe, [0.165, 0.10, 0.29], [0, 0.035, 0.01], c.shoe, 0.055);
    ball(shoe, [0.084, 0.045, 0.08], [0, 0.015, 0.13], c.sole);
    for (let i = 0; i < 3; i++) {
      bar(shoe, [-0.052, 0.088, 0.015 + i * 0.038], [0.052, 0.088, 0.045 + i * 0.038], 0.007, c.sole);
      bar(shoe, [0.052, 0.088, 0.015 + i * 0.038], [-0.052, 0.088, 0.045 + i * 0.038], 0.007, c.sole);
    }
    legs.push({ leg, shin });
  }

  // Preserve the shared rig shape without rendering the legacy brain.
  const brain = new THREE.Group();
  head.add(brain);
  brain.visible = false;

  const surfaces: THREE.Mesh[] = [];
  const shadowCasters = new Set<THREE.Mesh>();
  const shadowReceivers = new Set<THREE.Mesh>();
  const bodyMaterials: THREE.MeshStandardMaterial[] = [];
  body.traverse((node) => {
    if (!(node instanceof THREE.Mesh) || brain.getObjectById(node.id)) return;
    if (node.castShadow) shadowCasters.add(node);
    if (node.receiveShadow) shadowReceivers.add(node);
    const original = node.material as THREE.MeshStandardMaterial;
    const copy = original.clone();
    copy.transparent = true;
    node.material = copy;
    bodyMaterials.push(copy);
    surfaces.push(node);
  });

  function scan(opacity: number, xray = true) {
    body.visible = true;
    if (!xray) brain.visible = false;
    const fading = opacity <= 0.98;
    for (const surface of surfaces) {
      surface.visible = opacity > 0.002;
      surface.castShadow = opacity > 0.98 && shadowCasters.has(surface);
      surface.receiveShadow = opacity > 0.98 && shadowReceivers.has(surface);
    }
    for (const mat of bodyMaterials) {
      if (mat.transparent !== fading) {
        mat.transparent = fading;
        mat.needsUpdate = true;
      }
      mat.opacity = opacity;
      mat.depthWrite = !fading;
    }
  }

  const rest = captureRest(character, [
    body,
    head,
    ...arms.flatMap((a) => [a.arm, a.forearm]),
    ...legs.flatMap((l) => [l.leg, l.shin]),
  ]);

  return {
    character,
    body,
    head,
    eyes,
    arms,
    armReach: [
      { l1: 0.34, l2: 0.36 },
      { l1: 0.34, l2: 0.36 },
    ],
    legs,
    brain,
    rest,
    scan,
  };
}
