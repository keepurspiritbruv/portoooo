import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { captureRest, poseJoint, poseJointQuat, solveTwoBoneArm } from '../src/components/spatial/rig.ts';

function buildGlbStyleArmRig() {
  const root = new THREE.Group();
  const body = new THREE.Group();
  body.position.set(0, 1.04, 0);
  root.add(body);

  // Match murguy-character.glb Arm/Forearm orientation: Arm has 180-deg rotation around X so local +Y points down.
  const arm = new THREE.Group();
  arm.position.set(-0.27, 0.6, 0);
  arm.quaternion.set(1, 0, 0, 0);
  body.add(arm);

  const forearm = new THREE.Group();
  forearm.position.set(0, 0.34, 0);
  arm.add(forearm);

  const handContact = new THREE.Group();
  handContact.position.set(0, 0.36, 0);
  forearm.add(handContact);

  const rest = captureRest(root, [body, arm, forearm]);
  return { root, body, arm, forearm, handContact, rest };
}

function assertFiniteQuat(q: THREE.Quaternion) {
  assert.ok(Number.isFinite(q.x) && Number.isFinite(q.y) && Number.isFinite(q.z) && Number.isFinite(q.w));
  assert.ok(Math.abs(q.length() - 1) < 1e-5, `expected unit quaternion, got len=${q.length()}`);
}

test('poseJointQuat applies root-space quaternions across rotated bone rest frames and falls back cleanly', () => {
  const { root, body, arm, forearm, handContact, rest } = buildGlbStyleArmRig();
  const qForward = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, -1, 0), new THREE.Vector3(0, 0, 1));
  poseJointQuat(rest, arm, qForward);
  root.updateMatrixWorld(true);

  const shoulderPos = arm.getWorldPosition(new THREE.Vector3());
  const handPos = handContact.getWorldPosition(new THREE.Vector3());
  const limbDir = handPos.sub(shoulderPos).normalize();
  assert.ok(limbDir.distanceTo(new THREE.Vector3(0, 0, 1)) < 1e-5);

  // Unregistered joint falls back directly to joint.quaternion.copy(qRoot).
  const stray = new THREE.Group();
  poseJointQuat(rest, stray, qForward);
  assert.ok(stray.quaternion.angleTo(qForward) < 1e-6);
  void body;
  void forearm;
});

test('solveTwoBoneArm places HandContact accurately at Hero keyboard and mouse targets', () => {
  const l1 = 0.34;
  const l2 = 0.36;
  const bodyPitch = 0.1;

  const cases = [
    {
      name: 'Hero Mouse (ArmR)',
      side: -1,
      worldTarget: new THREE.Vector3(-0.62, 1.152, -0.56),
      poleDir: new THREE.Vector3(-0.65, -0.55, -0.6),
    },
    {
      name: 'Hero Keyboard (ArmL)',
      side: 1,
      worldTarget: new THREE.Vector3(-0.64, 1.148, 0.08),
      poleDir: new THREE.Vector3(0.65, -0.55, -0.6),
    },
  ];

  for (const c of cases) {
    const { root, body, arm, forearm, handContact, rest } = buildGlbStyleArmRig();
    arm.position.x = c.side * 0.27;
    // Re-capture rest for left vs right side
    const sideRest = captureRest(root, [body, arm, forearm]);

    root.position.set(-0.06, -0.3, -0.2);
    root.rotation.y = -Math.PI / 2;
    poseJoint(sideRest, body, bodyPitch, 0, 0);
    root.updateMatrixWorld(true);

    const shoulderWorld = arm.getWorldPosition(new THREE.Vector3());
    const qBodyDelta = new THREE.Quaternion().setFromEuler(new THREE.Euler(bodyPitch, 0, 0));
    const invBodyWorld = root.quaternion.clone().multiply(qBodyDelta).invert();
    const relTarget = c.worldTarget.clone().sub(shoulderWorld).applyQuaternion(invBodyWorld);

    const sol = solveTwoBoneArm(new THREE.Vector3(0, 0, 0), relTarget, l1, l2, c.poleDir);
    assertFiniteQuat(sol.upperQuat);
    assertFiniteQuat(sol.lowerQuat);

    // Analytic solution hits target and respects exact segment lengths and pole direction.
    assert.ok(sol.endPos.distanceTo(relTarget) < 1e-4, `${c.name} endPos error=${sol.endPos.distanceTo(relTarget)}`);
    assert.ok(Math.abs(sol.elbowPos.length() - l1) < 1e-4);
    assert.ok(Math.abs(sol.endPos.distanceTo(sol.elbowPos) - l2) < 1e-4);
    assert.ok(sol.elbowPos.dot(c.poleDir) > 0, `${c.name} elbow should bend toward poleDir`);

    // Applying upperQuat and lowerQuat aligns limb axes and lands HandContact within < 1e-4 of target.
    const uDir = sol.elbowPos.clone().normalize();
    const fDir = sol.endPos.clone().sub(sol.elbowPos).normalize();
    const restDown = new THREE.Vector3(0, -1, 0);
    assert.ok(restDown.clone().applyQuaternion(sol.upperQuat).distanceTo(uDir) < 1e-4);
    assert.ok(restDown.clone().applyQuaternion(sol.upperQuat.clone().multiply(sol.lowerQuat)).distanceTo(fDir) < 1e-4);

    poseJointQuat(sideRest, arm, sol.upperQuat);
    poseJointQuat(sideRest, forearm, sol.lowerQuat);
    root.updateMatrixWorld(true);
    const actualHandWorld = handContact.getWorldPosition(new THREE.Vector3());
    assert.ok(
      actualHandWorld.distanceTo(c.worldTarget) < 1e-4,
      `${c.name} HandContact world err=${actualHandWorld.distanceTo(c.worldTarget)}`,
    );
    void rest;
  }
});

