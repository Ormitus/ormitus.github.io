// The H1 is a live layer: drag it to move, pull a handle to resize. It stays in the flow,
// so everything under it moves with it. Double-click puts it back.
(() => {
  const wrap = document.querySelector('.h1-wrap');
  const h1 = wrap?.querySelector('.h1');
  const sel = wrap?.querySelector('.sel');
  if (!wrap || !h1 || !sel) return;

  wrap.classList.add('is-play');
  wrap.setAttribute('title', 'Drag to move · pull a handle to resize · double-click to reset');

  // hint, until the first touch
  const hint = document.createElement('span');
  hint.className = 'h1-hint';
  hint.setAttribute('aria-hidden', 'true');
  hint.textContent = 'Drag me';
  wrap.appendChild(hint);

  // handle order in .sel: nw n ne w e sw s se  →  [dirX, dirY]
  const DIRS = [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]];
  const CURSORS = ['nwse-resize', 'ns-resize', 'nesw-resize', 'ew-resize', 'ew-resize', 'nesw-resize', 'ns-resize', 'nwse-resize'];
  [...sel.children].forEach((b, i) => { b.dataset.dir = i; b.style.cursor = CURSORS[i]; });

  const st = { x: 0, y: 0, w: null, fs: null };
  const base = () => parseFloat(getComputedStyle(wrap).marginLeft) || 0;
  let baseX = base();

  function apply() {
    wrap.style.marginLeft = `${baseX + st.x}px`;
    wrap.style.marginTop = `${st.y}px`;
    if (st.w !== null) { h1.style.width = `${st.w}px`; h1.style.maxWidth = 'none'; }
    if (st.fs !== null) h1.style.fontSize = `${st.fs}px`;
  }
  function touched() { wrap.classList.add('touched'); }

  let drag = null;
  wrap.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    const handle = e.target.closest('.sel b');
    const r = h1.getBoundingClientRect();
    drag = {
      id: e.pointerId, sx: e.clientX, sy: e.clientY,
      x: st.x, y: st.y, w: r.width, h: r.height,
      fs: parseFloat(getComputedStyle(h1).fontSize),
      dir: handle ? DIRS[+handle.dataset.dir] : null,
      maxW: wrap.parentElement.clientWidth,
    };
    try { wrap.setPointerCapture(e.pointerId); } catch (_) { /* synthetic events have no capture */ }
    wrap.classList.add(handle ? 'is-resizing' : 'is-dragging');
    touched();
    e.preventDefault();
  });

  wrap.addEventListener('pointermove', (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.sx, dy = e.clientY - drag.sy;
    const d = drag.dir;
    if (!d) {                                          // move
      st.x = drag.x + dx;
      st.y = Math.max(-40, drag.y + dy);
    } else if (d[0] && d[1]) {                         // corner: scale the type
      const k = Math.min(3, Math.max(0.25, (drag.w + d[0] * dx) / drag.w));
      st.fs = drag.fs * k; st.w = Math.min(drag.maxW * 1.5, drag.w * k);
      if (d[0] < 0) st.x = drag.x - (st.w - drag.w);
      if (d[1] < 0) st.y = Math.max(-40, drag.y - drag.h * (k - 1));
    } else if (d[0]) {                                 // side: width, the text rewraps
      st.w = Math.max(160, Math.min(drag.maxW * 1.5, drag.w + d[0] * dx));
      if (d[0] < 0) st.x = drag.x - (st.w - drag.w);
    } else {                                           // top / bottom: type size, width kept
      const k = Math.min(3, Math.max(0.25, (drag.h + d[1] * dy) / drag.h));
      st.fs = drag.fs * k;
      if (st.w === null) st.w = drag.w;
      if (d[1] < 0) st.y = Math.max(-40, drag.y - drag.h * (k - 1));
    }
    apply();
  });

  const end = (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    drag = null;
    wrap.classList.remove('is-dragging', 'is-resizing');
  };
  wrap.addEventListener('pointerup', end);
  wrap.addEventListener('pointercancel', end);

  wrap.addEventListener('dblclick', () => {
    st.x = 0; st.y = 0; st.w = null; st.fs = null;
    wrap.style.marginLeft = wrap.style.marginTop = '';
    h1.style.width = h1.style.maxWidth = h1.style.fontSize = '';
  });

  window.addEventListener('resize', () => { baseX = parseFloat(getComputedStyle(wrap).marginLeft) - st.x || 0; });
})();
