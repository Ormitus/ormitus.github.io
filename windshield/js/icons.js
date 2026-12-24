// Line icons on a 24 x 24 grid, drawn once and used twice: as inline SVG in the page
// and as Path2D on the instrument cluster canvas. A part is either a path string or
// { d, t: [dx, dy, scale] } for a path that is placed smaller inside the icon.

const CLOUD = 'M7.5 18.5h9.2a4.1 4.1 0 0 0 .9-8.1A6 6 0 0 0 6.1 9.6a4.6 4.6 0 0 0 1.4 8.9z';
const CLOUD_HIGH = 'M7.5 15h9.2a3.6 3.6 0 0 0 .8-7.1A5.5 5.5 0 0 0 6.9 7.2a4 4 0 0 0 .6 7.8z';
const CLOUD_LOW = 'M6.5 20h9.5a3.5 3.5 0 0 0 .6-6.95A5 5 0 0 0 7 12.6a3.8 3.8 0 0 0-.5 7.4z';
const MOON = 'M20 13.5A8.5 8.5 0 1 1 10.5 4a7 7 0 0 0 9.5 9.5z';

export const ICONS = {
  sun: ['M12 7.6a4.4 4.4 0 1 0 0 8.8a4.4 4.4 0 0 0 0-8.8z', 'M12 2.4v2.1M12 19.5v2.1M2.4 12h2.1M19.5 12h2.1M5.2 5.2l1.5 1.5M17.3 17.3l1.5 1.5M5.2 18.8l1.5-1.5M17.3 6.7l1.5-1.5'],
  moon: [MOON],
  cloud: [CLOUD],
  partly: ['M13.1 8.6A3.2 3.2 0 1 1 18.4 10.1', 'M16.2 2.3v1.6M11 4.7l1.1 1.1M21.4 4.7l-1.1 1.1M20.6 7.8h1.6', CLOUD_LOW],
  partlyNight: [{ d: MOON, t: [12.6, -1.3, 0.46] }, CLOUD_LOW],
  drizzle: [CLOUD_HIGH, 'M9 18v1.3M12.5 19.6v1.3M16 18v1.3'],
  rain: [CLOUD_HIGH, 'M8.6 17.8l-1.1 2.9M12.6 17.8l-1.1 2.9M16.6 17.8l-1.1 2.9'],
  storm: [CLOUD_HIGH, 'M12.9 16.4l-2.4 3.2h3l-1.9 2.9'],
  snow: [CLOUD_HIGH, 'M8.6 18.2h.01M12.2 18.2h.01M15.8 18.2h.01M10.4 21h.01M14 21h.01'],
  fog: [CLOUD_HIGH, 'M5 18.4h14M7.5 21.4h9'],
  wind: ['M3 8.5h10.2a2.6 2.6 0 1 0-2.5-3.3', 'M3 12.5h15.2a2.8 2.8 0 1 1-2.7 3.6', 'M3 16.5h7.2a2.3 2.3 0 1 1-2.2 3'],
  drop: ['M12 3.2c3.2 3.9 5.6 6.9 5.6 10.1a5.6 5.6 0 0 1-11.2 0c0-3.2 2.4-6.2 5.6-10.1z'],
  gauge: ['M4.2 17.5a8.6 8.6 0 1 1 15.6 0', 'M12 13.6l3.6-5.2', 'M12 13.6h.01'],
  eye: ['M2.5 12c2.5-4.3 5.7-6.4 9.5-6.4s7 2.1 9.5 6.4c-2.5 4.3-5.7 6.4-9.5 6.4S5 16.3 2.5 12z', 'M12 9.2a2.8 2.8 0 1 0 0 5.6a2.8 2.8 0 0 0 0-5.6z'],
  uv: ['M12 8.2a3.8 3.8 0 1 0 0 7.6a3.8 3.8 0 0 0 0-7.6z', 'M12 3v2M12 19v2M3 12h2M19 12h2'],
  sunrise: ['M4 18.5h16', 'M7.2 18.5a4.8 4.8 0 0 1 9.6 0', 'M12 4.5v5M9.6 6.9L12 4.5l2.4 2.4', 'M4.6 12.4l1.5 1.2M19.4 12.4l-1.5 1.2'],
  sunset: ['M4 18.5h16', 'M7.2 18.5a4.8 4.8 0 0 1 9.6 0', 'M12 4.5v5M9.6 7.1L12 9.5l2.4-2.4', 'M4.6 12.4l1.5 1.2M19.4 12.4l-1.5 1.2'],
  umbrella: ['M3.5 12.5a8.5 8.5 0 0 1 17 0z', 'M12 12.5v6.2a2.1 2.1 0 0 0 4.2 0', 'M12 4V2.8'],
  pin: ['M12 21.2c4-4.3 6.2-7.6 6.2-10.7a6.2 6.2 0 0 0-12.4 0c0 3.1 2.2 6.4 6.2 10.7z', 'M12 8.2a2.3 2.3 0 1 0 0 4.6a2.3 2.3 0 0 0 0-4.6z'],
  locate: ['M12 6.5a5.5 5.5 0 1 0 0 11a5.5 5.5 0 0 0 0-11z', 'M12 2.5v4M12 17.5v4M2.5 12h4M17.5 12h4', 'M12 12h.01'],
  search: ['M10.8 4a6.8 6.8 0 1 0 0 13.6a6.8 6.8 0 0 0 0-13.6z', 'M15.8 15.8l4.4 4.4'],
  close: ['M6 6l12 12M18 6L6 18'],
  up: ['M6 14.5l6-6 6 6'],
  down: ['M6 9.5l6 6 6-6'],
  refresh: ['M19.5 12a7.5 7.5 0 1 1-2.4-5.5', 'M19.6 3.6v4.2h-4.2'],
  beam: ['M9.5 6.5c-3.2.4-5 2.6-5 5.5s1.8 5.1 5 5.5z', 'M12.5 8h7M12.5 12h7M12.5 16h7'],
  foglamp: ['M10 6.5c-3.2.4-5 2.6-5 5.5s1.8 5.1 5 5.5z', 'M13 8.4h6.5M13 12h6.5M13 15.6h6.5', 'M16.2 6.4c1 1.3-1 2.6 0 3.9s-1 2.6 0 3.9s-1 2.3 0 3.4'],
  frost: ['M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9', 'M9.6 4.6L12 7l2.4-2.4M9.6 19.4L12 17l2.4 2.4'],
  wiper: ['M3.5 15.5a13 13 0 0 1 17 0l-2.2 3.2H5.7z', 'M12 18.7l4.6-8.4'],
};

