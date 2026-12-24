// The instrument cluster and the head-up display, drawn on a 2D canvas that the
// renderer uses as a texture. Rows 0..364 are the cluster screen, rows 364..512 the HUD.
// The wind is the speedometer, the temperature takes the place of the rev counter.

import { drawIcon } from './icons.js';

const W = 1024, H = 512, CL_H = 364;
const XS = 1.056;                 // the screen is shown a little narrower than it is drawn
const VW = W / XS;
const HUD_XS = 2.08;              // same idea for the HUD strip
const HUD_VW = W / HUD_XS;
const NUM = '"Barlow Semi Condensed", "IBM Plex Sans Hebrew", system-ui, sans-serif';
const TXT = '"IBM Plex Sans Hebrew", "Barlow Semi Condensed", system-ui, sans-serif';
const AMBER = '#ffb23e';
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

export class Cluster {
  constructor() {
    this.canvas = document.createElement('canvas');
    this.canvas.width = W;
    this.canvas.height = H;
    this.ctx = this.canvas.getContext('2d');
    this.shown = { wind: 0, temp: 0, started: false };
    this.key = '';
  }

  // v: { ready, temp, wind, hi, lo, label, icon, city, lights, fog, frost, wipers }
  // Returns true when the picture changed and the texture needs a new upload.
  draw(v, dt = 0, force = false) {
    const s = this.shown;
    if (v.ready) {
      if (!s.started) { s.wind = 0; s.temp = clamp(v.temp, -20, 50); s.started = true; }
      const k = dt > 0 ? 1 - Math.exp(-dt / 0.55) : 1;
      s.wind += (v.wind - s.wind) * k;
      s.temp += (v.temp - s.temp) * k;
    }
    const key = [v.ready, Math.round(s.wind * 3), Math.round(s.temp * 3), Math.round(v.temp ?? 0), Math.round(v.wind ?? 0),
      v.hi, v.lo, v.label, v.icon, v.city, v.msg, v.lights > 0.5, v.fog, v.frost, v.wipers].join('|');
    if (key === this.key && !force) return false;
    this.key = key;

    const c = this.ctx;
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.fillStyle = '#000';
    c.fillRect(0, 0, W, H);

    // ---------- cluster ----------
    c.save();
    c.beginPath(); c.rect(0, 0, W, CL_H); c.clip();
    c.fillStyle = '#040506';
    c.fillRect(0, 0, W, CL_H);
    c.setTransform(XS, 0, 0, 1, 0, 0);
    c.direction = 'ltr';

    const windMax = v.ready && v.wind > 95 ? 160 : 100;
    this._gauge(190, 186, 148, {
      min: 0, max: windMax, major: windMax / 5, minor: windMax / 10,
      value: v.ready ? s.wind : 0,
      text: v.ready ? String(Math.round(v.wind)) : '--',
      unit: 'קמ״ש',
      zones: [{ from: windMax * 0.75, to: windMax, color: 'rgba(255,72,56,0.9)' }],
    });
    this._gauge(VW - 190, 186, 148, {
      min: -20, max: 50, major: 10, minor: 5,
      value: v.ready ? s.temp : -20,
      text: v.ready ? Math.round(v.temp) + '°' : '--',
      unit: 'טמפרטורה',
      zones: [{ from: -20, to: 0, color: 'rgba(96,170,255,0.9)' }, { from: 35, to: 50, color: 'rgba(255,72,56,0.9)' }],
    });

    // centre display
    const cx = VW / 2;
    const tell = [];
    if (v.lights > 0.5) tell.push(['beam', '#35d07f']);
    if (v.fog) tell.push(['foglamp', AMBER]);
    if (v.frost) tell.push(['frost', AMBER]);
    if (v.wipers) tell.push(['wiper', '#9fd4ff']);
    tell.forEach(([name, color], i) => {
      drawIcon(c, name, cx + (i - (tell.length - 1) / 2) * 50, 46, 36, color, 1.9);
    });
    c.textAlign = 'center';
    c.textBaseline = 'alphabetic';
    if (v.ready) {
      drawIcon(c, v.icon, cx, 126, 96, '#f4f6f8', 1.5);
      c.direction = 'rtl';
      c.fillStyle = '#f4f6f8';
      c.font = `500 34px ${TXT}`;
      c.fillText(v.label, cx, 214, 268);
      c.fillStyle = 'rgba(244,246,248,0.6)';
      c.font = `400 25px ${TXT}`;
      c.fillText(v.city || '', cx, 250, 268);
      c.direction = 'ltr';
      if (v.hi != null && v.lo != null) {
        c.font = `500 31px ${NUM}`;
        c.fillStyle = 'rgba(244,246,248,0.9)';
        c.fillText(`${Math.round(v.hi)}°  /  ${Math.round(v.lo)}°`, cx, 300);
      }
    } else {
      c.direction = 'rtl';
      c.fillStyle = 'rgba(244,246,248,0.6)';
      c.font = `400 28px ${TXT}`;
      c.fillText(v.msg || 'טוען נתונים', cx, 190);
      c.direction = 'ltr';
    }
    c.restore();

    // ---------- head-up display ----------
    if (v.ready) {
      c.save();
      c.setTransform(HUD_XS, 0, 0, 1, 0, CL_H);
      const hc = '#d8f3ff';
      c.shadowColor = 'rgba(150,220,255,0.55)';
      c.shadowBlur = 7;
      const mid = HUD_VW / 2;
      drawIcon(c, v.icon, mid - 96, 76, 92, hc, 1.7);
      c.fillStyle = hc;
      c.direction = 'ltr';
      c.textAlign = 'center';
      c.textBaseline = 'middle';
      c.font = `600 118px ${NUM}`;
      c.fillText(Math.round(v.temp) + '°', mid + 66, 80);
      c.restore();
    }
    return true;
  }

