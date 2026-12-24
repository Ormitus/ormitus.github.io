// Turns "what the weather is" into the numbers the shaders need, and animates them:
// smooth changes between states, wipers, traffic, lightning, the drive itself.

import { PLATE } from './renderer.js';

const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const mix = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

// Where the sun sits relative to the direction of travel. The road always runs a little
// left of the sun so that a low sun shows up in the right half of the glass.
const SUN_AZ = 0.21;
const MOON_AZ = -0.27;

function rand(seed) {
  let s = seed >>> 0;
  return () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; };
}

export class Scene {
  constructor() {
    // what the weather asks for
    this.target = {
      cloud: 0.2, storm: 0, fog: 0, rain: 0, snow: 0, wind: 0.2,
      snowCover: 0, thunder: 0, tempC: 20, humidity: 0.5, sunElevation: 0.6, moonPhase: 0.5,
    };
    // what is on screen now; eased toward the target
    this.cur = { ...this.target, wet: 0, glassWet: 0, mist: 0, frost: 0 };
    this.time = 0;
    this.travel = 1200;
    this.reducedMotion = false;
    this.head = [0, 0];
    this.headTarget = [0, 0];
    this.wiper = { t: 9, period: 1.3, sweep: 1.3, running: false };
    this.flash = 0;
    this.flashPos = [0.1, 0.2];
    this.nextStrike = 4;
    this.strikeAge = 99;
    this.rng = rand(20261224);
    this.cars = [
      { z: -1, wait: 3 },
      { z: -1, wait: 11 },
    ];
    this.first = true;
    this.out = this._blank();
  }

  _blank() {
    return {
      time: 0, travel: 0, sunDir: [0, 1, 0], moonDir: [0, 1, 0], moonPhase: 0.5,
      cloud: 0, storm: 0, fog: 0, rain: 0, snow: 0, wet: 0, snowCover: 0, flash: 0, flashPos: [0, 0],
      wind: 0, lights: 0, defocus: 0, exposure: 1, speed: 25,
      carA: [0, 0, 0, 0], carB: [0, 0, 0, 0], carAhead: [90, 0, 0, 0],
      head: [0, 0], shake: [0, 0], glassWet: 0, wiper: [9, 1.3, 1.3], wiperOn: 0, mist: 0, frost: 0,
      cabin: [1, 1, 1], ambient: [0.8, 0.85, 0.9], night: 0, sunUv: [0, 0, 0], sunCol: [1, 0.95, 0.85],
      clusterOn: 1, hudOn: 1, dashRefl: 0.05, grain: 0.03,
    };
  }

  setTarget(t) { Object.assign(this.target, t); }

  // jump straight to the target, used for the first frame and for stills
  settle() {
    const c = this.cur, t = this.target;
    for (const k of Object.keys(t)) c[k] = t[k];
    c.wet = Math.max(t.rain > 0.02 ? 1 : 0, t.wetGround || 0);
    c.glassWet = t.rain > 0.02 ? clamp(0.45 + t.rain * 0.6, 0, 1) : 0;
    c.mist = this._mistTarget();
    c.frost = this._frostTarget();
  }

  _mistTarget() {
    const t = this.target;
    const cold = smooth(14, 4, t.tempC);
    return clamp(t.fog * 0.55 + cold * smooth(0.75, 0.97, t.humidity) * 0.55 + (t.rain > 0.3 ? 0.12 : 0), 0, 0.85);
  }
  _frostTarget() {
    const t = this.target;
    return clamp(smooth(1.5, -6, t.tempC) * (0.35 + 0.65 * t.humidity), 0, 1) * (t.rain > 0.05 ? 0.3 : 1);
  }

