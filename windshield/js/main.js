import { Renderer } from './renderer.js';
import { Scene } from './scene.js';
import { PRESETS } from './presets.js';
import { Cluster } from './cluster.js';
import { createUI, SIM_WEATHER } from './ui.js';
import * as wx from './weather.js';
import { sunElevationSin, moonPhase } from './sun.js';

const params = new URLSearchParams(location.search);
const canvas = document.getElementById('view');
const still = params.has('still') ? parseFloat(params.get('still')) : null;   // one fixed frame, for screenshots
const scene = new Scene();
const cluster = new Cluster();
let renderer = null;

const app = {
  status: 'loading',            // loading | refreshing | ready | error
  error: null,                  // offline | failed
  gpsError: null,               // denied | failed
  place: wx.store.place() || wx.DEFAULT_PLACE,
  forecast: null,
  sim: { preset: null, tod: null },
};
window.__app = app;

const TOD = { day: 0.72, sunset: 0.03, night: -0.5 };
const NIGHT_ICON = { sun: 'moon', partly: 'partlyNight' };
const samePlace = (a, b) => a && b && Math.abs(a.lat - b.lat) < 0.01 && Math.abs(a.lon - b.lon) < 0.01;

// What to show right now: the real weather, or the preview the person picked.
function view() {
  const now = new Date();
  let sun = sunElevationSin(now, app.place.lat, app.place.lon);
  if (app.sim.tod) sun = TOD[app.sim.tod];
  if (params.has('sun')) sun = parseFloat(params.get('sun'));
  const moon = params.has('moon') ? parseFloat(params.get('moon')) : moonPhase(now);
  const isDay = sun > -0.03;
  const f = app.forecast;

  if (app.sim.preset) {
    const p = PRESETS[app.sim.preset];
    const meta = SIM_WEATHER.find((s) => s[0] === app.sim.preset);
    const icon = !isDay && NIGHT_ICON[meta[2]] ? NIGHT_ICON[meta[2]] : meta[2];
    return {
      ready: true, temp: p.tempC, wind: Math.round(p.wind * 60), label: meta[1], icon, hi: p.tempC + 3, lo: p.tempC - 4,
      target: { wetGround: 0, ...p, sunElevation: sun, moonPhase: moon },
    };
  }
  if (!f) return { ready: false, target: { wetGround: 0, ...PRESETS.partly, sunElevation: sun, moonPhase: moon } };

  const c = f.current;
  const d = wx.describe(c.code, isDay);
  const d0 = f.daily[0] || {};
  const target = { wetGround: 0, ...wx.toScene(c, app.place, now), sunElevation: sun, moonPhase: moon };
  return { ready: true, temp: c.temp, wind: c.wind, label: d.label, icon: d.icon, hi: d0.max, lo: d0.min, target };
}

function clusterState(v) {
  const t = scene.target;
  return {
    ready: v.ready, temp: v.temp, wind: v.wind, hi: v.hi, lo: v.lo, label: v.label, icon: v.icon, city: app.place.name,
    msg: app.status === 'error' ? 'אין נתונים' : 'טוען נתונים',
    lights: scene.out.lights, fog: t.fog > 0.35, frost: v.ready && v.temp <= 3, wipers: t.rain > 0.02 || t.snow > 0.3,
  };
}

let current = null;
function apply() {
  current = view();
  scene.setTarget(current.target);
  ui.render(app, current);
}

// ---------- data ----------
let ctrl = null;
async function refresh() {
  if (ctrl) ctrl.abort();
  const mine = ctrl = new AbortController();
  app.status = app.forecast ? 'refreshing' : 'loading';
  apply();
  try {
    const f = await wx.fetchForecast(app.place, mine.signal);
    if (mine !== ctrl) return;
    if (!app.forecast && !app.sim.preset) scene.first = true;   // nothing real was on screen yet: show it at once, no slow fade from the placeholder
    app.forecast = f;
    app.status = 'ready';
    app.error = null;
    wx.store.setForecast(f);
  } catch (e) {
    if (e.name === 'AbortError' || mine !== ctrl) return;
    app.status = 'error';
    app.error = navigator.onLine === false ? 'offline' : 'failed';
  }
  apply();
}

