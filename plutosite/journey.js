(() => {
  const root = document.documentElement;
  root.classList.add('js');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const smooth = (t) => t * t * (3 - 2 * t);

  // Nav picks up a surface once the page has moved.
  const nav = $('#nav');
  const sentinel = document.createElement('div');
  sentinel.style.cssText = 'position:absolute;top:0;height:120px;width:1px;pointer-events:none';
  document.body.prepend(sentinel);
  new IntersectionObserver(([e]) => nav.classList.toggle('is-stuck', !e.isIntersecting)).observe(sentinel);

  // The small drawings play once, the first time they are seen.
  const io = new IntersectionObserver((entries) => {
    entries.forEach(e => { if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); } });
  }, { threshold: 0.3 });
  $$('.way').forEach(el => io.observe(el));

  // Filters, as on Pluto's page. Choosing one resets the other, so a list is never empty.
  const picks = $$('.pick'), roles = $$('.role');
  picks.forEach(pick => pick.addEventListener('change', () => {
    picks.forEach(other => { if (other !== pick) other.value = 'all'; });
    const key = pick.dataset.filter, val = pick.value;
    roles.forEach(r => { r.hidden = !(val === 'all' || r.dataset[key] === val); });
    refresh();
  }));

  // ---- The flight -------------------------------------------------------
  const sky = $('.sky'), world = $('.world'), ground = $('.ground');
  const ship = $('.ship'), lander = $('.pluto__monkey'), pluto = $('.pluto');
  const things = $$('.thing');
  const hex = (h) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const anchors = $$('[data-sky]').map(el => ({ el, rgb: hex(el.dataset.sky), top: 0, bottom: 0 }));

  // A small seeded generator, so the sky is the same on every visit.
  let seed = 7;
  const rnd = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };

  const svgNS = 'http://www.w3.org/2000/svg';
  const use = (id, cls) => {
    const s = document.createElementNS(svgNS, 'svg'), u = document.createElementNS(svgNS, 'use');
    s.setAttribute('class', cls); u.setAttribute('href', id); s.append(u); return s;
  };
  const small = innerWidth <= 860;
  const clouds = Array.from({ length: small ? 4 : 7 }, () => {
    const el = use('#cloud', 'cloud'); el.setAttribute('viewBox', '0 0 220 96');
    const w = (110 + rnd() * 170) * (small ? 0.6 : 1);
    el.style.width = w + 'px'; world.prepend(el);
    // On wide screens clouds keep to the right, clear of the text column.
    return { el, x: small ? rnd() : (rnd() < 0.5 ? rnd() * 0.14 : 0.82 + rnd() * 0.18), w, h: w * 0.44, speed: 0.9 + rnd() * 0.9, off: rnd() };
  });
  // Launch tower: holds the rocket on the pad and swings away as the engine lights.
  const tower = document.createElement('img'); tower.className = 'tower'; tower.alt = ''; tower.src = 'img/launch-tower.webp';
  world.appendChild(tower);
  const TOWER_RATIO = 0.3689;
  // Launch smoke: five puffs that swell at the foot of the rocket while the engine lights.
  const smoke = [[-0.34, 0.02, 0.3], [-0.14, -0.05, 0.36], [0.1, -0.03, 0.4], [0.32, 0.03, 0.3], [0, 0.06, 0.34]].map(([dx, dy, size], i) => {
    const el = document.createElement('i'); el.className = 'smoke'; world.appendChild(el);
    return { el, dx, dy, size, at: i * 0.09 };
  });
  const rocket = $('img', ship);
  // Leaving the atmosphere: a long fire trail behind the rocket and speed lines down the sky.
  const trail = document.createElement('div'); trail.className = 'trail';
  trail.innerHTML = '<img src="img/flame-trail.webp" alt="">';   // drawn in the same hand as the rocket's own flame
  // the rocket and its flame bob together, so the flame never drifts off the nozzle
  const rig = document.createElement('div'); rig.className = 'rig'; ship.prepend(rig); rig.append(trail, rocket);
  const streaks = document.createElement('div'); streaks.className = 'streaks';
  for (let i = 0; i < 18; i++) {
    const s = document.createElement('i');
    s.style.cssText = `left:${(rnd() * 100).toFixed(1)}%;height:${(14 + rnd() * 26).toFixed(0)}vh;animation-duration:${(0.45 + rnd() * 0.5).toFixed(2)}s;animation-delay:-${rnd().toFixed(2)}s`;
    streaks.appendChild(s);
  }
  world.appendChild(streaks);

  const stars = Array.from({ length: 54 }, (_, i) => {
    const spark = i % 6 === 0, size = spark ? 14 + rnd() * 14 : 2 + rnd() * 4;
    const el = spark ? use('#spark', 'star star--spark') : document.createElement('i');
    if (spark) el.setAttribute('viewBox', '0 0 40 40'); else el.className = 'star';
    el.style.width = el.style.height = size + 'px'; world.prepend(el);
    return { el, x: rnd(), w: size, h: size, speed: 0.2 + rnd() * 0.9, off: rnd() };
  });

  // six puffs of dust, used once, at touchdown
  [[-150, -30, 0], [140, -50, 40], [-80, 90, 80], [100, 80, 20], [0, -130, 60], [10, 20, 0]].forEach(([x, y2, d]) => {
    const p = document.createElement('i'); p.className = 'puff';
    p.style.cssText = `--x:${x}%;--y:${y2}%;--d:${d}ms`; ship.appendChild(p);
  });
  // Our Story: wrap every word so it can light up, and mark the names the text itself gives.
  const storyPin = $('.storypin'), stage2 = $('.stage'), storyMonkey = $('.story__monkey');
  const KEY = ['Unit 8200', 'Microsoft', 'Palo Alto Networks', 'AWS', 'CrowdStrike', 'NVIDIA', 'visibility', 'risk understanding', 'real-time guardrails'];
  if (reduce) document.documentElement.classList.add('still');
  const chaps = reduce ? [] : $$('.chap').map(el => {
    let text = el.textContent;
    KEY.forEach(k => { text = text.replace(k, '\u0001' + k + '\u0002'); });
    let on = false;
    el.innerHTML = text.split(' ').map(tok => {
      if (tok.includes('\u0001')) on = true;
      const cls = on ? 'w hl' : 'w';
      if (tok.includes('\u0002')) on = false;
      return `<span class="${cls}">${tok.replace(/[\u0001\u0002]/g, '')}</span>`;
    }).join(' ');
    return { el, words: $$('.w', el), lit: -1 };
  });
  // Our Story is an opening crawl; with reduced motion it stays a plain text block.
  const crawlMode = !reduce;
  let crawl = null, crawlH = 0, stageH = 0;
  if (crawlMode) {
    document.documentElement.classList.add('story-crawl');
    const plane = document.createElement('div'); plane.className = 'plane';
    crawl = document.createElement('div'); crawl.className = 'crawl';
    crawl.append($('.stage .big'), $('.chapters'));
    plane.appendChild(crawl); stage2.appendChild(plane);
  }
  let storyStart = 0, storyLen = 1;

  const duskEl = $('.dusk'), reel = $('.reel'), snaps = $('.snaps'), pin = $('.reelpin');
  let reelH = 0, snapsW = 0, pinStart = 0, pinLen = 1, stickTop = 0;
  // Everything on the route flies in and out with the scroll: [selector, side it comes from, tilt in degrees].
  const fly = [
    ['.takeoff .col', -1, 0], ['.crew .big', -1, -3], ['.way', 0, 5],
    ['.roles .big', -1, -3], ['.roles__lede', -1, 0], ['.filters', -1, 0], ['.role', 0, 2],
    ['.arrive .big', -1, -3], ['.arrive__btns', -1, 0],
  ].flatMap(([sel, side, rot]) => $$(sel).map((el, i) => {
    const dx = side || (i % 2 ? 1 : -1);
    return { el, dx, rot: rot * dx, top: 0, h: 0 };
  }));

  let vw = 0, vh = 0, max = 1, landTop = 0, landX = 0, shipW = 0, duskMid = 0, landH = 0;
  const measure = () => {
    vw = innerWidth; vh = innerHeight;
    reelH = reel.offsetHeight; snapsW = snaps.scrollWidth; pinLen = reduce ? 1 : Math.max(1, snapsW - vw * 0.84);
    pin.style.height = reduce ? '' : (reelH + pinLen) + 'px';
    stickTop = parseFloat(getComputedStyle(reel).top) || 0;
    pinStart = pin.getBoundingClientRect().top + scrollY - stickTop;
    storyStart = storyPin.getBoundingClientRect().top + scrollY - (parseFloat(getComputedStyle(stage2).top) || 0);
    storyLen = Math.max(1, storyPin.offsetHeight - stage2.offsetHeight);
    if (crawl) { crawlH = crawl.offsetHeight; stageH = stage2.offsetHeight; }
    max = Math.max(1, document.documentElement.scrollHeight - vh);
    fly.forEach(f => { f.el.style.transform = ''; const r = f.el.getBoundingClientRect(); f.top = r.top + scrollY; f.h = r.height; });
    anchors.forEach(a => { const r = a.el.getBoundingClientRect(); a.top = r.top + scrollY; a.bottom = r.bottom + scrollY; });
    shipW = ship.offsetWidth;
    // The ship cruises on the right; the landing spot on the planet sits under it.
    landX = vw - shipW / 2 - (vw <= 860 ? 4 : 10);
    const dr = duskEl.getBoundingClientRect(); duskMid = dr.top + scrollY + dr.height / 2;
    pluto.style.setProperty('--ship-x', vw / 2 + 'px');
    const lr = lander.getBoundingClientRect(); landH = lander.offsetHeight;
    landTop = lr.top + scrollY;
  };

  const skyAt = (c) => {
    let i = 0;
    while (i < anchors.length - 1 && c > anchors[i + 1].top) i++;
    const a = anchors[i], b = anchors[i + 1];
    if (!b || c <= a.bottom) return a.rgb;
    const t = smooth(clamp((c - a.bottom) / Math.max(1, b.top - a.bottom)));
    return a.rgb.map((v, k) => Math.round(lerp(v, b.rgb[k], t)));
  };

  const place = (o, y, span, extra = '') => {
    const yy = ((o.off * span + y * o.speed) % span) - o.h - 20;
    o.el.style.transform = `translate(${(o.x * (vw + o.w) - o.w).toFixed(1)}px, ${yy.toFixed(1)}px)${extra}`;
  };

  let last = scrollY, tilt = 0, warp = 0, ticking = false;
  const frame = () => {
    ticking = false;
    const y = scrollY, p = y / max;
    sky.style.backgroundColor = `rgb(${skyAt(y + vh * 0.75).join(' ')})`;

    // The photos: the page holds still and the scroll moves the reel sideways instead.
    const pp = clamp((y - pinStart) / pinLen);
    if (!reduce) snaps.style.transform = `translateX(${lerp(vw * 0.08, vw * 0.92 - snapsW, pp).toFixed(1)}px)`;

    const sp = clamp((y - storyStart) / storyLen);
    const walk = reduce ? 0 : smooth(clamp((y - storyStart + vh * 0.9) / (vh * 0.5))) * (1 - smooth(clamp((y - storyStart - storyLen - vh * 0.05) / (vh * 0.5))));
    // crawl: the whole text slides up a tilted plane and away into the distance
    if (crawl) {
      const cp = clamp((y - storyStart + vh * 0.55) / (storyLen + vh * 0.55));
      crawl.style.transform = `translateY(${(-cp * (crawlH + stageH * 1.02)).toFixed(1)}px)`;
    }
    if (!reduce) storyMonkey.style.transform = `translateY(${(Math.sin(y / 260) * 16).toFixed(1)}px) rotate(${(-10 + sp * 20).toFixed(2)}deg)`;

    // Content enters from the side as it comes up, and drifts off and shrinks as it leaves.
    if (!reduce) {
      const amp = vw > 860 ? 170 : 44;
      fly.forEach(f => {
        const q = (f.top + f.h / 2 - y) / vh;
        const e = smooth(clamp((1.04 - q) / 0.34)), x = smooth(clamp((0.14 - q) / 0.3)), k = 1 - e;
        f.el.style.opacity = (e * (1 - x)).toFixed(3);
        f.el.style.transform = `translate(${(f.dx * amp * (k - x * 0.4)).toFixed(1)}px, ${(k * 80 - x * 70).toFixed(1)}px) rotate(${(f.rot * (k - x * 0.6)).toFixed(2)}deg) scale(${(1 - k * 0.12 - x * 0.16).toFixed(3)})`;
      });
    }

    // Things move down the screen as the page moves up: that is what climbing looks like.
    const v = y - last; last = y;
    tilt = reduce ? 0 : lerp(tilt, clamp(v * 0.4, -12, 12), 0.16);
    warp = reduce ? 0 : lerp(warp, clamp(Math.abs(v) * 0.1, 0, 4), 0.2);
    const span = vh + 260;
    const stage = smooth(clamp(1 - Math.abs(y + vh / 2 - duskMid) / (vh * (vw > 860 ? 0.6 : 0.5))));
    const near = reduce ? 0 : smooth(clamp(1 - Math.abs(y + vh / 2 - duskMid) / (vh * 1.05)));   // wider: the build-up and the calm after
    const cloudA = clamp(1 - (p - 0.3) / 0.12), starA = clamp((p - 0.36) / 0.14);
    clouds.forEach(o => { o.el.style.opacity = cloudA; if (cloudA) place(o, reduce ? 0 : y, span, ` scale(${(1 - near * 0.55).toFixed(2)}, ${(1 + near * 3.2).toFixed(2)})`); });
    // The faster the scroll, the longer the stars streak.
    stars.forEach(o => { o.el.style.opacity = starA; if (starA) place(o, reduce ? 0 : y, span, ` scaleY(${(1 + warp + near * 5).toFixed(2)})`); });
    streaks.style.opacity = reduce ? 0 : stage.toFixed(3); streaks.style.visibility = stage > 0.01 && !reduce ? 'visible' : 'hidden';
    things.forEach(el => {
      const dy = (y - el.dataset.at * max) * el.dataset.speed + vh * 0.42;
      el.style.transform = `translateY(${dy.toFixed(1)}px)`;
    });


    // The ship: sits on the ground, climbs, weaves as it cruises, swings to centre stage
    // while the sky turns, then comes down on the planet.
    const wide = vw > 860, shipH = shipW;
    // Launch, scrubbed by the first screen of scroll: the rocket stands on the ground, the
    // engine lights and the flame grows, smoke builds, the rocket shakes, and only then lifts.
    const q = clamp(y / (vh * 0.95));
    const ignite = reduce ? 1 : smooth(clamp(q / 0.4)), climb = reduce ? smooth(q) : smooth(clamp((q - 0.32) / 0.68));
    // on the pad the rocket is big; it settles to cruising size as it climbs
    const S0 = Math.max(1.3, (wide ? Math.min(vh * 0.5, vw * 0.3) : Math.min(vh * 0.42, vw * 0.6)) / shipW), baseY = vh * 0.855, launchX = vw - shipW * 0.33 * S0 - (wide ? 24 : 6);
    const restY = baseY - shipH * (0.5 + 0.485 * S0), cruiseY = vh * (wide ? 0.5 : 0.58) - shipH / 2;
    ship.classList.toggle('is-flying', climb > 0.04);
    const rumble = reduce ? 0 : ignite * (1 - climb) * 3.5;
    const gy = y * 1.15 * (reduce ? 1 : climb);   // the ground only falls away once the rocket lifts
    ground.style.transform = `translateY(${gy.toFixed(1)}px)`;
    const th = shipH * 0.62 * S0, tw = th * TOWER_RATIO, away = reduce ? 1 : smooth(clamp((q - 0.14) / 0.2));
    tower.style.cssText = `width:${tw.toFixed(0)}px;left:${(launchX - shipW * 0.04 * S0 - tw).toFixed(0)}px;top:${(baseY - th + 4).toFixed(0)}px;transform:translate(${(-away * tw * 0.3).toFixed(1)}px, ${gy.toFixed(1)}px) rotate(${(-away * 13).toFixed(2)}deg);opacity:${gy < vh ? 1 : 0}`;
    smoke.forEach(s => {
      // once the rocket lifts, the puffs roll out to the sides, shrink and only then fade
      const spread = smooth(clamp(climb / 0.22)), dir = s.dx > 0.05 ? 1 : -1, grow = smooth(clamp((ignite - s.at) / 0.6)) * (1 - spread * 0.45), d = shipW * s.size * S0 * 1.32;
      const side = dir * shipW * S0 * (0.4 + Math.abs(s.dx) * 2.4) * spread;
      s.el.style.cssText = `width:${d.toFixed(0)}px;height:${d.toFixed(0)}px;left:${(launchX + shipW * s.dx * S0 * 1.32 + side - d / 2).toFixed(0)}px;top:${(baseY + shipH * (0.015 + s.dy) * S0 * 1.32 - d / 2).toFixed(0)}px;transform:translateY(${gy.toFixed(1)}px) scale(${grow.toFixed(3)});opacity:${grow > 0.02 && gy < vh ? (1 - smooth(clamp((spread - 0.55) / 0.45))).toFixed(2) : 0}`;
    });
    const weave = reduce ? 0 : climb;
    let cx = lerp(launchX, landX, climb) + Math.sin(y / 620) * vw * (wide ? 0.025 : 0.012) * weave;
    let cy = lerp(restY, cruiseY, climb) + Math.cos(y / 480) * vh * 0.06 * weave;
    let rot = Math.cos(y / 620) * 6 * climb, scale = lerp(S0, 1, climb);
    cx += Math.sin(y * 1.9) * rumble; cy += Math.cos(y * 2.7) * rumble;
    // The ship keeps out of the photos: it rides the top edge of the reel out of the frame,
    // and comes back in underneath it for the second half of the gallery.
    if (!reduce) {
      const rt = pinStart + stickTop - Math.min(y, pinStart) - Math.max(0, y - pinStart - pinLen), rb = rt + reelH;
      if (y < pinStart + pinLen * 0.5) {
        const lift = smooth(clamp((vh * 0.6 - rt) / Math.max(1, vh * 0.6 - stickTop)));
        cy = Math.min(cy, rt - shipH - 8 - lift * (shipH * 0.2 + 160));
      } else {
        const back = smooth(clamp((pp - 0.5) / 0.3)), free = smooth(clamp((y - pinStart - pinLen) / (vh * 0.45)));
        const fit = Math.min(1, Math.max(0.45, (vh - rb - 14) / shipH));
        scale = lerp(fit, 1, free);
        cy = Math.max(cy, lerp(vh + 20, rb + 6 - shipH * (1 - scale) / 2, back));
      }
    }
    cx = lerp(cx, vw * 0.5, stage); cy = lerp(cy, vh * 0.5 - shipH / 2, stage);
    scale = lerp(scale, wide ? 1.7 : 2.2, stage); rot = lerp(rot, 0, stage);
    if (!reduce) { cx += Math.sin(y * 1.7) * stage * 5; cy += Math.cos(y * 2.3) * stage * 5 - stage * vh * 0.05; }
    cx = lerp(cx, vw + shipW, walk);
    const land = smooth(clamp((vh * 0.95 - (landTop - y)) / Math.max(1, vh * 0.95 - (landTop - max))));
    const tx = parseFloat(pluto.style.getPropertyValue('--ship-x'));
    cx = lerp(cx, tx, smooth(clamp((land - 0.72) / 0.28))); cy = lerp(cy, landTop - y + landH * 0.52 - shipH / 2, land);
    rot = lerp(rot, 0, land); scale = lerp(scale, landH / shipW * 0.62, land);
    // Touchdown plays like a short film, never a cross-fade: the rocket sets down on the
    // spot, a dust cloud bursts over it, and the flag monkey jumps out of the cloud.
    const landed = land > 0.965;
    ship.style.transform = `translate(${(cx - shipW / 2).toFixed(1)}px, ${cy.toFixed(1)}px) rotate(${(rot + tilt * (1 - land)).toFixed(2)}deg) scale(${scale.toFixed(3)})`;
    const burn = ignite * (1 - smooth(clamp((land - 0.8) / 0.16)));
    trail.style.transform = `scale(${(lerp(0.62, 1.25, stage) * (0.5 + 0.5 * burn)).toFixed(3)}, ${(lerp(0.3, 1.5, stage) * burn).toFixed(3)})`;
    ship.classList.toggle('is-landed', landed);
    lander.classList.toggle('is-planted', landed);
    pluto.classList.toggle('is-planted', landed);
    if ((Math.abs(tilt) > 0.05 || warp > 0.03) && !ticking) { ticking = true; requestAnimationFrame(frame); }
  };
  const request = () => { if (!ticking) { ticking = true; requestAnimationFrame(frame); } };
  const refresh = () => { measure(); request(); };

  addEventListener('scroll', request, { passive: true });
  addEventListener('resize', refresh);
  addEventListener('load', refresh);
  new ResizeObserver(refresh).observe($('#main'));
  refresh();
})();
