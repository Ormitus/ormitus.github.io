(() => {
  // form -> WhatsApp with the three fields (no server yet; never fakes a "sent")
  const form = document.getElementById('brief');
  if (form) form.addEventListener('submit', e => {
    e.preventDefault();
    const f = new FormData(form);
    const name = (f.get('name') || '').trim(), phone = (f.get('phone') || '').trim();
    if (!name || !phone) { (name ? form.phone : form.name).focus(); return; }
    const lines = [`שם: ${name}`, f.get('email') ? `אימייל: ${f.get('email')}` : '', `טלפון: ${phone}`].filter(Boolean);
    window.open(`https://wa.me/972525392032?text=${encodeURIComponent(lines.join('\n'))}`, '_blank', 'noopener');
  });
})();

(() => {
  // project rail: arrows move one slide; they hide at either end
  const track = document.getElementById('track');
  if (!track) return;
  const prev = document.querySelector('.rail__btn--prev'), next = document.querySelector('.rail__btn--next');
  const step = d => {
    const slides = [...track.querySelectorAll('.slide')], pad = parseFloat(getComputedStyle(track).paddingLeft);
    const x = track.scrollLeft;
    const pos = slides.map(s => s.offsetLeft - pad);
    const target = d > 0 ? pos.find(p => p > x + 4) : [...pos].reverse().find(p => p < x - 4);
    track.scrollTo({ left: target ?? (d > 0 ? track.scrollWidth : 0), behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' });
  };
  const sync = () => {
    prev.disabled = track.scrollLeft < 4;
    next.disabled = track.scrollLeft > track.scrollWidth - track.clientWidth - 4;
  };
  prev.addEventListener('click', () => step(-1));
  next.addEventListener('click', () => step(1));
  track.addEventListener('scroll', sync, { passive: true });
  addEventListener('resize', sync);
  sync();
})();

(() => {
  // one-time reveals; without IntersectionObserver everything simply shows
  const els = document.querySelectorAll('.rv');
  if (!('IntersectionObserver' in window)) { els.forEach(e => e.classList.add('in')); return; }
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { rootMargin: '0px 0px -12% 0px' });
  els.forEach(e => io.observe(e));
})();

(() => {
  // scroll position marker on the right edge
  const bar = document.querySelector('.prog'), dot = bar && bar.firstElementChild;
  if (!dot) return;
  const top = document.querySelector('.top'), work = document.getElementById('work');
  let queued = false;
  const draw = () => {
    queued = false;
    const max = document.documentElement.scrollHeight - innerHeight;
    dot.style.transform = `translateY(${(max > 0 ? scrollY / max : 0) * (bar.offsetHeight - dot.offsetHeight)}px)`;
    // the floating header belongs to the two photo screens; below them it would sit on top of content
    if (top && work) top.classList.toggle('off', scrollY > work.offsetTop - 140);
  };
  addEventListener('scroll', () => { if (!queued) { queued = true; requestAnimationFrame(draw); } }, { passive: true });
  addEventListener('resize', draw);
  draw();
})();

(() => {
  // ALMA's films, silent, behind the two opening screens. The still stays until Vimeo reports real playback.
  const calm = matchMedia('(prefers-reduced-motion:reduce)').matches || (navigator.connection && navigator.connection.saveData);
  const films = [...document.querySelectorAll('.film[data-vimeo]')], btns = [...document.querySelectorAll('.motion')];
  if (calm || !films.length || !('IntersectionObserver' in window)) return;
  let paused = false;
  const say = (f, method, value) => f.frame && f.frame.contentWindow.postMessage(JSON.stringify(value === undefined ? { method } : { method, value }), 'https://player.vimeo.com');
  const state = films.map(el => ({ el, frame: null, seen: false }));
  addEventListener('message', e => {
    if (e.origin !== 'https://player.vimeo.com') return;
    const f = state.find(s => s.frame && s.frame.contentWindow === e.source);
    if (!f) return;
    let d = e.data;
    try { if (typeof d === 'string') d = JSON.parse(d); } catch { return; }
    if (d.event === 'ready') { say(f, 'addEventListener', 'playProgress'); if (paused || !f.seen) say(f, 'pause'); }
    if (d.event === 'playProgress' && d.data && d.data.seconds > 0.2 && !f.el.classList.contains('on')) {
      f.el.classList.add('on');
      f.el.parentElement.classList.add('playing');
      btns.forEach(b => { b.hidden = false; });
    }
  });
  const io = new IntersectionObserver(es => es.forEach(e => {
    const f = state.find(s => s.el === e.target);
    f.seen = e.isIntersecting;
    if (f.seen && !f.frame) {
      f.frame = document.createElement('iframe');
      f.frame.src = `https://player.vimeo.com/video/${f.el.dataset.vimeo}?background=1&dnt=1`;
      f.frame.allow = 'autoplay';
      f.frame.tabIndex = -1;
      f.frame.setAttribute('aria-hidden', 'true');
      f.frame.title = '';
      f.el.append(f.frame);
    } else say(f, f.seen && !paused ? 'play' : 'pause');
  }), { rootMargin: '25% 0px' });
  state.forEach(f => io.observe(f.el));
  btns.forEach(b => b.addEventListener('click', () => {
    paused = !paused;
    btns.forEach(x => { x.setAttribute('aria-pressed', paused); x.setAttribute('aria-label', paused ? 'Play motion' : 'Pause motion'); });
    state.forEach(f => say(f, f.seen && !paused ? 'play' : 'pause'));
  }));
})();

(() => {
  // scroll-linked details: headline eases out as the next screen covers it, the about line fills in word by word, rail progress
  const hero = document.getElementById('top'), h1 = hero && hero.querySelector('.h1');
  const line = document.getElementById('say'), track = document.getElementById('track'), fill = document.querySelector('.rail__bar i');
  const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
  let words = [];
  if (line && !calm) {
    const text = line.textContent.trim();
    line.setAttribute('aria-label', text);
    line.textContent = '';
    text.split(/\s+/).forEach((w, i) => { const s = document.createElement('span'); s.className = 'w'; s.setAttribute('aria-hidden', 'true'); s.textContent = w; line.append(i ? ' ' : '', s); words.push(s); });
  }
  const clamp = v => Math.max(0, Math.min(1, v));
  let q = false;
  const draw = () => {
    q = false;
    if (h1 && !calm) h1.style.setProperty('--p', clamp(scrollY / hero.offsetHeight).toFixed(3));
    if (words.length) {
      const r = line.getBoundingClientRect(), p = clamp((innerHeight * .88 - r.top) / (innerHeight * .45)) * words.length;
      words.forEach((w, i) => { w.style.opacity = (.24 + .76 * clamp(p - i * .85)).toFixed(2); });
    }
  };
  const rail = () => { if (fill) { const max = track.scrollWidth - track.clientWidth, n = track.children.length || 1; fill.style.transform = `scaleX(${(1 / n + (1 - 1 / n) * (max > 0 ? clamp(track.scrollLeft / max) : 1)).toFixed(4)})`; } };
  addEventListener('scroll', () => { if (!q) { q = true; requestAnimationFrame(draw); } }, { passive: true });
  addEventListener('resize', draw);
  if (track) track.addEventListener('scroll', rail, { passive: true });
  draw(); rail();

  // mouse drag on the rail, released onto the nearest slide
  if (!track || !matchMedia('(hover:hover) and (pointer:fine)').matches) return;
  let down = false, moved = false, x0 = 0, s0 = 0, lx = 0, lt = 0, v = 0;
  track.addEventListener('pointerdown', e => { if (e.pointerType !== 'mouse' || e.button) return; down = true; moved = false; x0 = lx = e.clientX; s0 = track.scrollLeft; lt = e.timeStamp; v = 0; });
  addEventListener('pointermove', e => {
    if (!down) return;
    const dx = e.clientX - x0;
    if (!moved && Math.abs(dx) < 6) return;
    if (!moved) { moved = true; track.classList.add('drag'); }
    const dt = e.timeStamp - lt; if (dt > 0) v = (e.clientX - lx) / dt;
    lx = e.clientX; lt = e.timeStamp;
    track.scrollLeft = s0 - dx;
  });
  const up = () => {
    if (!down) return; down = false;
    if (!moved) return;
    const pad = parseFloat(getComputedStyle(track).paddingLeft), max = track.scrollWidth - track.clientWidth;
    const aim = track.scrollLeft - v * 260, pos = [...track.children].map(s => Math.min(max, s.offsetLeft - pad));
    const to = pos.reduce((a, b) => Math.abs(b - aim) < Math.abs(a - aim) ? b : a);
    track.scrollTo({ left: to, behavior: calm ? 'auto' : 'smooth' });
    setTimeout(() => track.classList.remove('drag'), 600);
  };
  addEventListener('pointerup', up); addEventListener('pointercancel', up);
  track.addEventListener('click', e => { if (moved) { e.preventDefault(); e.stopPropagation(); } }, true);
})();
