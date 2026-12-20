// Design Forward — one-page behaviour.
// Tiles open one drawer at a time under the header; the tile itself stays as it is.
(() => {
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- loader: turn until ready (at least one full turn), close the o, fade ---------- */
  const loader = document.querySelector('.loader');
  if (loader) {
    const t0 = performance.now();
    let finished = false;
    const finish = () => {
      if (finished) return; finished = true;
      setTimeout(() => {
        loader.classList.add('is-done');                        // the o closes
        setTimeout(() => {
          loader.classList.add('is-gone');                      // and hands the page over
          const root = document.documentElement;
          root.classList.remove('is-loading');
          root.classList.add('is-entering', 'is-ready');
          setTimeout(() => { loader.remove(); root.classList.remove('is-entering'); }, 900);
        }, reduce ? 0 : 300);
      }, Math.max(0, 1200 - (performance.now() - t0)));
    };
    if (document.readyState === 'complete') finish(); else window.addEventListener('load', finish);
    setTimeout(finish, 4000);                     // never hold the page longer than this
  }

  /* ---------- selection kit: 8 handles on every [data-sel] ---------- */
  document.querySelectorAll('[data-sel]').forEach((el) => {
    const s = document.createElement('span');
    s.className = 'sel';
    s.setAttribute('aria-hidden', 'true');
    s.innerHTML = '<b></b>'.repeat(8);
    el.appendChild(s);
  });

  /* ---------- drawers ---------- */
  const tiles = [...document.querySelectorAll('.tile[data-drawer]')];
  const header = document.querySelector('.tiles');
  let open = null;          // name of the open drawer
  let lastTile = null;

  const drawerEl = (name) => document.getElementById(`drawer-${name}`);
  const tileEl = (name) => tiles.find((t) => t.dataset.drawer === name);

  function close(name, { instant = false } = {}) {
    const d = drawerEl(name);
    if (!d) return;
    if (document.documentElement.dataset.drawer === name) delete document.documentElement.dataset.drawer;
    d.classList.remove('is-open');
    tileEl(name)?.setAttribute('aria-expanded', 'false');
    d.querySelectorAll('video').forEach((v) => v.pause());
    const done = () => { if (!d.classList.contains('is-open')) d.hidden = true; };
    if (instant || reduce) done(); else setTimeout(done, 560);
  }

  function openDrawer(name, { focus = true, scroll = true } = {}) {
    const d = drawerEl(name);
    if (!d) return;
    if (open && open !== name) close(open, { instant: true });
    d.hidden = false;
    requestAnimationFrame(() => requestAnimationFrame(() => d.classList.add('is-open')));
    tileEl(name)?.setAttribute('aria-expanded', 'true');
    open = name;
    if (name === 'speakers') playSpeakers();
    d.querySelectorAll('.h2, .speaker:not([hidden]), .agenda__day, .session, .row, .logos li, .pass, .drawer__body > .btn, .note')
      .forEach((el, i) => { el.classList.add('stagger'); el.style.setProperty('--i', i); });
    document.documentElement.dataset.drawer = name;
    history.replaceState(null, '', `#${name}`);
    if (scroll) {
      const top = header.getBoundingClientRect().bottom + window.scrollY - 8;
      if (window.scrollY > top) window.scrollTo({ top: 0, behavior: reduce ? 'auto' : 'smooth' });
    }
    if (focus) setTimeout(() => d.querySelector('.h2')?.focus({ preventScroll: true }), reduce ? 0 : 120);
  }

  function toggle(name) {
    if (open === name) {
      close(name);
      open = null;
      history.replaceState(null, '', location.pathname);
    } else {
      openDrawer(name);
    }
  }

  tiles.forEach((t) => t.addEventListener('click', () => { lastTile = t; toggle(t.dataset.drawer); }));

  document.querySelectorAll('[data-open]').forEach((el) =>
    el.addEventListener('click', (e) => {
      e.preventDefault();
      lastTile = tileEl(el.dataset.open);
      openDrawer(el.dataset.open);
    })
  );

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && open) {
      const name = open;
      close(name);
      open = null;
      history.replaceState(null, '', location.pathname);
      (lastTile || tileEl(name))?.focus();
    }
  });

  // deep link: /#speakers etc.
  const initial = location.hash.slice(1);
  if (drawerEl(initial)) openDrawer(initial, { focus: false, scroll: false });

  /* ---------- speakers: the Brik loops play on their own while the drawer is open ---------- */
  function playSpeakers() {
    if (reduce) return;
    document.querySelectorAll('#drawer-speakers .speaker:not([hidden]) video').forEach((v) => v.play().catch(() => {}));
  }

  const allBtn = document.querySelector('[data-action="all-speakers"]');
  allBtn?.addEventListener('click', () => {
    const more = document.querySelectorAll('.speaker--more');
    const show = allBtn.getAttribute('aria-expanded') !== 'true';
    more.forEach((m) => (m.hidden = !show));
    playSpeakers();
    allBtn.setAttribute('aria-expanded', String(show));
    allBtn.querySelector('.btn__label').textContent = show ? 'Fewer Speakers' : 'All Speakers';
  });

  /* ---------- The Festival: highlights sweep in, line by line, as the paragraph scrolls in ---------- */
  const lines = [...document.querySelectorAll('.body--lines .line')];
  let order = 0;
  lines.forEach((l) => { const m = l.querySelector('.sweep'); if (m) m.style.setProperty('--d', `${order++ * 220}ms`); });
  if ('IntersectionObserver' in window && !reduce) {
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) { lines.forEach((l) => l.classList.add('in')); io.disconnect(); }
    }, { rootMargin: '0px 0px -25% 0px' });
    io.observe(document.querySelector('.body--lines'));
  } else lines.forEach((l) => l.classList.add('in'));

  /* replay the status line's entrance each time it changes */
  function pulse(el) { el.classList.remove('is-new'); void el.offsetWidth; el.classList.add('is-new'); }

  /* ---------- tickets ---------- */
  const tForm = document.getElementById('tickets-form');
  const tStatus = document.getElementById('tickets-status');
  tForm?.addEventListener('submit', (e) => {
    e.preventDefault();
    const data = new FormData(tForm);
    const labels = { tuesday: 'Tuesday', wednesday: 'Wednesday', both: 'Both days' };
    const picked = [...data].filter(([, n]) => Number(n) > 0).map(([k, n]) => `${n} × ${labels[k]}`);
    tStatus.textContent = picked.length
      ? `${picked.join(', ')}. Checkout isn't part of this prototype yet.`
      : 'Pick at least one pass.';
    pulse(tStatus);
  });

  /* ---------- newsletter ---------- */
  const nForm = document.getElementById('news-form');
  const nStatus = document.getElementById('news-status');
  nForm?.addEventListener('submit', (e) => {
    e.preventDefault();
    const input = nForm.querySelector('input');
    nStatus.textContent = input.checkValidity() && input.value
      ? "Thanks, you're on the list. (Prototype: nothing was sent.)"
      : 'Enter a valid email address.';
    pulse(nStatus);
  });

  /* ---------- hero video: respect reduced motion ---------- */
  const hero = document.querySelector('.hero__video');
  if (reduce) document.querySelectorAll('video[autoplay]').forEach((v) => { v.removeAttribute('autoplay'); v.pause(); });
})();
