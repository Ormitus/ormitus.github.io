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
  const root = document.documentElement;
  const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const saver = !!(navigator.connection && navigator.connection.saveData);
  const films = [...document.querySelectorAll('video.film')];
  const btn = document.querySelector('.motion');
  let paused = calm;

  // films: a still first, the file only when its scene is near, playing only while on screen
  const src = v => v.dataset.src || (matchMedia('(max-aspect-ratio: 3/4)').matches ? v.dataset.tall : v.dataset.wide);
  const play = v => { if (paused || saver) return; if (!v.src) v.src = src(v); const p = v.play(); if (p) p.catch(() => {}); };
  films.forEach(v => v.addEventListener('playing', () => v.classList.add('on')));
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver(es => es.forEach(e => { e.target._seen = e.isIntersecting; e.isIntersecting ? play(e.target) : e.target.pause(); }), { rootMargin: '10% 0px' });
    films.filter(v => !v.closest('.act')).forEach(v => io.observe(v));
  }
  if (btn) {
    if (calm || saver) btn.hidden = true;
    btn.addEventListener('click', () => {
      paused = !paused;
      btn.setAttribute('aria-pressed', paused);
      btn.setAttribute('aria-label', paused ? 'Play motion' : 'Pause motion');
      films.forEach(v => paused ? v.pause() : v._seen && play(v));
      root.classList.toggle('held', paused);
    });
  }

  // header belongs to the opening; it steps aside for the scenes
  const top = document.querySelector('.top'), hero = document.getElementById('top');
  const head = () => top.classList.toggle('off', scrollY > hero.offsetHeight * .55);

  // chapter list: shows while the scenes hold the stage, marks the current one, jumps on click
  const stage = document.querySelector('.acts'), scenes = [...document.querySelectorAll('.act')];
  const index = document.querySelector('.index'), links = index ? [...index.querySelectorAll('a')] : [];
  const sceneY = i => {
    const gap = scenes[1] ? parseFloat(getComputedStyle(scenes[1]).marginTop) : 0;
    return stage.getBoundingClientRect().top + scrollY + i * (scenes[0].offsetHeight + gap);
  };
  links.forEach((a, i) => a.addEventListener('click', e => { e.preventDefault(); scrollTo({ top: sceneY(i) + 2, behavior: calm ? 'auto' : 'smooth' }); }));
  let current = -1;
  const mark = () => {
    if (!index) return;
    const r = stage.getBoundingClientRect();
    index.classList.toggle('on', r.top <= 1 && r.bottom > innerHeight * .8);
    let n = 0;
    scenes.forEach((a, i) => { if (a.getBoundingClientRect().top <= innerHeight * .5) n = i; });
    if (n === current) return;
    current = n;
    links.forEach((a, i) => i === n ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
  };
  // a scene is live from the moment it enters until the next one has covered it; only live scenes play
  const live = () => scenes.forEach((a, i) => {
    const r = a.getBoundingClientRect(), nx = scenes[i + 1];
    const open = !nx || nx.getBoundingClientRect().top > 1;
    const on = r.top < innerHeight && r.bottom > 0 && open;
    // a scene that is fully covered, or still far below, is not drawn at all: six full-screen scenes with films and
    // photo rows kept on the graphics card at once made the browser drop pieces of the one on top
    const drawn = open && r.top < innerHeight * 1.6 && r.bottom > 0;
    if (drawn !== a._drawn) { a._drawn = drawn; a.classList.toggle('off', !drawn); }
    if (on === a._live) return;
    a._live = on;
    a.classList.toggle('live', on); // photo slideshows wait for their scene, so each one opens on its first picture
    a.querySelectorAll('video.film').forEach(v => { v._seen = on; on ? play(v) : v.pause(); });
  });
  const onScroll = () => { head(); mark(); live(); };
  addEventListener('scroll', onScroll, { passive: true }); onScroll();

  if (calm || !window.gsap || !window.ScrollTrigger) { root.classList.remove('anim'); return; }
  gsap.registerPlugin(ScrollTrigger);
  ScrollTrigger.config({ ignoreMobileResize: true });
  window.__alma = true; // tells the inline fallback the motion layer is alive
  const out = 'expo.out', io2 = 'expo.inOut';

  // opening: logo, the window opens, the line rises
  const tl = gsap.timeline({ defaults: { ease: out } });
  tl.from('.intro img', { opacity: 0, scale: .92, duration: .7 })
    .to('.intro img', { opacity: 0, scale: 1.06, duration: .5, ease: 'power2.in' }, '+=.35')
    .to('.hero__frame', { clipPath: 'inset(0% 0% 0% 0% round 0px)', duration: 1.5, ease: io2 }, '-=.25')
    .from('.hero__frame picture, .hero__frame video', { scale: 1.25, duration: 1.9, ease: io2 }, '<')
    .to('.hero__h .ln > span', { y: 0, duration: 1.1, stagger: .09 }, '-=.75')
    .add(() => root.classList.add('ready'), '<')
    .to('.hero__tag, .motion', { opacity: 1, duration: .8, ease: 'power2.out' }, '-=.6')
    .set('.intro', { display: 'none' });
  // opened or reloaded further down the page: the opening is already behind, so it does not play over the content
  const skip = () => { if (tl.progress() < 1 && scrollY > innerHeight * .4) tl.progress(1); };
  skip(); addEventListener('scroll', skip, { passive: true }); addEventListener('load', skip);

  // leaving the opening: the reel recedes into a card
  gsap.to('.hero__frame', { scale: .9, borderRadius: 28, opacity: .35, ease: 'none', scrollTrigger: { trigger: hero, start: 'top top', end: 'bottom top', scrub: true } });
  gsap.to('.hero__h', { yPercent: -40, ease: 'none', scrollTrigger: { trigger: hero, start: 'top top', end: 'bottom top', scrub: true } });

  // the statement fills in word by word
  const say = document.getElementById('say');
  if (say) {
    say.setAttribute('aria-label', say.textContent.replace(/\s+/g, ' ').trim());
    const words = [];
    [...say.childNodes].forEach(n => {
      if (n.nodeType !== 3) { words.push(n); return; }
      n.textContent.split(/\s+/).filter(Boolean).forEach(w => { const el = document.createElement('span'); el.textContent = w; words.push(el); });
    });
    // a whole-sentence copy for browser translation: the word-by-word version is kept out of it, or each word is translated alone
    const plain = document.createElement('span'), split = document.createElement('span');
    plain.className = 'tr'; [...say.childNodes].forEach(n => plain.append(n.cloneNode(true)));
    split.className = 'sp notranslate'; split.setAttribute('translate', 'no');
    say.textContent = '';
    words.forEach((el, i) => { el.setAttribute('aria-hidden', 'true'); split.append(i ? ' ' : '', el); });
    say.append(split, plain);
    gsap.fromTo(words, { opacity: .16 }, { opacity: 1, ease: 'none', stagger: .5, scrollTrigger: { trigger: say, start: 'top 82%', end: 'bottom 45%', scrub: .4 } });
    gsap.from('.say__text', { opacity: 0, y: 28, duration: 1, ease: out, scrollTrigger: { trigger: '.say__text', start: 'top 88%' } });
  }

  // acts: each arrives with its own small parallax, and sinks back as the next one covers it
  const acts = gsap.utils.toArray('.act');
  acts.forEach((act, i) => {
    const st = { trigger: act, start: 'top bottom', end: 'top top', scrub: true };
    // the card sliding in is the transition; inside it the pictures only settle, so nothing can sit half-open
    act.querySelectorAll('.win').forEach(win => gsap.from(win.children, { scale: 1.18, ease: 'none', scrollTrigger: st }));
    const band = act.querySelector('.strip');
    if (band) gsap.from(band, { yPercent: 30, ease: 'none', scrollTrigger: st });
    // the name rises out of a mask once the scene is on stage
    const h = act.querySelector('h3'), p = act.querySelector('.act__p');
    const line = document.createElement('span'), inner = document.createElement('span');
    // letter by letter; words stay whole so a long name still wraps between words
    const name = h.textContent.trim(), chars = [];
    h.setAttribute('aria-label', name); inner.setAttribute('aria-hidden', 'true');
    name.split(/\s+/).forEach((w, k) => {
      const word = document.createElement('span'); word.className = 'hd';
      [...w].forEach(c => { const el = document.createElement('span'); el.textContent = c; word.append(el); chars.push(el); });
      inner.append(k ? ' ' : '', word);
    });
    const plain = document.createElement('span'); plain.className = 'tr'; plain.textContent = name;
    line.className = 'ln sp notranslate'; line.setAttribute('translate', 'no'); h.textContent = ''; line.append(inner); h.append(line, plain);
    gsap.set(chars, { yPercent: 112 }); gsap.set(p, { opacity: 0, y: 18 });
    gsap.timeline({ scrollTrigger: { trigger: act, start: 'top 88%', toggleActions: 'play none none reverse' } })
      .to(chars, { yPercent: 0, duration: .9, ease: out, stagger: .022 })
      .to(p, { opacity: 1, y: 0, duration: .8, ease: out }, '-=.8');
    const next = acts[i + 1];
    if (next) {
      const cover = { trigger: next, start: 'top bottom', end: 'top top', scrub: true };
      gsap.to(act.querySelector('.act__in'), { scale: .93, yPercent: -3, ease: 'none', scrollTrigger: cover });
      gsap.to(act, { '--shade': .6, ease: 'none', scrollTrigger: cover });
    }
  });

  // the wall and the scene strips drift on their own and lean into the scroll
  const rows = gsap.utils.toArray('.wall__row, .strip').map(row => {
    const track = row.firstElementChild, set = [...track.children], act = row.closest('.act');
    const copy = () => track.append(...set.map(n => { const c = n.cloneNode(true); c.alt = ''; c.setAttribute('aria-hidden', 'true'); return c; }));
    // short sets repeat until one pass is wider than the screen, then once more for the loop
    const n = Math.max(1, Math.ceil(innerWidth * 1.15 / (track.scrollWidth || innerWidth)));
    for (let k = 1; k < n * 2; k++) copy();
    const r = { track, act, slow: act ? .6 : 1, lean: act ? .3 : 1, dir: +row.dataset.dir || -1, x: 0, half: 0, on: false, k: 1, hover: false };
    row.addEventListener('pointerenter', e => { r.hover = e.pointerType === 'mouse'; });
    row.addEventListener('pointerleave', () => { r.hover = false; });
    return r;
  });
  const measure = () => rows.forEach(r => { r.half = (r.track.scrollWidth + (parseFloat(getComputedStyle(r.track).columnGap) || 0)) / 2; });
  let last = scrollY, vel = 0;
  const wall = rows.filter(r => !r.act);
  new IntersectionObserver(es => { wall.forEach(r => { r.on = es[0].isIntersecting; }); }, { rootMargin: '20% 0px' }).observe(document.querySelector('.wall'));
  gsap.ticker.add((t, dt) => {
    const y = scrollY; vel += ((y - last) - vel) * .12; last = y;
    if (paused) return;
    rows.forEach(r => {
      if (!r.half || !(r.act ? r.act._live : r.on)) return;
      r.k += ((r.hover ? .1 : 1) - r.k) * .07; // eases down under the pointer, back up when it leaves
      r.x += r.dir * (dt * .035 * r.slow * r.k + vel * .55 * r.lean);
      r.x = ((r.x % r.half) - r.half) % r.half;
      const skew = !r.act ? Math.max(-7, Math.min(7, vel * -.22 * r.dir)) : 0;
      r.track.style.transform = `translate3d(${r.x.toFixed(1)}px,0,0) skewX(${skew.toFixed(2)}deg)`;
    });
  });

  // the WhatsApp button leans toward the pointer
  const pill = document.querySelector('.pill');
  if (pill && matchMedia('(hover:hover) and (pointer:fine)').matches) {
    const qx = gsap.quickTo(pill, 'x', { duration: .5, ease: 'power3.out' }), qy = gsap.quickTo(pill, 'y', { duration: .5, ease: 'power3.out' });
    pill.addEventListener('pointermove', e => { const r = pill.getBoundingClientRect(); qx((e.clientX - r.left - r.width / 2) * .3); qy((e.clientY - r.top - r.height / 2) * .4); });
    pill.addEventListener('pointerleave', () => { qx(0); qy(0); });
  }
  // pointer depth: pictures, the opening and each scene's name shift a little with the pointer; a lens trails it
  if (matchMedia('(hover:hover) and (pointer:fine)').matches) {
    const follow = (el, x, y) => {
      el.addEventListener('pointermove', e => {
        const r = el.getBoundingClientRect();
        el.style.setProperty(x, ((e.clientX - r.left) / r.width - .5).toFixed(3));
        if (y) el.style.setProperty(y, ((e.clientY - r.top) / r.height - .5).toFixed(3));
      });
      el.addEventListener('pointerleave', () => { el.style.setProperty(x, 0); if (y) el.style.setProperty(y, 0); });
    };
    document.querySelectorAll('.win').forEach(w => follow(w, '--px', '--py'));
    follow(hero, '--px', '--py');
    acts.forEach(a => follow(a, '--ax'));
    const end = document.querySelector('.end'); if (end) follow(end, '--px');
    const cur = document.createElement('div'); cur.className = 'cur'; cur.setAttribute('aria-hidden', 'true'); document.body.append(cur);
    const cx = gsap.quickTo(cur, 'x', { duration: .35, ease: 'power3.out' }), cy = gsap.quickTo(cur, 'y', { duration: .35, ease: 'power3.out' });
    addEventListener('pointermove', e => {
      cx(e.clientX); cy(e.clientY);
      const t = e.target.closest ? e.target : document.body;
      cur.classList.add('on');
      cur.classList.toggle('big', !!t.closest('.win, .strip img, .wall__track img, .chip'));
      cur.classList.toggle('pin', !!t.closest('a, button, input'));
    }, { passive: true });
    addEventListener('pointerdown', () => cur.classList.add('down'));
    addEventListener('pointerup', () => cur.classList.remove('down'));
    document.documentElement.addEventListener('pointerleave', () => cur.classList.remove('on'));
  }
  gsap.from('.end__logo', { yPercent: 30, opacity: 0, ease: 'none', scrollTrigger: { trigger: '.end__logo', start: 'top bottom', end: 'bottom bottom', scrub: true } });

  addEventListener('load', () => { measure(); ScrollTrigger.refresh(); });
  addEventListener('resize', () => { measure(); onScroll(); });
  measure();
})();