test('solveTwoBoneArm aligns (0, -1, 0) cleanly for down-forward upper arm and handles degenerate targets', () => {
  const l1 = 0.34;
  const l2 = 0.36;
  const shoulder = new THREE.Vector3(0, 1.64, 0);

  // Target straight ahead that yields down-forward uDir and up-forward fDir
  const forwardTarget = new THREE.Vector3(0, 1.64, 0.48);
  const sol = solveTwoBoneArm(shoulder, forwardTarget, l1, l2, new THREE.Vector3(0, -1, 0));
  assertFiniteQuat(sol.upperQuat);
  assertFiniteQuat(sol.lowerQuat);
  assert.ok(sol.endPos.distanceTo(forwardTarget) < 1e-4);
  assert.ok(sol.elbowPos.y < shoulder.y);

  // Over-extended unreachable target clamps smoothly without NaN
  const farTarget = new THREE.Vector3(0, 1.64, 5.0);
  const farSol = solveTwoBoneArm(shoulder, farTarget, l1, l2, new THREE.Vector3(-0.5, -0.5, -0.5));
  assertFiniteQuat(farSol.upperQuat);
  assertFiniteQuat(farSol.lowerQuat);
  assert.ok(Math.abs(farSol.endPos.distanceTo(shoulder) - (l1 + l2 - 1e-4)) < 1e-5);

  // Zero-distance target clamps smoothly without NaN
  const zeroSol = solveTwoBoneArm(shoulder, shoulder.clone(), l1, l2, new THREE.Vector3(0, 0, -1));
  assertFiniteQuat(zeroSol.upperQuat);
  assertFiniteQuat(zeroSol.lowerQuat);
  assert.ok(Math.abs(zeroSol.endPos.distanceTo(shoulder) - (Math.abs(l1 - l2) + 1e-4)) < 1e-5);

  // Collinear & zero-length poleDir fall back cleanly without NaN
  const collinearSol = solveTwoBoneArm(shoulder, new THREE.Vector3(0, 1.2, 0.3), l1, l2, new THREE.Vector3(0, -0.44, 0.3));
  assertFiniteQuat(collinearSol.upperQuat);
  assertFiniteQuat(collinearSol.lowerQuat);

  const zeroPoleSol = solveTwoBoneArm(shoulder, new THREE.Vector3(0.2, 1.3, 0.3), l1, l2, new THREE.Vector3(0, 0, 0));
  assertFiniteQuat(zeroPoleSol.upperQuat);
  assertFiniteQuat(zeroPoleSol.lowerQuat);
});
