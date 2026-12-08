import * as THREE from 'three';

export type JointRest = { local: THREE.Quaternion; frame: THREE.Quaternion; frameInv: THREE.Quaternion };
export type RigRest = Map<THREE.Object3D, JointRest>;

/** Capture each joint's rest pose, plus its parent's orientation in the root's space. */
export function captureRest(root: THREE.Object3D, joints: THREE.Object3D[]): RigRest {
  root.updateMatrixWorld(true);
  const rootInv = root.getWorldQuaternion(new THREE.Quaternion()).invert();
  const rest: RigRest = new Map();
  for (const joint of joints) {
    const frame = joint.parent
      ? rootInv.clone().multiply(joint.parent.getWorldQuaternion(new THREE.Quaternion()))
      : new THREE.Quaternion();
    rest.set(joint, { local: joint.quaternion.clone(), frame, frameInv: frame.clone().invert() });
  }
  return rest;
}

const euler = new THREE.Euler();
const turn = new THREE.Quaternion();

/** Apply a rotation quaternion expressed in character-root space relative to the joint's rest pose. */
export function poseJointQuat(rest: RigRest, joint: THREE.Object3D, qRoot: THREE.Quaternion) {
  const r = rest.get(joint);
  if (!r) {
    joint.quaternion.copy(qRoot);
    return;
  }
  joint.quaternion.copy(r.frameInv).multiply(qRoot).multiply(r.frame).multiply(r.local);
}

/** Rotate a joint about the character's own axes (x right, y up, z front), as a plain Group would. */
export function poseJoint(rest: RigRest, joint: THREE.Object3D, x: number, y = 0, z = 0) {
  if (!rest.has(joint)) {
    joint.rotation.set(x, y, z);
    return;
  }
  turn.setFromEuler(euler.set(x, y, z));
  poseJointQuat(rest, joint, turn);
}

export type TwoBoneArmSolution = {
  upperQuat: THREE.Quaternion; // rotation of upper arm in character-root space (rest limb points along (0, -1, 0))
  lowerQuat: THREE.Quaternion; // local rotation of forearm relative to upper arm in character-root space
  elbowPos: THREE.Vector3;     // solved elbow position in character-root space
  endPos: THREE.Vector3;       // solved hand contact position in character-root space
};

/** Analytic 2-bone arm IK solver for rest limbs pointing along (0, -1, 0). */
export function solveTwoBoneArm(
  shoulderPos: THREE.Vector3,
  targetPos: THREE.Vector3,
  l1: number,
  l2: number,
  poleDir: THREE.Vector3,
  lowerRestDirection = new THREE.Vector3(0, -1, 0),
): TwoBoneArmSolution {
  const len1 = Math.max(l1, 1e-4);
  const len2 = Math.max(l2, 1e-4);
  const toTarget = targetPos.clone().sub(shoulderPos);
  const rawDist = toTarget.length();
  const minDist = Math.abs(len1 - len2) + 1e-4;
  const maxDist = Math.max(minDist + 1e-4, len1 + len2 - 1e-4);
  const d = THREE.MathUtils.clamp(rawDist, minDist, maxDist);

  const dir = rawDist > 1e-6 ? toTarget.divideScalar(rawDist) : new THREE.Vector3(0, -1, 0);

  const bendDir = poleDir.clone().addScaledVector(dir, -poleDir.dot(dir));
  if (bendDir.lengthSq() < 1e-10) {
    const fallback = Math.abs(dir.z) < 0.9 ? new THREE.Vector3(0, 0, -1) : new THREE.Vector3(1, 0, 0);
    bendDir.copy(fallback).addScaledVector(dir, -fallback.dot(dir));
  }
  bendDir.normalize();

  const cosAlpha = THREE.MathUtils.clamp((len1 * len1 + d * d - len2 * len2) / (2 * len1 * d), -1, 1);
  const sinAlpha = Math.sqrt(Math.max(0, 1 - cosAlpha * cosAlpha));
  const endPos = shoulderPos.clone().addScaledVector(dir, d);
  const elbowPos = shoulderPos
    .clone()
    .addScaledVector(dir, len1 * cosAlpha)
    .addScaledVector(bendDir, len1 * sinAlpha);

  const uDir = elbowPos.clone().sub(shoulderPos).normalize();
  const fDir = endPos.clone().sub(elbowPos).normalize();

  const xAxis = new THREE.Vector3().crossVectors(fDir, uDir);
  if (xAxis.lengthSq() < 1e-12) xAxis.crossVectors(bendDir, dir);
  if (xAxis.lengthSq() < 1e-12) {
    const perp = Math.abs(uDir.x) < 0.9 ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 0, 1);
    xAxis.crossVectors(uDir, perp);
  }
  xAxis.normalize();

  const yUpper = uDir.clone().negate();
  const zUpper = new THREE.Vector3().crossVectors(xAxis, yUpper).normalize();
  const basis = new THREE.Matrix4().makeBasis(xAxis, yUpper, zUpper);
  const upperQuat = new THREE.Quaternion().setFromRotationMatrix(basis);

  const yFore = fDir.clone().negate();
  const zFore = new THREE.Vector3().crossVectors(xAxis, yFore);
  if (zFore.lengthSq() < 1e-12) zFore.copy(zUpper);
  zFore.normalize();
  const xFore = new THREE.Vector3().crossVectors(yFore, zFore).normalize();
  const qForeTotal = new THREE.Quaternion().setFromRotationMatrix(basis.makeBasis(xFore, yFore, zFore));
  // Exported hand contact markers can sit off the forearm's longitudinal axis.
  qForeTotal.multiply(new THREE.Quaternion().setFromUnitVectors(lowerRestDirection, new THREE.Vector3(0, -1, 0)));
  const lowerQuat = upperQuat.clone().invert().multiply(qForeTotal);

  return { upperQuat, lowerQuat, elbowPos, endPos };
}
