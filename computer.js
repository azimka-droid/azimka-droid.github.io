// The 3D Macintosh on the main page. People turn it by dragging, with a click or tap, or with the arrow keys.
// mac/macintosh.glb is the model and images/screen.jpg is the photo on its screen.
// Until the model has loaded, or if it can't, the page shows mac/poster.webp, a picture of the same view.
(async () => {
  const stage = document.querySelector('.computer');
  const poster = stage.querySelector('img');
  const REST = { x: 10, y: -30 };   // the view it starts from, in degrees
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

  let three, model, photo, renderer;
  try {
    three = await import('./mac/three-parts.js');
    renderer = new three.WebGLRenderer({ antialias: true, alpha: true });
    photo = new Image();
    photo.src = stage.dataset.screen;
    [model] = await Promise.all([new three.GLTFLoader().loadAsync('mac/macintosh.glb'), photo.decode()]);
  } catch (error) {
    console.warn('The 3D computer could not start, so its picture stays.', error);
    return;
  }

  // The photo fills the screen: it is cut to the screen's shape, 1.38 times as wide as it is tall.
  const texture = new three.Texture(photo);
  const wide = photo.naturalWidth / photo.naturalHeight / 1.38;
  texture.repeat.set(Math.min(1, 1 / wide), Math.min(1, wide));
  texture.offset.set((1 - texture.repeat.x) / 2, (1 - texture.repeat.y) / 2);
  texture.colorSpace = three.SRGBColorSpace;
  texture.flipY = false;
  texture.anisotropy = 8;
  texture.needsUpdate = true;
  model.scene.traverse(part => {
    if (part.material?.name === 'screen') part.material = new three.MeshBasicMaterial({ map: texture });
  });

  // The model faces +x and stands away from the middle, so it is turned to the front and centred.
  const computer = new three.Group();
  model.scene.rotation.y = -Math.PI / 2;
  model.scene.position.set(-5, -11.5, 50);
  computer.add(model.scene);

  // A soft shadow on the table
  const shade = document.createElement('canvas');
  shade.width = shade.height = 128;
  const pen = shade.getContext('2d');
  const glow = pen.createRadialGradient(64, 64, 0, 64, 64, 64);
  glow.addColorStop(0, 'rgba(0,0,0,.5)');
  glow.addColorStop(.5, 'rgba(0,0,0,.24)');
  glow.addColorStop(1, 'rgba(0,0,0,0)');
  pen.fillStyle = glow;
  pen.fillRect(0, 0, 128, 128);
  const shadow = new three.Mesh(new three.PlaneGeometry(50, 54),
    new three.MeshBasicMaterial({ map: new three.CanvasTexture(shade), transparent: true, depthWrite: false }));
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.set(0, -11.95, 6);
  computer.add(shadow);

  const scene = new three.Scene();
  const lamp = new three.DirectionalLight(0xffffff, 2.1);
  lamp.position.set(-25, 45, 50);
  scene.add(computer, lamp, new three.HemisphereLight(0xffffff, 0x9a9da2, 2.1));
  const camera = new three.PerspectiveCamera(32, 1, 1, 500);
  camera.position.z = 110;

  let { x, y } = REST, shownX = x, shownY = y, frame = 0, last = 0;
  const draw = () => {
    computer.rotation.set(shownX * Math.PI / 180, shownY * Math.PI / 180, 0);
    renderer.render(scene, camera);
  };
  // Moves a little closer to the wanted angle on every frame, and stops drawing when it is there.
  const step = now => {
    const part = 1 - Math.exp(-Math.min(50, now - last) / 120);
    last = now;
    shownX += (x - shownX) * part;
    shownY += (y - shownY) * part;
    const there = Math.abs(x - shownX) + Math.abs(y - shownY) < .05;
    if (there) [shownX, shownY] = [x, y];
    draw();
    frame = there ? 0 : requestAnimationFrame(step);
  };
  const turnTo = (newX, newY, atOnce = calm) => {
    x = Math.max(-4, Math.min(50, newX));   // never from below the table
    y = newY;
    if (atOnce) [shownX, shownY] = [x, y];
    if (!frame) { last = performance.now(); frame = requestAnimationFrame(step); }
  };

  const fit = () => {
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.setSize(view.clientWidth, view.clientHeight, false);
    draw();
  };

  const view = document.createElement('div');
  view.className = 'computer-view';
  view.append(renderer.domElement);
  poster.before(view);
  new ResizeObserver(fit).observe(view);
  fit();
  poster.hidden = true;
  stage.classList.add('ready');
  stage.tabIndex = 0;
  stage.setAttribute('role', 'group');
  stage.setAttribute('aria-label', poster.alt + '. The arrow keys turn it.');

  const touched = () => stage.classList.add('touched');   // hides the "Drag me" hint
  let from = null;
  stage.addEventListener('pointerdown', event => {
    if (event.button !== 0 || event.target.closest('a')) return;
    from = { left: event.clientX, top: event.clientY, x, y, moved: false };
    stage.setPointerCapture(event.pointerId);
  });
  stage.addEventListener('pointermove', event => {
    if (!from) return;
    const right = event.clientX - from.left, down = event.clientY - from.top;
    if (Math.hypot(right, down) > 6) from.moved = true;
    if (!from.moved) return;
    touched();
    turnTo(from.x + down * .3, from.y + right * .5, true);
  });
  stage.addEventListener('pointerup', () => {
    if (from && !from.moved) { touched(); turnTo(x, y + 45); }
    from = null;
  });
  stage.addEventListener('pointercancel', () => { from = null; });
  const keys = { ArrowLeft: [0, -15], ArrowRight: [0, 15], ArrowUp: [-10, 0], ArrowDown: [10, 0] };
  stage.addEventListener('keydown', event => {
    if (!keys[event.key] || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    touched();
    turnTo(x + keys[event.key][0], y + keys[event.key][1]);
  });

  // Once, when the page opens: it turns a little and comes back, to show that it can.
  if (!calm) {
    setTimeout(() => { if (!stage.matches('.touched') && !from) turnTo(REST.x, REST.y + 55); }, 600);
    setTimeout(() => { if (!stage.matches('.touched') && !from) turnTo(REST.x, REST.y); }, 1700);
  }
})();
