// Design Forward case study: loops load and play only while on screen. With reduced motion they stay as stills with controls.
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const videos = [...document.querySelectorAll('.df-video video')];
if (reduce || !('IntersectionObserver' in window)) {
  for (const v of videos) { v.src = v.dataset.src; v.preload = 'none'; v.controls = true; }
} else {
  const io = new IntersectionObserver(entries => {
    for (const e of entries) {
      const v = e.target;
      if (e.isIntersecting) {
        if (!v.src) v.src = v.dataset.src;
        v.play().catch(() => { v.controls = true; });
      } else if (!v.paused) v.pause();
    }
  }, { rootMargin: '200px 0px', threshold: 0.01 });
  for (const v of videos) io.observe(v);
}
