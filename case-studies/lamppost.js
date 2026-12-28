/* Lamppost: the bar shows the chapter being read, the recorded walk plays only while it is on screen, and the film starts on a press. */
(() => {
  const calm = matchMedia('(prefers-reduced-motion: reduce)');

  const links = [...document.querySelectorAll('.nav-chapters a')];
  const chapters = links.map(link => document.querySelector(link.getAttribute('href')));
  const read = new Set();
  const mark = () => {
    const current = chapters.findLastIndex(chapter => read.has(chapter));
    links.forEach((link, i) => link.setAttribute('aria-current', String(i === current)));
  };
  // A thin band under the bar: the chapter that crosses it is the one being read. The gold poster belongs to App.
  const band = new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      const chapter = target.id === 'poster' ? document.querySelector('#app') : target;
      if (isIntersecting) read.add(chapter); else read.delete(chapter);
    }
    mark();
  }, { rootMargin: '-30% 0px -69% 0px' });
  for (const part of [...chapters, document.querySelector('#poster')]) if (part) band.observe(part);

  const loop = document.querySelector('[data-loop]');
  const toggle = document.querySelector('[data-toggle]');
  if (loop && toggle) {
    let wanted = !calm.matches;
    const label = () => { toggle.textContent = wanted ? 'Pause' : 'Play'; };
    const start = async () => {
      // A play that is cut short by a pause also rejects. Only a refusal by the browser changes the button.
      try { await loop.play(); } catch (error) { if (error.name === 'NotAllowedError') { wanted = false; label(); } }
    };
    label();
    new IntersectionObserver(entries => {
      if (entries.at(-1).isIntersecting && wanted) start(); else loop.pause();
    }, { threshold: .25 }).observe(loop);
    toggle.addEventListener('click', () => {
      wanted = !wanted;
      label();
      if (wanted) start(); else loop.pause();
    });
  }

  for (const button of document.querySelectorAll('[data-play]')) {
    const video = button.parentElement.querySelector('video');
    button.addEventListener('click', async () => {
      button.hidden = true;
      video.controls = true;
      video.focus({ preventScroll: true });
      try { await video.play(); } catch { button.hidden = false; video.controls = false; }
    });
    video.addEventListener('ended', () => {
      video.controls = false;
      video.load();
      button.hidden = false;
    });
  }
})();
