// Outline Reveal (from the Brik poster tool): a wobbly bubble under the cursor shows the page's skeleton:
// paper, a 40-column grid, outlined type, boxes with anchor points. Moving leaves a fading trail.
// Buttons, tiles, links and form fields are left alone: over them the bubble shrinks away so their own hover shows.
(() => {
  if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const INTERACTIVE = 'a, button, select, input, textarea, label, .tile, [data-open], .h1-wrap';

  /* ---------- skeleton layer: a live clone of the page, styled as outlines ---------- */
  const layer = document.createElement('div');
  layer.className = 'skeleton';
  layer.setAttribute('aria-hidden', 'true');
  layer.inert = true;
  const page = document.createElement('div');
  page.className = 'skeleton__page';
  layer.appendChild(page);
  document.body.appendChild(layer);

  let dirty = true, dirtyAt = 0;
  function rebuild() {
    page.textContent = '';
    for (const n of document.body.children) {
      if (n === layer || n.tagName === 'SCRIPT' || n.classList.contains('skip')) continue;
      const c = n.cloneNode(true);
      c.querySelectorAll('[id]').forEach((e) => e.removeAttribute('id'));
      c.removeAttribute('id');
      c.querySelectorAll('video, source').forEach((v) => v.remove());
      page.appendChild(c);
    }
    page.style.width = document.documentElement.clientWidth + 'px';
    dirty = false;
  }
  const markDirty = () => { dirty = true; dirtyAt = performance.now(); };
  document.addEventListener('click', markDirty, true);
  document.addEventListener('pointerup', markDirty, true);
  document.addEventListener('keydown', markDirty, true);
  window.addEventListener('resize', markDirty);

  /* ---------- mask: a low-res canvas, the bubble + its trail ---------- */
  const K = 0.5;                                  // mask resolution vs CSS px (it is blurred anyway)
  const mask = document.createElement('canvas'), m = mask.getContext('2d');
  const soft = document.createElement('canvas'), s = soft.getContext('2d');
  function sizeMask() {
    const w = Math.ceil(innerWidth * K), h = Math.ceil(innerHeight * K);
    if (mask.width !== w || mask.height !== h) { mask.width = soft.width = w; mask.height = soft.height = h; }
  }

  const mouse = { x: 0, y: 0, in: false, over: false };
  let prev = null, grow = 0, t = 0, last = null, running = false, alive = 0;

  function blob(x, y, R, vx, vy) {
    const sp = Math.hypot(vx, vy), dir = Math.atan2(vy, vx), wob = reduce ? 0 : 0.55;
    const stretch = 1 + Math.min(1.2, sp * 0.004) * 0.6;
    m.beginPath();
    for (let i = 0; i <= 72; i++) {
      const a = (i / 72) * Math.PI * 2;
      let r = 1 + wob * (0.26 * Math.sin(2 * a + t * 1.3 + 0.7) + 0.17 * Math.sin(3 * a - t * 0.9 + 1.2) + 0.09 * Math.sin(5 * a + t * 2.1));
      const along = Math.cos(a - dir);
      r *= along < 0 ? 1 + (stretch - 1) * -along : 1 - 0.12 * (stretch - 1) * along;   // tail behind the motion
      const px = x + Math.cos(a) * R * r, py = y + Math.sin(a) * R * r * 0.92;
      i ? m.lineTo(px, py) : m.moveTo(px, py);
    }
    m.closePath();
    m.fill();
  }

  function frame(ts) {
    const now = ts / 1000, dt = last === null ? 0.016 : Math.min(0.1, now - last); last = now; t += dt;
    sizeMask();
    if (dirty && performance.now() - dirtyAt > 650) rebuild();

    // fade the trail
    m.globalCompositeOperation = 'destination-out';
    m.fillStyle = `rgba(0,0,0,${Math.min(1, 1 - Math.exp(-dt / 0.14))})`;
    m.fillRect(0, 0, mask.width, mask.height);
    m.globalCompositeOperation = 'source-over';
    m.fillStyle = '#fff';

    // the bubble shrinks away over buttons / tiles / links, and when the mouse leaves
    const target = mouse.in && !mouse.over ? 1 : 0;
    grow += (target - grow) * Math.min(1, dt * 9);
    const R = Math.max(90, Math.min(innerWidth, 1440) * 0.085) * K * grow;
    if (mouse.in && R > 0.5) {
      const p = { x: mouse.x * K, y: mouse.y * K }, from = prev || p;
      const vx = (p.x - from.x) / K / dt, vy = (p.y - from.y) / K / dt;
      const n = Math.max(1, Math.ceil(Math.hypot(p.x - from.x, p.y - from.y) / (R * 0.25)));
      for (let i = 1; i <= n; i++) { const q = i / n; blob(from.x + (p.x - from.x) * q, from.y + (p.y - from.y) * q, R, vx, vy); }
      prev = p;
    } else prev = null;

    // soften, hand to CSS as the layer's mask
    s.clearRect(0, 0, soft.width, soft.height);
    s.filter = `blur(${0.9 * K * 2}px)`;            // a slight soft edge only
    s.drawImage(mask, 0, 0);
    s.filter = 'none';
    const url = `url(${soft.toDataURL()})`;
    layer.style.webkitMaskImage = url; layer.style.maskImage = url;

    // scroll sync (the clone is the whole page; the layer is the viewport)
    page.style.transform = `translate(${-scrollX}px, ${-scrollY}px)`;
    page.style.setProperty('--sy', scrollY + 'px');

    // stop the loop once the trail has faded and the mouse is gone or over a button
    alive = target ? 1.2 : alive - dt;
    if (alive > 0) requestAnimationFrame(frame);
    else { running = false; last = null; layer.style.webkitMaskImage = layer.style.maskImage = 'linear-gradient(transparent, transparent)'; }
  }
  const start = () => { if (!running) { running = true; requestAnimationFrame(frame); } };

  document.addEventListener('pointermove', (e) => {
    mouse.x = e.clientX; mouse.y = e.clientY; mouse.in = true;
    mouse.over = !!(e.target.closest && e.target.closest(INTERACTIVE));
    start();
  }, { passive: true });
  document.documentElement.addEventListener('pointerleave', () => { mouse.in = false; });
  window.addEventListener('blur', () => { mouse.in = false; });
  window.addEventListener('scroll', () => { if (mouse.in) start(); }, { passive: true });
})();
