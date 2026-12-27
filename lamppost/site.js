// Lamppost, the website. Plain script, no libraries.
// Everything is in the HTML already, in its first state. This only answers what is pressed. Sample data only.
{
  const $ = id => document.getElementById(id);
  const all = (query, root = document) => [...root.querySelectorAll(query)];
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  // Plays a short CSS animation again.
  const again = (el, name) => { el.classList.remove(name); void el.offsetWidth; el.classList.add(name); };
  // Runs something once, the first time an element is on the screen.
  const once = (el, run, amount) => new IntersectionObserver((seen, watcher) => {
    if (seen.some(x => x.isIntersecting)) { watcher.disconnect(); run(); }
  }, { threshold: amount }).observe(el);

  /* ---------- The four screens: a stop for the keyboard only where the row can be scrolled ---------- */
  const row = document.querySelector('.screens ol');
  new ResizeObserver(() => { row.scrollWidth > row.clientWidth + 1 ? row.tabIndex = 0 : row.removeAttribute('tabindex'); }).observe(row);

  /* ---------- One glance: what Home says after each walk of the day ---------- */
  const steps = all('#day .step'), answers = all('#line p');
  const glance = (at, moved) => {
    const { textContent: letter } = steps[at].querySelector('.who');
    steps.forEach((step, i) => {
      const state = i <= at ? 'done' : i === at + 1 ? 'next' : 'later', button = step.querySelector('button');
      step.className = `step ${state}`;
      button.setAttribute('aria-pressed', i === at);
      button.setAttribute('aria-label', `${button.dataset.slot} walk, ${{ done: `done by ${button.dataset.name}`, next: 'up next', later: 'not yet' }[state]}`);
    });
    answers.forEach((p, i) => { p.hidden = i !== at; });
    $('awake').hidden = at === 2; $('asleep').hidden = at !== 2;
    $('circle').className = `circle t${letter}`;
    $('by').className = `who ${letter}`; $('by').textContent = letter;
    if (moved) { again($('line'), 'swap'); again($('by'), 'pop'); }
  };
  steps.forEach((step, i) => step.querySelector('button').addEventListener('click', () => glance(i, true)));
  all('[data-day]').forEach(link => link.addEventListener('click', () => glance(+link.dataset.day)));
  // The sleeping dog is fetched before anybody presses Evening.
  once($('glance'), () => { $('asleep').loading = 'eager'; }, 0);

  /* ---------- On the way: the route and what was logged on it ---------- */
  const route = $('route'), pin = $('pin'), length = route.getTotalLength(), logged = ['pee'];
  let touched = false;
  const card = id => $('cards').querySelector(`[data-log=${id}]`);
  const log = (id, on) => {
    const i = logged.indexOf(id);
    if (i >= 0) logged.splice(i, 1);
    if (on) logged.push(id);
    $(`m-${id}`).classList.toggle('on', on);
    card(id).setAttribute('aria-pressed', on);
    $('logged').textContent = logged.length ? `Logged: ${card(logged.at(-1)).textContent}` : '';
  };
  $('cards').addEventListener('click', event => {
    const button = event.target.closest('[data-log]');
    if (!button) return;
    touched = true;
    log(button.dataset.log, button.getAttribute('aria-pressed') !== 'true');
    again($('logged'), 'swap');
  });
  if (!calm) {
    const walk = part => {
      const { x, y } = route.getPointAtLength(part * length);
      pin.setAttribute('transform', `translate(${x} ${y})`);
      route.style.strokeDasharray = part < 1 ? `${part * length} ${length}` : 'none';
    };
    walk(.001); log('pee', false);
    once(route.closest('.map'), () => {
      let start, passed = false;
      const frame = now => {
        start ??= now;
        const part = Math.min(1, Math.max(.001, (now - start) / 3600));
        walk(part);
        if (part > .13 && !passed) { passed = true; if (!touched) log('pee', true); }
        if (part < 1) requestAnimationFrame(frame);
      };
      requestAnimationFrame(frame);
    }, .35);
    $('party').classList.add('wait');
    once($('party'), () => $('party').classList.replace('wait', 'play'), .5);
  }

  /* ---------- The credit: a walk goes to whoever holds the leash ---------- */
  const GOAL = 21;
  let week = { o: 9, a: 8 };
  all('[data-hold]').forEach(button => button.addEventListener('click', () => {
    if (week.o + week.a >= GOAL) week = { o: 0, a: 0 };
    week[button.dataset.hold]++;
    const [a, o] = $('bar').children, sum = week.o + week.a;
    a.style.setProperty('--p', sum / GOAL * 100); a.hidden = !week.a;
    o.style.setProperty('--p', week.o / GOAL * 100); o.hidden = !week.o;
    $('n-o').textContent = week.o; $('n-a').textContent = week.a;
    $('count').textContent = sum >= GOAL ? 'Walk goal reached' : `${sum} walk${sum === 1 ? '' : 's'} this week`;
  }));

  /* ---------- Apple Health, Oura Ring and Garmin, planned: with none of them on, two tiles have nothing to say ---------- */
  const linked = ['Apple Health']; // The last one switched on is the one the walk reads from.
  all('[data-link]').forEach(button => button.addEventListener('click', () => {
    const name = button.dataset.link, at = linked.indexOf(name), was = linked.at(-1);
    if (at < 0) linked.push(name); else linked.splice(at, 1);
    button.setAttribute('aria-checked', at < 0);
    const now = linked.at(-1);
    if (now === was) return;
    $('from').textContent = now ? `Heart rate and energy from Ori's ${now}` : 'Connect one for heart rate and energy';
    $('numbers').classList.toggle('off', !now);
    all('.rate .fig, .energy .fig', $('numbers')).forEach(el => again(el, 'swap'));
  }));

  /* ---------- Medals ---------- */
  const medals = all('[data-medal]');
  $('badges').addEventListener('click', event => {
    const button = event.target.closest('[data-medal]');
    if (!button) return;
    const [badge, name, text] = $('shown').children, copy = button.firstElementChild.cloneNode(true);
    copy.classList.add('pop'); badge.replaceWith(copy);
    name.textContent = button.getAttribute('aria-label'); text.textContent = button.dataset.medal;
    medals.forEach(b => b.setAttribute('aria-pressed', b === button));
  });
}