function setPlace(p) {
  app.place = p;
  wx.store.setPlace(p);
  app.forecast = null;
  app.gpsError = null;
  refresh();
}

let searchCtrl = null;
let found = [];
async function search(q) {
  if (searchCtrl) searchCtrl.abort();
  const mine = searchCtrl = new AbortController();
  ui.setSearch({ state: 'loading' });
  try {
    found = await wx.searchPlaces(q, mine.signal);
    if (mine === searchCtrl) ui.setSearch({ state: 'done', items: found });
  } catch (e) {
    if (e.name !== 'AbortError' && mine === searchCtrl) ui.setSearch({ state: 'error' });
  }
}

function gps() {
  if (!navigator.geolocation) { app.gpsError = 'failed'; apply(); ui.closeSheet(); return; }
  ui.setGps('loading');
  navigator.geolocation.getCurrentPosition(async (pos) => {
    ui.setGps('idle');
    // two decimals is about a kilometre: enough for weather, and no more precise than it has to be
    const p = { name: 'המיקום שלי', region: '', lat: Math.round(pos.coords.latitude * 100) / 100, lon: Math.round(pos.coords.longitude * 100) / 100, gps: true };
    setPlace(p);
    ui.closeSheet();
    try {
      const n = await wx.reverseName(p.lat, p.lon);
      if (app.place !== p) return;
      p.name = n.name; p.region = n.region;
      wx.store.setPlace(p);
      if (app.forecast) wx.store.setForecast(app.forecast);
      apply();
    } catch { /* the generic name stays */ }
  }, (err) => {
    ui.setGps('idle');
    app.gpsError = err.code === 1 ? 'denied' : 'failed';
    apply();
    ui.closeSheet();
  }, { enableHighAccuracy: false, timeout: 12000, maximumAge: 600000 });
}

const ui = createUI({
  refresh,
  search,
  pick: (i) => { if (found[i]) setPlace(found[i]); },
  gps,
  sim: (s) => { Object.assign(app.sim, s); apply(); },
  dismiss: () => { app.gpsError = null; apply(); },
});

// ---------- drawing ----------
let last = performance.now();
const t0 = last;
let frameNo = 0;
const gov = { avg: 16, n: 0, level: 0, worldEvery: 1, on: !params.has('q') && params.get('gov') !== '0' };

// If the phone cannot hold the frame rate, give up resolution before smoothness.
function govern(raw) {
  if (!gov.on || raw > 0.5) return;            // a long gap is a tab switch, not a slow frame
  gov.avg += (raw * 1000 - gov.avg) * 0.05;
  if (++gov.n < 90 || gov.avg < 22 || gov.level >= 5) return;
  gov.level++;
  if (gov.level === 1) gov.worldEvery = 2;
  else if (gov.level === 2) renderer.worldScale = 0.48;
  else if (gov.level === 3) renderer.quality *= 0.8;
  else if (gov.level === 4) renderer.worldScale = 0.38;
  else renderer.quality *= 0.8;
  renderer.resize(true);
  gov.n = 0;
  gov.avg = 16;
}

function frame(now) {
  const raw = (now - last) / 1000;
  last = now;
  scene.update(Math.min(raw, 0.1), (now - t0) / 1000);
  if (cluster.draw(clusterState(current), Math.min(raw, 0.1))) renderer.setCluster(cluster.canvas);
  renderer.render(scene.out, gov.worldEvery === 2 && (frameNo & 1) === 1);
  frameNo++;
  govern(raw);
  window.__ready = true;
  requestAnimationFrame(frame);
}

