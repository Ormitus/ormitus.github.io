// Sponsor logos: on hover each mark shows its vector skeleton (outline, anchor points, Bézier handles),
// the same outline view as the Brik poster tool. Built from the SVG paths themselves.
(() => {
  const NS = 'http://www.w3.org/2000/svg';

  // path data → absolute anchors + handle lines (arcs keep only their end point)
  function nodes(d) {
    let i = 0;
    const A = [], H = [];
    const ws = () => { while (i < d.length && /[\s,]/.test(d[i])) i++; };
    const num = () => { ws(); const m = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?/.exec(d.slice(i)); i += m[0].length; return +m[0]; };
    const flag = () => { ws(); return +d[i++]; };
    const more = () => { ws(); return i < d.length && /[-+.\d]/.test(d[i]); };
    let x = 0, y = 0, sx = 0, sy = 0, cmd = '', lc = null, lq = null;
    while (i < d.length) {
      ws(); if (i >= d.length) break;
      if (/[a-zA-Z]/.test(d[i])) cmd = d[i++];
      const rel = cmd === cmd.toLowerCase(), C = cmd.toUpperCase();
      const ox = () => (rel ? x : 0), oy = () => (rel ? y : 0);
      if (C === 'Z') { x = sx; y = sy; lc = lq = null; continue; }
      do {
        if (C === 'M') { x = ox() + num(); y = oy() + num(); sx = x; sy = y; A.push([x, y]); cmd = rel ? 'l' : 'L'; lc = lq = null; break; }
        else if (C === 'L') { x = ox() + num(); y = oy() + num(); A.push([x, y]); lc = lq = null; }
        else if (C === 'H') { x = ox() + num(); A.push([x, y]); lc = lq = null; }
        else if (C === 'V') { y = oy() + num(); A.push([x, y]); lc = lq = null; }
        else if (C === 'C' || C === 'S') {
          const bx = ox(), by = oy();
          const c1 = C === 'C' ? [bx + num(), by + num()] : (lc ? [2 * x - lc[0], 2 * y - lc[1]] : [x, y]);
          const c2 = [bx + num(), by + num()], p = [bx + num(), by + num()];
          H.push([x, y, c1[0], c1[1]], [p[0], p[1], c2[0], c2[1]]);
          lc = c2; lq = null; x = p[0]; y = p[1]; A.push([x, y]);
        } else if (C === 'Q' || C === 'T') {
          const bx = ox(), by = oy();
          const q = C === 'Q' ? [bx + num(), by + num()] : (lq ? [2 * x - lq[0], 2 * y - lq[1]] : [x, y]);
          const p = [bx + num(), by + num()];
          H.push([x, y, q[0], q[1]], [p[0], p[1], q[0], q[1]]);
          lq = q; lc = null; x = p[0]; y = p[1]; A.push([x, y]);
        } else if (C === 'A') {
          const bx = ox(), by = oy();
          num(); num(); num(); flag(); flag();
          x = bx + num(); y = by + num(); A.push([x, y]); lc = lq = null;
        } else { i++; break; }
      } while (more());
    }
    return { A, H };
  }

  function el(tag, attrs) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; }

  async function build(img) {
    try {
      const txt = await (await fetch(img.src)).text();
      const doc = new DOMParser().parseFromString(txt, 'image/svg+xml');
      const root = doc.documentElement;
      const vb = (root.getAttribute('viewBox') || '0 0 24 24').split(/[\s,]+/).map(Number);
      const px = vb[2] / (img.getBoundingClientRect().width || 56);          // one screen px in viewBox units
      const svg = el('svg', { viewBox: vb.join(' '), class: 'logo-skel', 'aria-hidden': 'true' });
      const outline = el('g', { fill: 'none', stroke: '#fff', 'stroke-width': px, 'stroke-linejoin': 'round' });
      const handles = el('g', { stroke: 'rgba(255,255,255,.55)', 'stroke-width': px * 0.8 });
      const dots = el('g', { fill: '#fff' });
      const squares = el('g', { fill: 'var(--teal)', stroke: '#fff', 'stroke-width': px });
      const q = px * 4;
      for (const p of root.querySelectorAll('path')) {
        const d = p.getAttribute('d'); if (!d) continue;
        outline.appendChild(el('path', { d }));
        let n; try { n = nodes(d); } catch (_) { continue; }
        for (const h of n.H) {
          handles.appendChild(el('line', { x1: h[0], y1: h[1], x2: h[2], y2: h[3] }));
          dots.appendChild(el('circle', { cx: h[2], cy: h[3], r: px * 1.4 }));
        }
        for (const a of n.A) squares.appendChild(el('rect', { x: a[0] - q / 2, y: a[1] - q / 2, width: q, height: q }));
      }
      svg.append(outline, handles, dots, squares);
      const box = document.createElement('span');
      box.className = 'logo-box';
      img.replaceWith(box);
      box.append(img, svg);
    } catch (_) { /* leave the plain logo */ }
  }

  const imgs = [...document.querySelectorAll('#drawer-sponsors .logos img')];
  const go = () => imgs.forEach(build);
  // build once the drawer has a size (first open), so screen px are right
  const drawer = document.getElementById('drawer-sponsors');
  if (!drawer) return;
  const ready = () => drawer.offsetWidth > 0 && imgs[0].getBoundingClientRect().width > 0;
  if (ready()) go();
  else new MutationObserver((_, obs) => { if (!drawer.hidden) { obs.disconnect(); requestAnimationFrame(() => requestAnimationFrame(go)); } })
    .observe(drawer, { attributes: true, attributeFilter: ['hidden'] });
})();