  _gauge(cx, cy, R, o) {
    const c = this.ctx;
    const A0 = Math.PI * 0.75, A1 = Math.PI * 2.25;
    const ang = (val) => A0 + (A1 - A0) * clamp((val - o.min) / (o.max - o.min), 0, 1);

    const g = c.createRadialGradient(cx, cy - R * 0.25, R * 0.1, cx, cy, R);
    g.addColorStop(0, '#171a20');
    g.addColorStop(1, '#07080a');
    c.fillStyle = g;
    c.beginPath(); c.arc(cx, cy, R, 0, Math.PI * 2); c.fill();
    c.strokeStyle = 'rgba(255,255,255,0.18)';
    c.lineWidth = 2.5;
    c.beginPath(); c.arc(cx, cy, R - 1.5, 0, Math.PI * 2); c.stroke();

    for (const z of o.zones || []) {
      c.strokeStyle = z.color;
      c.lineWidth = 6;
      c.beginPath(); c.arc(cx, cy, R - 10, ang(z.from), ang(z.to)); c.stroke();
    }

    c.textAlign = 'center';
    c.textBaseline = 'middle';
    c.lineCap = 'butt';
    const steps = Math.round((o.max - o.min) / o.minor);
    for (let i = 0; i <= steps; i++) {
      const val = o.min + i * o.minor;
      const major = Math.abs(val / o.major - Math.round(val / o.major)) < 1e-6;
      const a = ang(val), r0 = R - 17, r1 = R - (major ? 42 : 29);
      c.strokeStyle = major ? 'rgba(255,255,255,0.96)' : 'rgba(255,255,255,0.5)';
      c.lineWidth = major ? 4.2 : 2.2;
      c.beginPath();
      c.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0);
      c.lineTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1);
      c.stroke();
      if (major) {
        c.fillStyle = 'rgba(255,255,255,0.92)';
        c.font = `600 29px ${NUM}`;
        c.fillText(String(Math.round(val)), cx + Math.cos(a) * (R - 64), cy + Math.sin(a) * (R - 64));
      }
    }

    c.save();
    c.translate(cx, cy);
    c.rotate(ang(o.value));
    c.shadowColor = 'rgba(255,165,45,0.95)';
    c.shadowBlur = 14;
    c.fillStyle = AMBER;
    c.beginPath();
    c.moveTo(-24, -5.5); c.lineTo(R - 24, -1.7); c.lineTo(R - 24, 1.7); c.lineTo(-24, 5.5);
    c.closePath(); c.fill();
    c.restore();

    c.fillStyle = '#0b0d10';
    c.beginPath(); c.arc(cx, cy, 26, 0, Math.PI * 2); c.fill();
    c.strokeStyle = 'rgba(255,255,255,0.24)';
    c.lineWidth = 2;
    c.stroke();

    c.textBaseline = 'alphabetic';
    c.fillStyle = '#ffffff';
    c.font = `600 46px ${NUM}`;
    c.fillText(o.text, cx, cy + R * 0.74);
    c.direction = 'rtl';
    c.fillStyle = 'rgba(255,255,255,0.66)';
    c.font = `500 19px ${TXT}`;
    c.fillText(o.unit, cx, cy + R * 0.74 + 23);
    c.direction = 'ltr';
  }
}
