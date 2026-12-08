import * as THREE from 'three';
import { ball, bar, box, cylinder, type Palette } from './geometry';

export function createRoom(c: Palette) {
  const room = new THREE.Group();

  // Crisp L-shaped white studio corner (-X left wall, -Z back wall) & smooth studio floor at y=0.
  box(room, [4.44, 0.14, 5.24], [-0.02, -0.07, -0.02], c.cream, 0.1);
  box(room, [0.18, 3.7, 5.24], [-2.15, 1.71, -0.02], c.wall, 0.08);
  box(room, [4.44, 3.7, 0.18], [-0.02, 1.71, -2.55], c.wall, 0.08);

  // White beveled tabletop along -X wall (top strictly at y=1.08) + cobalt-blue legs & desk mat.
  box(room, [1.36, 0.12, 3.35], [-1.12, 1.02, -0.25], c.white, 0.1);
  for (const z of [-1.8, 1.3]) {
    box(room, [1.2, 0.96, 0.13], [-1.12, 0.48, z], c.blue, 0.06);
  }
  box(room, [0.68, 0.014, 1.95], [-0.88, 1.087, -0.22], c.blue, 0.01);

  function monitor(z: number, angle: number, variant: string) {
    const group = new THREE.Group();
    group.position.set(-1.52, 1.56, z);
    group.rotation.y = Math.PI / 2 + angle;
    room.add(group);
    box(group, [1.26, 0.78, 0.08], [0, 0.07, 0], c.hair, 0.05);
    box(group, [1.16, 0.68, 0.02], [0, 0.07, 0.045], variant === 'dashboard' ? c.white : c.screen, 0.03);
    bar(group, [0, -0.32, -0.01], [0, -0.47, 0.03], 0.04, c.hair);
    box(group, [0.42, 0.026, 0.25], [0, -0.467, 0.03], c.hair, 0.02);
    if (variant === 'code') {
      const colors = [c.cyan, c.soft, c.pink, c.cream, c.cyan];
      for (let i = 0; i < 8; i++) {
        const length = [0.42, 0.58, 0.32, 0.48, 0.24][i % 5];
        box(
          group,
          [length, 0.016, 0.008],
          [-0.31 + length / 2 + (i % 3) * 0.025, 0.31 - i * 0.056, 0.06],
          colors[i % 5],
          0.002,
        );
      }
      box(group, [0.14, 0.54, 0.009], [-0.45, 0.07, 0.06], c.blue, 0.01);
    } else {
      box(group, [0.19, 0.54, 0.009], [-0.42, 0.07, 0.06], c.blue, 0.012);
      box(group, [0.72, 0.15, 0.009], [0.12, 0.24, 0.06], c.soft, 0.016);
      for (let i = 0; i < 3; i++) {
        box(group, [0.21, 0.15, 0.009], [-0.12 + i * 0.24, 0.05, 0.06], i === 1 ? c.blue : c.soft, 0.012);
      }
      box(group, [0.72, 0.14, 0.009], [0.12, -0.13, 0.06], c.blue, 0.012);
    }
  }
  monitor(0.5, 0.12, 'dashboard');
  monitor(-0.92, -0.12, 'code');

  // Keyboard (around (-0.70, 1.11, 0.02)), mouse ((-0.68, 1.12, -0.58)), coffee mug, and pencil cup.
  const keyboard = box(room, [0.28, 0.03, 0.82], [-0.7, 1.109, 0.02], c.white, 0.022);
  for (let row = 0; row < 3; row++) {
    for (let col = 0; col < 9; col++) {
      box(keyboard, [0.052, 0.012, 0.068], [-0.075 + row * 0.075, 0.02, -0.32 + col * 0.08], c.soft, 0.006);
    }
  }
  ball(room, [0.1, 0.024, 0.06], [-0.68, 1.118, -0.58], c.white);

  cylinder(room, 0.082, 0.074, 0.17, [-0.74, 1.165, 0.96], c.blue);
  const handle = new THREE.Mesh(new THREE.TorusGeometry(0.05, 0.015, 8, 16), c.blue);
  handle.position.set(-0.64, 1.17, 0.96);
  room.add(handle);

  cylinder(room, 0.076, 0.068, 0.17, [-1.24, 1.165, -1.54], c.blue);
  for (let i = 0; i < 3; i++) {
    bar(room, [-1.26 + i * 0.02, 1.21, -1.54], [-1.27 + i * 0.025, 1.42, -1.53], 0.011, [c.wood, c.cyan, c.pink][i]);
  }

  // Corkboard with wood frame & pinned notes on -Z back wall.
  box(room, [1.24, 0.96, 0.08], [0.55, 2.25, -2.42], c.wood, 0.04);
  box(room, [1.1, 0.82, 0.03], [0.55, 2.25, -2.38], c.cork, 0.02);
  for (let i = 0; i < 3; i++) {
    const nx = [0.26, 0.52, 0.84][i];
    const ny = [2.38, 2.09, 2.26][i];
    const note = box(room, [0.23, 0.24, 0.015], [nx, ny, -2.36], i === 2 ? c.cyan : c.white, 0.01);
    note.rotation.z = [0.12, -0.06, 0.15][i];
    ball(room, [0.022, 0.022, 0.016], [nx, ny + 0.08, -2.345], c.blue);
  }

  // Floating white shelf + blue & white books on -Z back wall.
  box(room, [1.06, 0.09, 0.36], [-1.1, 2.45, -2.28], c.white, 0.03);
  for (let i = 0; i < 4; i++) {
    const book = box(
      room,
      [0.105, 0.41 + 0.02 * (i % 2), 0.26],
      [-1.5 + i * 0.12, 2.71, -2.29],
      [c.white, c.blue, c.cyan, c.blue][i],
      0.015,
    );
    book.rotation.z = i === 3 ? -0.25 : 0;
  }

  // White ceramic pot with lush vertical snake plant leaves at front-left floor (-0.85, 0, +1.85).
  cylinder(room, 0.28, 0.21, 0.44, [-0.85, 0.22, 1.85], c.white);
  cylinder(room, 0.24, 0.24, 0.02, [-0.85, 0.44, 1.85], c.hair);
  for (let i = 0; i < 9; i++) {
    const a = (i / 9) * Math.PI * 2 + 0.2;
    const h = 0.42 + (i % 3) * 0.14;
    const leaf = ball(
      room,
      [0.085, h, 0.03],
      [-0.85 + Math.sin(a) * 0.11, 0.68 + h * 0.22, 1.85 + Math.cos(a) * 0.11],
      i % 2 === 0 ? c.plant : c.plantDark,
    );
    leaf.rotation.y = a;
    leaf.rotation.z = Math.sin(a) * 0.2;
    leaf.rotation.x = Math.cos(a) * 0.16;
  }

  // Modern white ergonomic office chair at (+0.02, 0.56, -0.20) facing -X.
  box(room, [0.78, 0.12, 0.84], [0.02, 0.56, -0.2], c.white, 0.1);
  box(room, [0.14, 0.68, 0.78], [0.38, 1.02, -0.2], c.white, 0.1);
  for (const side of [-1, 1]) {
    const az = -0.2 + side * 0.39;
    bar(room, [-0.15, 0.6, az], [-0.1, 0.82, az], 0.034, c.white);
    bar(room, [-0.1, 0.82, az], [0.24, 0.82, az], 0.034, c.white);
    bar(room, [0.24, 0.82, az], [0.22, 0.6, az], 0.034, c.white);
  }
  bar(room, [0.02, 0.5, -0.2], [0.02, 0.16, -0.2], 0.052, c.soft);
  for (let i = 0; i < 5; i++) {
    const a = (i * Math.PI * 2) / 5;
    const x = 0.02 + Math.sin(a) * 0.42;
    const z = -0.2 + Math.cos(a) * 0.42;
    bar(room, [0.02, 0.16, -0.2], [x, 0.09, z], 0.025, c.white);
    ball(room, [0.048, 0.052, 0.048], [x, 0.052, z], c.hair);
  }

  return room;
}

