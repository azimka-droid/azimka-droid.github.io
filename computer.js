// Builds the 3D computer on the main page and lets people turn it by dragging,
// with a click or tap, or with the arrow keys.
// It is made of flat boxes placed with CSS 3D. Without this script the photo is shown alone.
(() => {
  const stage = document.querySelector('.computer');
  const photo = stage.querySelector('img');

  // x, y, z: the centre of the box. w, h, d: width, height, depth. colours: front, sides, top.
  const box = (x, y, z, w, h, d, [front, side, top], className = '') => {
    const faces = [
      [w, h, `rotateY(180deg) translateZ(${d / 2}px)`, side],
      [d, h, `rotateY(-90deg) translateZ(${w / 2}px)`, side],
      [d, h, `rotateY(90deg) translateZ(${w / 2}px)`, side],
      [w, d, `rotateX(90deg) translateZ(${h / 2}px)`, top],
      [w, d, `rotateX(-90deg) translateZ(${h / 2}px)`, side],
      [w, h, `translateZ(${d / 2}px)`, front],
    ];
    return faces.map(([width, height, turn, colour]) => {
      const face = document.createElement('div');
      face.className = className;
      face.style.cssText = `width:${width}px;height:${height}px;margin:${-height / 2}px 0 0 ${-width / 2}px;` +
        `background:${colour};transform:translate3d(${x}px,${y}px,${z}px) ${turn}`;
      return face;
    });
  };

  const glass = 'rgba(255,255,255,.22)';
  const front = box(0, 0, 46, 230, 274, 38, ['#d3d5d7', '#b4b7ba', '#e3e5e7'], 'shell');
  const computer = document.createElement('div');
  computer.className = 'computer-body';
  computer.append(
    ...box(0, 132, -45, 208, 10, 150, ['#a9b0b8', '#8b9198', '#bcc3ca']),      // base
    ...box(4, -42, -26, 170, 116, 76, ['#4a4f57', '#5d6269', '#767c84']),      // screen tube
    ...box(4, -42, -88, 70, 56, 50, ['#6b717a', '#565c64', '#7d848d']),
    ...box(-84, 20, -70, 6, 170, 96, ['#83898f', '#83898f', '#999fa5']),       // circuit board
    ...box(44, 100, -62, 84, 54, 74, ['#c4cad0', '#a6adb5', '#d7dce1']),       // disk drive
    ...box(0, 0, -48, 230, 274, 150, ['transparent', glass, glass], 'glass'),  // see-through back
    ...front);
  const face = front[5];
  face.classList.add('face');
  stage.append(computer);
  face.append(photo);
  stage.classList.add('ready');
  stage.tabIndex = 0;
  stage.setAttribute('role', 'group');
  stage.setAttribute('aria-label', '3D computer. The arrow keys turn it.');

  let x = -12, y = -40, from = null;
  const turn = () => {
    x = Math.max(-45, Math.min(20, x));
    computer.style.setProperty('--x', `${x}deg`);
    computer.style.setProperty('--y', `${y}deg`);
  };
  turn();
  photo.draggable = false;
  stage.addEventListener('pointerdown', event => {
    if (event.button !== 0) return;
    from = { left: event.clientX, top: event.clientY, x, y, moved: false };
    stage.setPointerCapture(event.pointerId);
  });
  stage.addEventListener('pointermove', event => {
    if (!from) return;
    if (Math.hypot(event.clientX - from.left, event.clientY - from.top) > 6) from.moved = true;
    if (!from.moved) return;
    computer.classList.remove('gliding');   // a drag follows the finger at once
    y = from.y + (event.clientX - from.left) * 0.5;
    x = from.x - (event.clientY - from.top) * 0.3;
    turn();
  });
  const glide = (right, down) => {
    computer.classList.add('gliding');
    y += right;
    x += down;
    turn();
  };
  stage.addEventListener('pointerup', () => {
    if (from && !from.moved) glide(45, 0);
    from = null;
  });
  stage.addEventListener('pointercancel', () => { from = null; });
  const keys = { ArrowLeft: [-15, 0], ArrowRight: [15, 0], ArrowUp: [0, 10], ArrowDown: [0, -10] };
  stage.addEventListener('keydown', event => {
    if (!keys[event.key] || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    glide(...keys[event.key]);
  });
})();