  update(dt, clockTime) {
    const c = this.cur, t = this.target;
    const rm = this.reducedMotion;
    if (this.first) { this.settle(); this.first = false; }

    const ease = (tau) => 1 - Math.exp(-dt / tau);
    for (const k of ['cloud', 'storm', 'fog', 'wind', 'thunder', 'tempC', 'humidity', 'sunElevation', 'moonPhase']) {
      c[k] += (t[k] - c[k]) * ease(2.2);
    }
    c.rain += (t.rain - c.rain) * ease(t.rain > c.rain ? 2.5 : 4.0);
    c.snow += (t.snow - c.snow) * ease(3.0);
    c.snowCover += (t.snowCover - c.snowCover) * ease(5.0);
    const wetT = Math.max(t.rain > 0.02 ? 1 : 0, t.wetGround || 0);
    c.wet += (wetT - c.wet) * ease(wetT > c.wet ? 4 : 14);
    const gwT = t.rain > 0.02 ? clamp(0.45 + t.rain * 0.6, 0, 1) : (t.snow > 0.05 ? 0.12 : 0);
    c.glassWet += (gwT - c.glassWet) * ease(gwT > c.glassWet ? 3.5 : 9);
    c.mist += (this._mistTarget() - c.mist) * ease(6);
    c.frost += (this._frostTarget() - c.frost) * ease(6);

    // ---- the drive ----
    const speed = rm ? 0 : 25 * (1 - 0.28 * c.rain - 0.40 * c.fog - 0.38 * c.snow);
    this.time = clockTime;
    this.travel += speed * dt;
    if (this.travel > 60000) this.travel -= 58800;

    // ---- sun, moon, light ----
    const el = Math.asin(clamp(c.sunElevation, -1, 1));
    const sunDir = [Math.cos(el) * Math.sin(SUN_AZ), Math.sin(el), Math.cos(el) * Math.cos(SUN_AZ)];
    const mel = 0.27;
    const moonDir = [Math.cos(mel) * Math.sin(MOON_AZ), Math.sin(mel), Math.cos(mel) * Math.cos(MOON_AZ)];
    const se = sunDir[1];
    const day = smooth(-0.10, 0.22, se);
    const night = 1 - smooth(-0.30, -0.04, se);
    const twi = Math.exp(-Math.pow((se - 0.01) / 0.17, 2));
    const cloudBlock = smooth(0.35, 0.95, c.cloud);
    const gloom = clamp(c.storm * 0.55 + c.fog * 0.15 + cloudBlock * 0.12, 0, 0.8);

    // ---- wipers ----
    const w = this.wiper;
    const need = c.glassWet > 0.08 && (t.rain > 0.02 || t.snow > 0.3 || c.glassWet > 0.3);
    let period, sweep;
    if (c.rain > 0.70) { sweep = 0.78; period = 0.78; }
    else if (c.rain > 0.32) { sweep = 1.25; period = 1.25; }
    else { sweep = 1.3; period = 4.6; }
    if (rm) { sweep = 2.4; period = 9; }
    w.t += dt;
    if (w.t >= w.period) {
      if (need) { w.t = w.t % w.period; w.period = period; w.sweep = sweep; w.running = true; }
      else { w.running = false; w.t = w.period + 1; }
    }
    if (!w.running && need) { w.t = 0; w.period = period; w.sweep = sweep; w.running = true; }

    // ---- lightning ----
    this.strikeAge += dt;
    if (c.thunder > 0.5 && !this.staticFrame) {
      this.nextStrike -= dt;
      if (this.nextStrike <= 0) {
        this.strikeAge = 0;
        this.flashPos = [this.rng() * 0.5 - 0.25, 0.12 + this.rng() * 0.2];
        this.nextStrike = 5 + this.rng() * 10;
      }
    }
    const a = this.strikeAge;
    let flash = Math.exp(-a * 9) * smooth(0, 0.03, a);
    if (!rm) flash += 0.55 * Math.exp(-Math.max(a - 0.42, 0) * 11) * smooth(0.42, 0.45, a);
    this.flash = clamp(flash * (rm ? 0.35 : 1), 0, 1);
    if (this.forceFlash != null) this.flash = this.forceFlash;

    // ---- traffic ----
    const lights = clamp(Math.max(night, smooth(0.25, 0.6, c.rain), smooth(0.3, 0.7, c.fog), smooth(0.3, 0.7, c.snow), twi * 0.0 + (1 - day) * 0.9), 0, 1);
    const closing = Math.max(speed, 6) + 22;
    const carOut = [];
    for (let i = 0; i < 2; i++) {
      const car = this.cars[i];
      if (car.z < 0) {
        car.wait -= dt;
        if (car.wait <= 0 && !rm) car.z = 560 + this.rng() * 120;
      } else {
        car.z -= closing * dt;
        if (car.z < 5) { car.z = -1; car.wait = 5 + this.rng() * 16; }
      }
      carOut.push([car.z, car.z > 0 ? smooth(680, 520, car.z) : 0, i, 0]);
    }
    if (this.fixedCars) { carOut[0] = [this.fixedCars[0], 1, 0, 0]; carOut[1] = [this.fixedCars[1], 1, 1, 0]; }
    const aheadOn = this.fixedCars ? 1 : smooth(-0.3, 0.3, Math.sin(clockTime * 0.031 + 0.8));
    const aheadZ = 96 + 26 * Math.sin(clockTime * 0.047) + 9 * Math.sin(clockTime * 0.13);

    // ---- camera ----
    const precip = Math.max(c.rain, c.snow * 0.6);
    const defocus = clamp(c.glassWet * 0.55 + c.mist * 0.2 + precip * 0.25, 0, 1);
    let exposure = mix(1.0, 1.12, cloudBlock) * mix(1, 0.62, c.storm * day) * mix(1, 0.92, c.fog);
    exposure *= mix(1.0, 3.4, night) * mix(1.0, 1.25, twi * (1 - day)) * mix(1.0, 0.86, c.snow);

    const o = this.out;
    o.time = rm ? clockTime * 0.25 : clockTime;
    o.travel = this.travel;
    o.sunDir = sunDir; o.moonDir = moonDir; o.moonPhase = c.moonPhase;
    o.cloud = c.cloud; o.storm = c.storm; o.fog = c.fog; o.rain = c.rain; o.snow = c.snow;
    o.wet = c.wet; o.snowCover = c.snowCover; o.flash = this.flash; o.flashPos = this.flashPos;
    o.wind = c.wind; o.lights = lights; o.defocus = defocus; o.exposure = exposure; o.speed = speed;
    o.carA = carOut[0]; o.carB = carOut[1];
    o.carAhead = [aheadZ, aheadOn, 0.1 * Math.sin(clockTime * 0.09), 0.3];

    // head movement and road vibration
    this.head[0] += (this.headTarget[0] - this.head[0]) * ease(0.18);
    this.head[1] += (this.headTarget[1] - this.head[1]) * ease(0.18);
    o.head = this.head;
    const vib = rm ? 0 : speed / 25;
    o.shake = [
      (Math.sin(clockTime * 13.1) * 0.5 + Math.sin(clockTime * 31.7) * 0.25) * 0.00045 * vib,
      (Math.sin(clockTime * 17.3) * 0.6 + Math.sin(clockTime * 43.1) * 0.3 + Math.sin(clockTime * 2.1) * 1.2) * 0.00060 * vib,
    ];

    o.glassWet = c.glassWet;
    o.wiper = [w.t, w.period, w.sweep];
    o.wiperOn = w.running ? 1 : 0;
    o.mist = c.mist;
    o.frost = c.frost;
    o.night = night;

    // cabin light: the plate was shot under flat overcast daylight (= 1,1,1)
    const sunny = day * (1 - cloudBlock) * (1 - c.fog);
    const dayCabin = [
      mix(0.90, 1.10, sunny) * (1 - gloom * 0.55),
      mix(0.90, 1.05, sunny) * (1 - gloom * 0.55),
      mix(0.93, 0.98, sunny) * (1 - gloom * 0.50),
    ];
    const twiCabin = [0.50, 0.38, 0.34];
    const nightCabin = [0.15, 0.17, 0.23];
    const k = day, tk = twi * (1 - day) * 0.9;
    o.cabin = [0, 1, 2].map((i) => mix(mix(nightCabin[i], twiCabin[i], tk), dayCabin[i], k));
    const dayAmb = [mix(0.62, 0.86, sunny) * (1 - gloom * 0.5), mix(0.65, 0.88, sunny) * (1 - gloom * 0.5), mix(0.70, 0.95, sunny) * (1 - gloom * 0.45)];
    const twiAmb = [0.55, 0.36, 0.30];
    const nightAmb = [0.018, 0.026, 0.045];
    o.ambient = [0, 1, 2].map((i) => mix(mix(nightAmb[i], twiAmb[i], tk), dayAmb[i], k));

    // sun as seen on the glass
    const sx = PLATE.vp[0] + (sunDir[0] / sunDir[2]) * PLATE.focal / PLATE.aspect;
    const sy = PLATE.vp[1] - (sunDir[1] / sunDir[2]) * PLATE.focal;
    const sunVis = smooth(-0.06, 0.03, se) * (1 - cloudBlock) * (1 - c.fog * 0.9) * (1 - c.rain);
    const above = smooth(0.62, 0.0, 0.15 - sy);       // fades as the sun climbs out of the frame
    const warmth = smooth(0.0, 0.35, se);
    o.sunUv = [sx, sy, sunVis * above * mix(0.55, 0.85, warmth)];
    o.sunCol = [1.0, mix(0.55, 0.95, warmth), mix(0.25, 0.84, warmth)];

    o.dashRefl = 0.035 + 0.11 * sunny;
    o.clusterOn = mix(0.92, 0.80, night);
    o.hudOn = 1;
    o.grain = mix(0.026, 0.060, night);
  }
}