export function createContactDesk(c: Palette) {
  const desk = new THREE.Group();

  // Clean waterfall blue desk matching murguy-contact-desk.glb (top at y=1.18, x in [-1.73, +1.73]).
  box(desk, [3.46, 0.14, 1.3], [0, 1.11, -0.3], c.blue, 0.1);
  for (const x of [-1.64, 1.64]) {
    box(desk, [0.16, 1.12, 1.24], [x, 0.56, -0.3], c.blue, 0.08);
  }

  // Slim left blue desk lamp.
  cylinder(desk, 0.14, 0.16, 0.04, [-1.42, 1.2, -0.52], c.blue);
  bar(desk, [-1.42, 1.22, -0.52], [-1.42, 1.82, -0.52], 0.022, c.blue);
  box(desk, [0.32, 0.03, 0.07], [-1.28, 1.82, -0.52], c.blue, 0.012);

  for (const [index, x] of [-0.68, 0.68].entries()) {
    const screen = new THREE.Group();
    screen.position.set(x, 1.66, -0.72);
    screen.rotation.y = index ? -0.06 : 0.06;
    desk.add(screen);
    box(screen, [1.22, 0.74, 0.08], [0, 0, 0], c.hair, 0.04);
    box(screen, [1.14, 0.66, 0.02], [0, 0, 0.045], c.soft, 0.02);
    bar(screen, [0, -0.36, -0.01], [0, -0.47, 0.03], 0.04, c.hair);
    box(screen, [0.38, 0.03, 0.24], [0, -0.465, 0.03], c.hair, 0.018);
  }

  // Dark keyboard + mouse on contact desk.
  box(desk, [0.88, 0.036, 0.26], [-0.04, 1.198, -0.05], c.hair, 0.025);
  ball(desk, [0.075, 0.03, 0.11], [0.56, 1.198, -0.04], c.hair);

  // Desk figurines: Naruto (left) and Killua (right).
  for (const [index, x] of [-1.12, 1.22].entries()) {
    const figure = new THREE.Group();
    figure.position.set(x, 1.19, -0.02);
    desk.add(figure);
    cylinder(figure, 0.11, 0.11, 0.02, [0, 0, 0], c.hair);
    const outfit = index
      ? c.white
      : new THREE.MeshStandardMaterial({ color: '#EE8B26', roughness: 0.72 });
    box(figure, [0.14, 0.18, 0.1], [0, 0.19, 0], outfit, 0.035);
    for (const side of [-1, 1]) {
      bar(figure, [side * 0.085, 0.25, 0], [side * 0.12, 0.14, 0.02], 0.026, outfit);
      box(figure, [0.048, 0.1, 0.056], [side * 0.042, 0.055, 0], index ? c.blue : outfit, 0.012);
      ball(figure, [0.014, 0.018, 0.009], [side * 0.028, 0.33, 0.065], c.hair);
    }
    ball(figure, [0.085, 0.092, 0.072], [0, 0.33, 0], c.skin);
    const hair = index
      ? c.soft
      : new THREE.MeshStandardMaterial({ color: '#F3C951', roughness: 0.7 });
    ball(figure, [0.092, 0.052, 0.075], [0, 0.39, -0.01], hair);
    for (let i = 0; i < 7; i++) {
      const spike = new THREE.Mesh(new THREE.ConeGeometry(0.028, 0.1, 5), hair);
      spike.position.set((i - 3) * 0.022, 0.43 + (i % 2) * 0.012, 0.004);
      spike.rotation.z = (3 - i) * 0.21;
      figure.add(spike);
    }
    if (!index) box(figure, [0.16, 0.028, 0.02], [0, 0.37, 0.065], c.blue, 0.007);
    else box(figure, [0.15, 0.03, 0.1], [0, 0.26, 0], c.blue, 0.01);
  }

  // Red Gibson electric guitar + amp positioned cleanly beside the right side of the desk.
  const guitar = new THREE.Group();
  guitar.position.set(2.08, 0.16, 0.16);
  guitar.rotation.z = 0.08;
  guitar.rotation.y = -0.18;
  desk.add(guitar);
  const outline = new THREE.Shape();
  outline.moveTo(0, 0);
  outline.bezierCurveTo(-0.36, -0.05, -0.41, 0.25, -0.2, 0.44);
  outline.bezierCurveTo(-0.1, 0.52, -0.25, 0.6, -0.18, 0.72);
  outline.lineTo(-0.05, 0.6);
  outline.lineTo(0.05, 0.6);
  outline.lineTo(0.18, 0.72);
  outline.bezierCurveTo(0.25, 0.6, 0.1, 0.52, 0.2, 0.44);
  outline.bezierCurveTo(0.41, 0.25, 0.36, -0.05, 0, 0);
  const guitarBody = new THREE.Mesh(
    new THREE.ExtrudeGeometry(outline, {
      depth: 0.09,
      bevelEnabled: true,
      bevelSegments: 3,
      steps: 1,
      bevelSize: 0.028,
      bevelThickness: 0.02,
      curveSegments: 16,
    }),
    c.red,
  );
  guitarBody.castShadow = true;
  guitar.add(guitarBody);
  box(guitar, [0.095, 0.84, 0.045], [0, 0.96, 0.065], c.hair, 0.012);
  box(guitar, [0.125, 0.2, 0.052], [0, 1.46, 0.065], c.red, 0.018);
  for (const y of [0.28, 0.44]) box(guitar, [0.16, 0.048, 0.02], [0, y, 0.125], c.soft, 0.007);
  box(guitar, [0.18, 0.04, 0.02], [0, 0.17, 0.125], c.hair, 0.004);
  for (let i = 0; i < 6; i++) bar(guitar, [-0.028 + i * 0.011, 0.18, 0.14], [-0.028 + i * 0.011, 1.5, 0.1], 0.0022, c.soft);
  for (const x of [-0.095, 0.095]) {
    for (let i = 0; i < 3; i++) ball(guitar, [0.019, 0.018, 0.019], [x, 1.38 + i * 0.052, 0.065], c.soft);
  }
  bar(desk, [1.88, 0, 0.28], [2.08, 0.42, 0.06], 0.018, c.hair);
  bar(desk, [2.28, 0, 0.28], [2.08, 0.42, 0.06], 0.018, c.hair);

  box(desk, [0.62, 0.56, 0.34], [2.48, 0.28, -0.42], c.hair, 0.048);
  box(desk, [0.52, 0.4, 0.022], [2.48, 0.25, -0.24], c.screen, 0.018);
  for (let i = 0; i < 4; i++) ball(desk, [0.015, 0.015, 0.012], [2.3 + i * 0.08, 0.5, -0.23], c.soft);

  return desk;
}