function fontsReady() {
  if (!document.fonts || !document.fonts.load) return Promise.resolve();
  const all = Promise.all([
    document.fonts.load('600 30px "Barlow Semi Condensed"', '0123°'),
    document.fonts.load('500 30px "Barlow Semi Condensed"', '0123°'),
    document.fonts.load('500 30px "IBM Plex Sans Hebrew"', 'שמשה'),
    document.fonts.load('400 30px "IBM Plex Sans Hebrew"', 'שמשה'),
  ]).catch(() => {});
  return Promise.race([all, new Promise((r) => setTimeout(r, 3000))]);
}

async function boot() {
  const demo = params.get('demo');
  if (still != null) {
    app.sim.preset = PRESETS[demo] ? demo : 'partly';
    app.status = 'ready';
    app.quiet = true;                 // a screenshot of the scene, not of the preview banner
  } else {
    if (PRESETS[demo]) app.sim.preset = demo;
    const cached = wx.store.forecast();
    if (cached && samePlace(cached.place, app.place)) app.forecast = cached;
  }
  if (params.get('ui') === '0') document.body.classList.add('no-ui');
  apply();

  try {
    renderer = new Renderer(canvas);
    const dpr = window.devicePixelRatio || 1;
    renderer.quality = params.has('q') ? parseFloat(params.get('q')) : (dpr > 2 ? 2 / dpr : 1);
    if (params.has('ws')) renderer.worldScale = parseFloat(params.get('ws'));
    await renderer.load('./');
  } catch (e) {
    console.error(e);
    renderer = null;
    canvas.hidden = true;
    document.getElementById('fallback').hidden = false;
    window.__error = String((e && e.message) || e);
  }

  const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  scene.reducedMotion = mq.matches;
  mq.addEventListener('change', () => { scene.reducedMotion = mq.matches; });

  if (still != null) {
    await fontsReady();
    if (!renderer) return;
    scene.staticFrame = true;
    scene.settle();
    scene.first = false;
    if (params.has('flash')) scene.forceFlash = parseFloat(params.get('flash'));
    if (params.has('cars')) scene.fixedCars = params.get('cars').split(',').map(Number);
    scene.wiper.t = still;
    scene.wiper.running = false;
    scene.update(1 / 60, still);
    const w = scene.wiper;
    if (w.running) { w.t = still % w.period; scene.out.wiper = [w.t, w.period, w.sweep]; }
    cluster.draw(clusterState(current), 0, true);
    renderer.setCluster(cluster.canvas);
    renderer.render(scene.out);
    requestAnimationFrame(() => { renderer.render(scene.out); window.__ready = true; });
    return;
  }

  if (renderer) {
    cluster.draw(clusterState(current), 0, true);
    renderer.setCluster(cluster.canvas);
    fontsReady().then(() => { cluster.draw(clusterState(current), 0, true); renderer.setCluster(cluster.canvas); });
    requestAnimationFrame(frame);

    // a small look around with the mouse; the cabin shifts against the road
    canvas.addEventListener('pointermove', (e) => {
      if (e.pointerType !== 'mouse' || scene.reducedMotion) return;
      const r = canvas.getBoundingClientRect();
      scene.headTarget = [((e.clientX - r.left) / r.width - 0.5) * -0.010, ((e.clientY - r.top) / r.height - 0.5) * -0.006];
    });
    canvas.addEventListener('pointerleave', () => { scene.headTarget = [0, 0]; });
  } else {
    window.__ready = true;
  }

  refresh();
  setInterval(apply, 60 * 1000);                                    // the sun keeps moving
  setInterval(() => { if (!document.hidden) refresh(); }, 15 * 60 * 1000);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) return;
    last = performance.now();
    if (!app.forecast || Date.now() - app.forecast.fetchedAt > 10 * 60 * 1000) refresh(); else apply();
  });
  window.addEventListener('online', () => { if (app.status === 'error') refresh(); });

  if ('serviceWorker' in navigator && (location.protocol === 'https:' || params.get('sw') === '1')) {
    navigator.serviceWorker.register('sw.js').catch(() => {});
  }
}

boot().catch((e) => { console.error(e); window.__error = String((e && e.message) || e); });