const partD = (p) => (typeof p === 'string' ? p : p.d);

export function iconSvg(name, cls = '') {
  const parts = ICONS[name] || ICONS.cloud;
  const body = parts.map((p) => {
    if (typeof p === 'string') return `<path d="${p}"/>`;
    const [dx, dy, s] = p.t;
    return `<path d="${p.d}" transform="translate(${dx} ${dy}) scale(${s})" vector-effect="non-scaling-stroke"/>`;
  }).join('');
  return `<svg class="ic ${cls}" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${body}</svg>`;
}

const cache = new Map();
function path2d(d) {
  let p = cache.get(d);
  if (!p) { p = new Path2D(d); cache.set(d, p); }
  return p;
}

// Draws an icon centred on (cx, cy), `size` pixels wide.
export function drawIcon(ctx, name, cx, cy, size, color, weight = 1.6) {
  const parts = ICONS[name] || ICONS.cloud;
  const k = size / 24;
  ctx.save();
  ctx.translate(cx - size / 2, cy - size / 2);
  ctx.scale(k, k);
  ctx.strokeStyle = color;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  for (const p of parts) {
    if (typeof p === 'string') {
      ctx.lineWidth = weight;
      ctx.stroke(path2d(p));
    } else {
      const [dx, dy, s] = p.t;
      ctx.save();
      ctx.translate(dx, dy);
      ctx.scale(s, s);
      ctx.lineWidth = weight / s;
      ctx.stroke(path2d(partD(p)));
      ctx.restore();
    }
  }
  ctx.restore();
}
