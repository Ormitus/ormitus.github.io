// Where the sun is, and how much of the moon is lit, from the clock and the place.
// Low-precision formulas (good to about a degree), which is plenty for lighting a scene.

const RAD = Math.PI / 180;
const J2000 = Date.UTC(2000, 0, 1, 12);

// sine of the sun's elevation above the horizon: 1 overhead, 0 on the horizon, negative at night
export function sunElevationSin(date, lat, lon) {
  const d = (date.getTime() - J2000) / 86400000;
  const g = (357.529 + 0.98560028 * d) * RAD;
  const q = 280.459 + 0.98564736 * d;
  const L = (q + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * RAD;
  const e = (23.439 - 0.00000036 * d) * RAD;
  const ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L));
  const dec = Math.asin(Math.sin(e) * Math.sin(L));
  const gmst = (18.697374558 + 24.06570982441908 * d) * 15;      // degrees
  const ha = (gmst + lon) * RAD - ra;
  return Math.sin(lat * RAD) * Math.sin(dec) + Math.cos(lat * RAD) * Math.cos(dec) * Math.cos(ha);
}

// 0 new moon, 0.5 full moon, back to 1 at the next new moon
export function moonPhase(date) {
  const synodic = 29.530588853;
  const ref = Date.UTC(2000, 0, 6, 18, 14);
  const p = ((date.getTime() - ref) / 86400000 / synodic) % 1;
  return p < 0 ? p + 1 : p;
}
