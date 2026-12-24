// The world outside the glass: sky, clouds, terrain, road, traffic, rain and snow in the air.
// Rendered at reduced resolution into a texture; the glass pass refracts and blurs it.

export const WORLD_FRAG = /* glsl */ `#version 300 es
precision highp float;
in vec2 vUv;
out vec4 outColor;

uniform sampler2D uNoise;
uniform vec4  uRect;        // plate-uv rect this target covers (x0,y0,x1,y1), y down
uniform vec2  uVP;          // vanishing point in plate uv
uniform float uFocal;       // focal length, plate-height units
uniform float uAspect;      // plate width / height
uniform float uTime;
uniform float uTravel;      // metres driven
uniform vec3  uSunDir;      // camera space: x right, y up, z forward
uniform vec3  uMoonDir;
uniform float uMoonPhase;   // 0 new .. 0.5 full .. 1 new
uniform float uCloud;       // cover 0..1
uniform float uStorm;       // 0..1 how dark and heavy the cloud base is
uniform float uFog;         // 0..1
uniform float uRain;        // 0..1
uniform float uSnow;        // 0..1
uniform float uWet;         // 0..1 road wetness
uniform float uSnowCover;   // 0..1
uniform float uFlash;       // lightning 0..1
uniform vec2  uFlashPos;
uniform float uWind;        // 0..1
uniform float uLights;      // 0..1 headlights and traffic lights on
uniform float uDefocus;     // 0..1 bokeh size
uniform float uExposure;
uniform float uSpeed;       // m/s, for motion blur of the road
uniform vec4  uCarA;        // oncoming car: z, on(0..1), seed, unused
uniform vec4  uCarB;
uniform vec4  uCarAhead;    // z, on, x offset, brake

const float PI = 3.14159265;
const float CAM_H = 1.22;
const float LANE = 3.6;
const float LANE_X = 0.38;          // centre of our lane relative to the camera
const float FAR = 9000.0;

// ---------- noise ----------
float hash11(float p){ p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
float hash21(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * 0.1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
vec2  hash22(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.xx + p3.yz) * p3.zy); }

float vnoise(vec2 x){
  vec2 p = floor(x), f = fract(x);
  f = f * f * (3.0 - 2.0 * f);
  return textureLod(uNoise, (p + f + 0.5) / 256.0, 0.0).r;
}
float fbm(vec2 p){
  float a = 0.5, s = 0.0;
  for (int i = 0; i < 5; i++){ s += a * vnoise(p); p = p * 2.03 + vec2(17.3, 9.1); a *= 0.5; }
  return s;
}
float fbm3(vec2 p){
  float a = 0.5, s = 0.0;
  for (int i = 0; i < 3; i++){ s += a * vnoise(p); p = p * 2.07 + vec2(11.7, 5.3); a *= 0.5; }
  return s;
}

// ---------- light ----------
struct Light { vec3 sunCol; vec3 skyAmb; float day; float night; float twi; vec3 fogCol; };
Light gL;

vec3 skyGradient(vec3 rd){
  float se = uSunDir.y;
  float day = smoothstep(-0.10, 0.22, se);
  float night = 1.0 - smoothstep(-0.30, -0.04, se);
  float twi = exp(-pow((se - 0.01) / 0.17, 2.0));
  float h = clamp(rd.y, 0.0, 1.0);
  float hz = pow(1.0 - h, 5.0);                    // weight toward the horizon

  vec3 zenDay = vec3(0.200, 0.330, 0.750);
  vec3 horDay = vec3(0.850, 1.180, 1.400);
  vec3 zenTwi = vec3(0.110, 0.150, 0.360);
  vec3 horTwi = vec3(1.500, 0.640, 0.220);
  vec3 zenNgt = vec3(0.0100, 0.0170, 0.0340);
  vec3 horNgt = vec3(0.0200, 0.0290, 0.0460);

  vec3 zen = mix(zenNgt, zenDay, day);
  vec3 hor = mix(horNgt, horDay, day);
  // twilight: warm toward the sun's azimuth, cool away from it
  vec2 sa = normalize(uSunDir.xz + 1e-4), ra = normalize(rd.xz + 1e-4);
  float toward = 0.5 + 0.5 * dot(sa, ra);
  vec3 horT = mix(vec3(0.380, 0.360, 0.520), horTwi, pow(toward, 2.0));
  zen = mix(zen, zenTwi, twi * 0.85);
  hor = mix(hor, horT, twi * (0.55 + 0.45 * toward));

  vec3 col = mix(zen, hor, hz);

  // sun glow (forward scattering)
  float mu = max(dot(rd, uSunDir), 0.0);
  vec3 sunTint = mix(vec3(1.0, 0.42, 0.14), vec3(1.0, 0.93, 0.80), smoothstep(-0.02, 0.35, se));
  float vis = smoothstep(-0.12, 0.02, se);
  col += sunTint * (pow(mu, 8.0) * 0.10 + pow(mu, 80.0) * 0.30 + pow(mu, 900.0) * 1.4) * vis;
  return col;
}

void setupLight(){
  float se = uSunDir.y;
  gL.day = smoothstep(-0.10, 0.22, se);
  gL.night = 1.0 - smoothstep(-0.30, -0.04, se);
  gL.twi = exp(-pow((se - 0.01) / 0.17, 2.0));
  vec3 warm = mix(vec3(1.0, 0.36, 0.10), vec3(1.0, 0.94, 0.84), smoothstep(0.0, 0.40, se));
  float direct = smoothstep(-0.04, 0.12, se);
  float cloudBlock = smoothstep(0.35, 0.95, uCloud);
  gL.sunCol = warm * direct * 3.1 * (1.0 - cloudBlock * 0.96) * (1.0 - uFog * 0.85);
  // moonlight, very weak and blue
  gL.sunCol += vec3(0.50, 0.62, 0.90) * 0.018 * gL.night * smoothstep(0.0, 0.2, uMoonDir.y) * (1.0 - cloudBlock * 0.8);
  vec3 skyUp = skyGradient(normalize(vec3(0.0, 0.75, 0.6)));
  vec3 overcast = mix(vec3(0.014, 0.026, 0.056), vec3(1.62, 1.68, 1.80), gL.day) * (1.0 - 0.62 * uStorm);
  overcast += vec3(0.50, 0.30, 0.22) * gL.twi * 0.20;
  gL.skyAmb = mix(mix(skyUp, vec3(dot(skyUp, vec3(0.3333))), 0.38) * 0.92 + 0.10 * gL.day, overcast, cloudBlock);
  vec3 hz = skyGradient(normalize(vec3(0.0, 0.03, 1.0)));
  gL.fogCol = mix(hz, overcast * 1.10, max(cloudBlock, uFog));
}

// ---------- clouds ----------
// A real volume between two altitudes, marched front to back. Density is a 3D noise
// shaped by height (flat bases, rounded tops) and lit by one extra sample toward the sun.
float noise3(vec3 x){
  vec3 p = floor(x), f = fract(x);
  f = f * f * (3.0 - 2.0 * f);
  vec2 uv = p.xy + vec2(37.0, 17.0) * p.z + f.xy;
  vec2 rg = textureLod(uNoise, (uv + 0.5) / 256.0, 0.0).rg;
  return mix(rg.x, rg.y, f.z);
}
float cloudBase(){ return mix(1500.0, 700.0, uStorm); }
float cloudThick(){ return mix(1500.0, 2600.0, smoothstep(0.6, 1.0, uCloud) * (0.4 + 0.6 * uStorm)); }
float cloudThreshold(){ return 0.540 + (0.5 - uCloud) * 0.50; }
float cloudShape(vec3 p, float lod){
  vec3 q = p.xzy * 0.00040 + vec3(uTime * 0.0030 * (0.4 + uWind), uTime * 0.0080, 0.0);
  float s = noise3(q) * 0.47 + noise3(q * 2.03 + 7.1) * 0.25;
  s += mix(0.5, noise3(q * 4.1 + 13.7), lod) * 0.17;
  s += mix(0.5, noise3(q * 8.3 + 3.3), lod * lod) * 0.11;
  return s;
}
float cloudDensity(vec3 p, float lod){
  float hRel = (p.y - cloudBase()) / cloudThick();
  float prof = smoothstep(0.0, 0.10, hRel) * (1.0 - smoothstep(0.25, 1.0, hRel));
  return clamp((cloudShape(p, lod) - cloudThreshold() - (1.0 - prof) * 0.20) * 15.0, 0.0, 1.0);
}
float cloudField(vec2 xz){       // a 2D slice, for the shadows on the ground
  return cloudShape(vec3(xz.x, cloudBase() + cloudThick() * 0.2, xz.y), 0.0);
}
vec4 clouds(vec3 ro, vec3 rd, vec3 skyCol){
  if (rd.y < 0.006 || uCloud < 0.01) return vec4(0.0);
  float h0 = cloudBase(), thick = cloudThick();
  float t0 = (h0 - ro.y) / rd.y;
  float t1 = min((h0 + thick - ro.y) / rd.y, t0 + 15000.0);
  const int N = 34;
  float dt = (t1 - t0) / float(N);
  float lod = smoothstep(460.0, 120.0, dt);        // long steps cannot resolve the fine octaves
  float jit = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
  float t = t0 + dt * jit;
  float trans = 1.0;
  vec3 acc = vec3(0.0);
  vec3 sunL = uSunDir.y > -0.05 ? uSunDir : uMoonDir;
  vec3 ls = normalize(sunL + vec3(0.0, 0.25, 0.0)) * 320.0;
  vec3 ambCol = mix(gL.skyAmb, vec3(dot(gL.skyAmb, vec3(0.3333))), 0.55);
  vec3 topCol = gL.sunCol * 0.80 + ambCol * 0.95;
  vec3 baseCol = ambCol * mix(0.60, 0.20, uStorm) * mix(1.0, 0.72, smoothstep(0.6, 1.0, uCloud));
  vec3 under = vec3(1.0, 0.40, 0.16) * gL.twi * 1.1 * (1.0 - smoothstep(0.75, 1.0, uCloud));
  float mu = max(dot(rd, uSunDir), 0.0);
  float silver = pow(mu, 10.0) * 1.2 * smoothstep(-0.05, 0.1, uSunDir.y);
  for (int i = 0; i < N; i++){
    vec3 p = ro + rd * t;
    float d = cloudDensity(p, lod);
    if (d > 0.004){
      float hRel = (p.y - h0) / thick;
      float ds = cloudDensity(p + ls, 0.0);
      float shade = exp(-ds * 2.4) * (0.55 + 0.45 * smoothstep(0.0, 0.5, hRel));
      vec3 c = baseCol + topCol * shade;
      c += gL.sunCol * silver * shade * (1.0 - d);
      c += under * (1.0 - smoothstep(0.0, 0.5, hRel)) * (0.4 + 0.6 * shade);
      float fl = uFlash * exp(-length(p.xz * 0.00012 - uFlashPos) * 2.4);
      c += vec3(0.75, 0.82, 1.0) * fl * 2.6;
      float a = 1.0 - exp(-d * dt * 0.0042);
      acc += c * a * trans;
      trans *= 1.0 - a;
      if (trans < 0.02) break;
    }
    t += dt;
  }
  float alpha = 1.0 - trans;
  float fade = exp(-t0 / mix(42000.0, 9000.0, max(uFog, uRain * 0.6)));
  vec3 col = mix(skyCol * alpha, acc, fade);
  return vec4(col, alpha);
}

// thin high cloud, streaky
float cirrus(vec3 rd){
  if (rd.y < 0.01) return 0.0;
  vec2 p = rd.xz / rd.y * 2.2 + vec2(uTime * 0.0016, 0.0);
  float n = fbm(p * vec2(0.55, 1.9) + fbm3(p * 0.8) * 1.3);
  return smoothstep(0.56, 0.90, n) * smoothstep(0.0, 0.12, rd.y) * 0.40;
}

// ---------- terrain ----------
float terrainH(vec2 xz){
  // the road runs along z; the land is flat near it and rolls gently further out
  float ax = abs(xz.x - 0.4);
  float bank = smoothstep(7.0, 46.0, ax);
  float z = xz.y + uTravel;
  float lodFade = 1.0 - 0.75 * smoothstep(900.0, 3200.0, xz.y);
  float roll = vnoise(vec2(xz.x * 0.0050 + 31.0, z * 0.0034)) * 15.0
             + vnoise(vec2(xz.x * 0.019, z * 0.015)) * 3.2 * lodFade;
  float side = xz.x > 0.0 ? vnoise(vec2(3.0, z * 0.0021)) : 0.55 * vnoise(vec2(17.0, z * 0.0016));
  float h = bank * (roll * (0.15 + 1.10 * side) + ax * 0.010 - 2.2);
  float far = smoothstep(350.0, 2600.0, xz.y);
  h += far * vnoise(vec2(xz.x * 0.0012 + 4.0, z * 0.0010)) * 95.0 * smoothstep(30.0, 700.0, ax + 60.0);
  return h;
}

float marchTerrain(vec3 ro, vec3 rd){
  // Distances grow by a fixed ratio, so near ground gets fine steps and far ground coarse ones.
  float t = 5.0, lastT = 5.0;
  for (int i = 0; i < 76; i++){
    vec3 p = ro + rd * t;
    if (p.y > 260.0) break;
    if (p.y - terrainH(p.xz) < 0.0){
      float a = lastT, b = t;
      for (int k = 0; k < 6; k++){
        float m = 0.5 * (a + b);
        vec3 q = ro + rd * m;
        if (q.y - terrainH(q.xz) < 0.0) b = m; else a = m;
      }
      return 0.5 * (a + b);
    }
    lastT = t;
    t = t * 1.098 + 0.25;
    if (t > 7000.0) break;
  }
  return -1.0;
}

// far ridges drawn as silhouettes
float ridge(float az, float seed, float amp){
  return (vnoise(vec2(az * 3.1 + seed, seed)) * 0.6 + vnoise(vec2(az * 9.7 + seed * 2.0, 1.7)) * 0.28 + vnoise(vec2(az * 31.0, seed)) * 0.07) * amp;
}

// ---------- road ----------
struct Road { vec3 albedo; float paint; float gloss; float isRoad; };

Road roadSurface(vec2 xz, float t, float pixW){
  Road r;
  float x = xz.x - LANE_X;                       // 0 at the centre of our lane
  float z = xz.y + uTravel;
  float halfW = LANE + 0.55;                     // carriageway half width incl. paved shoulder
  float cx = x + LANE * 0.5;                     // 0 at the centre line
  float edge = abs(cx) - halfW;
  r.isRoad = 1.0 - smoothstep(-0.05, 0.25 + pixW, edge);

  // motion blur: stretch texture lookups along z near the camera
  float blurZ = clamp(uSpeed * 0.012 / max(t * 0.03, 0.2), 0.0, 1.0);
  vec2 tp = vec2(cx, z * mix(1.0, 0.10, blurZ));
  float grain = vnoise(tp * vec2(42.0, 42.0));
  float patches = fbm3(vec2(cx * 0.9, z * 0.06));
  float coarse = vnoise(tp * vec2(7.0, 5.0));
  vec3 asphalt = vec3(0.305, 0.286, 0.262) * (0.80 + 0.30 * grain) * (0.86 + 0.28 * patches) * (0.93 + 0.14 * coarse);
  // wheel paths: slightly polished and darker
  float wp = exp(-pow((abs(x) - 0.82) / 0.30, 2.0)) + exp(-pow((abs(x + LANE) - 0.82) / 0.30, 2.0));
  asphalt *= 1.0 - 0.10 * wp;
  // tar seams and cracks
  float seam = smoothstep(0.035 + pixW, 0.0, abs(cx + 0.02 * sin(z * 0.11))) * 0.0;
  float crack = smoothstep(0.86, 0.90, vnoise(vec2(cx * 3.0 + 9.0, z * 0.35))) * smoothstep(0.5, 0.2, blurZ);
  asphalt *= 1.0 - 0.22 * crack;

  // paint
  float lw = 0.075 + pixW * 0.6;
  float aa = 0.02 + pixW;
  float dashP = fract(z / 12.0);
  float dashSoft = 0.01 + blurZ * 0.05 + pixW * 0.02;
  float dash = smoothstep(0.0, dashSoft, dashP) * smoothstep(0.34 + dashSoft, 0.34, dashP);
  float centre = smoothstep(lw + aa, lw - aa * 0.2, abs(cx)) * dash;
  float edgeL = smoothstep(lw + aa, lw - aa * 0.2, abs(abs(cx) - LANE + 0.02));
  float wear = 0.72 + 0.28 * vnoise(vec2(cx * 14.0, z * 0.7));
  r.paint = max(centre, edgeL) * wear * r.isRoad;
  r.albedo = mix(asphalt, vec3(0.86, 0.83, 0.76), r.paint);
  r.gloss = 1.0 - 0.5 * grain;
  return r;
}

// one point light seen through defocused optics: a soft disc plus glare
vec3 bokeh(vec2 p, vec2 lp, float radius, vec3 col, float power){
  vec2 d = p - lp; d.x *= uAspect;                 // plate-height units
  float r = length(d);
  float disc = smoothstep(radius, radius * 0.72, r) / max(radius * radius * 900.0, 1.0);
  float core = exp(-r * r / (radius * radius * 0.08 + 2e-6));
  float glare = 0.00002 / (r * r + 0.00002) * exp(-r * 34.0);
  float halo = exp(-r * 30.0) * (0.014 + 0.07 * uFog + 0.02 * uRain);
  float streak = exp(-abs(d.y) * 900.0) * exp(-abs(d.x) * 42.0) * 0.10;
  return col * power * (disc * 1.3 + core * mix(1.0, 0.25, uDefocus) + glare * 0.30 + halo + streak);
}

vec2 project(vec3 w){            // world (camera space) -> plate uv
  return vec2(uVP.x + (w.x / w.z) * uFocal / uAspect, uVP.y - ((w.y - CAM_H) / w.z) * uFocal);
}

// ---------- precipitation in the air ----------
float rainVeil(vec2 p, float scale, float speed, float slant, float seed){
  vec2 uv = p; uv.x += uv.y * slant;
  uv *= vec2(scale * uAspect, scale * 0.055);
  uv.y -= uTime * speed;
  vec2 id = floor(uv), f = fract(uv);
  float h = hash21(id + seed);
  float x = abs(f.x - 0.5 - (h - 0.5) * 0.7);
  float on = step(0.45, hash21(id * 1.7 + seed + 3.1));
  return smoothstep(0.045, 0.0, x) * smoothstep(0.0, 0.25, f.y) * smoothstep(1.0, 0.45, f.y) * on;
}

// flakes rushing past: polar grid around the direction of travel
float snowPolar(vec2 p, float rings, float speed, float seed){
  vec2 d = (p - uVP) * vec2(uAspect, 1.0);
  d.y -= 0.02;
  float r = length(d);
  float a = atan(d.y, d.x);
  float lr = log(r + 1e-4) * rings - uTime * speed;
  vec2 g = vec2(a * (rings * 1.6), lr);
  g.x += sin(lr * 0.7 + seed) * 0.35;
  vec2 id = floor(g), f = fract(g) - 0.5;
  vec2 o = (hash22(id + seed) - 0.5) * 0.7;
  float size = (0.10 + 0.22 * hash21(id + seed * 3.0)) * mix(0.75, 1.5, smoothstep(0.02, 0.5, r));
  float dd = length((f - o) * vec2(1.0, 1.0 + 1.6 * smoothstep(0.1, 0.5, r)));
  float on = step(0.35, hash21(id * 2.3 + seed));
  return smoothstep(size, size * 0.25, dd) * on * smoothstep(0.004, 0.05, r);
}
float snowFall(vec2 p, float scale, float seed){
  vec2 uv = p * vec2(uAspect, 1.0) * scale;
  uv.y -= uTime * (0.55 + 0.25 * seed) * scale * 0.10;
  uv.x += uTime * (0.10 + uWind * 0.5) * scale * 0.10 + sin(uv.y * 0.9 + seed * 5.0) * 0.25;
  vec2 id = floor(uv), f = fract(uv) - 0.5;
  vec2 o = (hash22(id + seed * 7.0) - 0.5) * 0.7;
  float size = 0.05 + 0.10 * hash21(id + seed);
  return smoothstep(size, size * 0.2, length(f - o));
}

vec3 aces(vec3 x){
  x *= 0.62;
  return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}

void main(){
  vec2 p = mix(uRect.xy, uRect.zw, vec2(vUv.x, 1.0 - vUv.y));
  vec3 ro = vec3(0.0, CAM_H, 0.0);
  vec3 rd = normalize(vec3((p.x - uVP.x) * uAspect / uFocal, -(p.y - uVP.y) / uFocal, 1.0));
  float pix = (uRect.w - uRect.y) / float(textureSize(uNoise, 0).x) * 0.0;   // unused
  float pixAng = (uRect.w - uRect.y) / uFocal / 700.0;                       // angle of one output pixel, roughly

  setupLight();
  float cloudBlock = smoothstep(0.35, 0.95, uCloud);

  // ----- sky -----
  vec3 skyRd = normalize(vec3(rd.x, max(rd.y, 0.0005), rd.z));
  vec3 sky = skyGradient(skyRd);
  // overcast lid: the open sky is replaced by a grey ceiling
  vec3 lid = gL.skyAmb * mix(1.50, 0.74, pow(1.0 - skyRd.y, 3.0));
  float mu = max(dot(skyRd, uSunDir), 0.0);

  // stars and moon
  if (gL.night > 0.01){
    vec2 sp = skyRd.xy / (skyRd.z + 0.6) * 260.0;
    vec2 id = floor(sp), f = fract(sp) - 0.5;
    vec2 o = (hash22(id) - 0.5) * 0.8;
    float s = hash21(id + 4.0);
    float star = smoothstep(0.055, 0.0, length(f - o)) * step(0.84, s) * (0.25 + 0.75 * pow(hash21(id + 9.0), 3.0));
    star *= 0.75 + 0.25 * sin(uTime * (2.0 + s * 5.0) + s * 40.0);
    sky += vec3(0.80, 0.86, 1.0) * star * 0.55 * gL.night * smoothstep(0.02, 0.18, skyRd.y);
  }
  {
    float md = dot(skyRd, uMoonDir);
    float ang = acos(clamp(md, -1.0, 1.0));
    float R = 0.0105;
    if (ang < R * 6.0 && uMoonDir.y > -0.05){
      vec3 right = normalize(cross(uMoonDir, vec3(0.0, 1.0, 0.0)));
      vec3 up = cross(right, uMoonDir);
      vec2 q = vec2(dot(skyRd, right), dot(skyRd, up)) / R;
      float disc = smoothstep(1.0, 0.94, length(q));
      float zz = sqrt(max(1.0 - dot(q, q), 0.0));
      float phase = uMoonPhase * 2.0 * PI;
      vec3 sunFromMoon = vec3(sin(phase), 0.0, -cos(phase));
      float lit = smoothstep(-0.05, 0.12, dot(vec3(q, zz), sunFromMoon));
      float maria = 0.82 + 0.18 * vnoise(q * 3.0 + 5.0);
      vec3 mc = vec3(0.95, 0.93, 0.86) * maria * (lit * 0.95 + 0.012);
      sky = mix(sky, mc * 1.3, disc * smoothstep(-0.03, 0.03, uMoonDir.y) * smoothstep(0.15, 0.7, gL.night));
    }
    sky += vec3(0.55, 0.65, 0.90) * exp(-ang * 26.0) * 0.045 * gL.night * smoothstep(-0.05, 0.05, uMoonDir.y);
  }

  // sun disc
  float sunDisc = smoothstep(0.99993, 0.99998, dot(skyRd, uSunDir)) * smoothstep(-0.02, 0.01, uSunDir.y);
  vec3 sunTint = mix(vec3(1.0, 0.50, 0.20), vec3(1.0, 0.96, 0.88), smoothstep(0.0, 0.3, uSunDir.y));
  sky += sunTint * sunDisc * 22.0;

  float ci = cirrus(skyRd) * (0.25 + 0.75 * uCloud) * (1.0 - cloudBlock);
  sky = mix(sky, gL.skyAmb * 0.75 + gL.sunCol * 0.24 + vec3(1.0, 0.5, 0.25) * gL.twi * 0.25, ci);

  // soft bright patch where the sun sits behind an overcast lid
  vec3 lidGlow = sunTint * (pow(mu, 12.0) * 0.55 + pow(mu, 90.0) * 1.2) * smoothstep(-0.05, 0.1, uSunDir.y) * (1.0 - uStorm) * (1.0 - 0.7 * uFog);
  float lidTex = fbm(skyRd.xz / (skyRd.y + 0.12) * 0.9 + vec2(uTime * 0.004, 0.0));
  float lidTex2 = fbm(skyRd.xz / (skyRd.y + 0.10) * 2.6 + vec2(-uTime * 0.006, 4.0));
  lid *= mix(0.80 + 0.40 * lidTex, 0.42 + 1.20 * lidTex * lidTex2 * 1.9, uStorm);
  lid *= 0.93 + 0.14 * lidTex2;
  lid += lidGlow * gL.day;
  lid += vec3(0.75, 0.82, 1.0) * uFlash * (0.25 + 1.6 * exp(-length(skyRd.xy - uFlashPos) * 3.0));

  vec4 cl = clouds(ro, skyRd, sky);
  vec3 col = sky * (1.0 - cl.a) + cl.rgb;
  float lidK = smoothstep(0.80, 0.98, uCloud);
  col = mix(col, lid, lidK);

  // ----- far ridges -----
  float az = atan(rd.x, rd.z);
  float el = rd.y / length(rd.xz);
  float depthFog = 0.0;
  vec3 hazeCol = gL.fogCol;
  float fogK = mix(0.000045, 0.0125, pow(uFog, 1.7)) + uRain * 0.00045 + uSnow * 0.0011;
  for (int i = 0; i < 2; i++){
    float fi = float(i);
    float dist = mix(26000.0, 9000.0, fi);
    float hgt = ridge(az, 3.0 + fi * 7.0, mix(0.060, 0.045, fi)) - 0.006;
    float m = smoothstep(hgt + pixAng * 2.0, hgt - pixAng * 2.0, el);
    if (m > 0.0){
      vec3 rc = mix(vec3(0.13, 0.12, 0.10), vec3(0.20, 0.18, 0.13), fi) * (gL.skyAmb * 0.9 + gL.sunCol * 0.35);
      rc = mix(rc, vec3(0.85) * (gL.skyAmb + gL.sunCol * 0.3), uSnowCover * 0.8);
      float f = 1.0 - exp(-dist * fogK * 1.0 - dist * 0.00005);
      rc = mix(rc, hazeCol, clamp(f, 0.0, 1.0));
      col = mix(col, rc, m);
    }
  }

  // ----- terrain and road -----
  float tHit = -1.0;
  if (rd.y < 0.085) tHit = marchTerrain(ro, rd);
  if (tHit > 0.0){
    vec3 P = ro + rd * tHit;
    float eps = 0.05 + tHit * 0.004;
    float hC = terrainH(P.xz);
    vec3 n = normalize(vec3(hC - terrainH(P.xz + vec2(eps, 0.0)), eps, hC - terrainH(P.xz + vec2(0.0, eps))));
    float pixW = tHit * pixAng * 1.4;
    Road rs = roadSurface(P.xz, tHit, pixW);

    // land cover
    float z = P.z + uTravel;
    float nA = fbm(vec2(P.x * 0.19, z * 0.19));
    float nB = vnoise(vec2(P.x * 2.1, z * 2.1));
    float nC = vnoise(vec2(P.x * 0.031 + 8.0, z * 0.027));
    vec3 dry = mix(vec3(0.265, 0.215, 0.125), vec3(0.380, 0.320, 0.195), nA);
    dry = mix(dry, vec3(0.300, 0.290, 0.160), smoothstep(0.45, 0.75, nC) * 0.6);
    float clump = vnoise(vec2(P.x * 0.42 + 3.0, z * 0.42));
    float bush = smoothstep(0.60, 0.72, clump * 0.72 + nB * 0.28) * smoothstep(0.30, 0.55, nC + 0.25);
    vec3 scrub = mix(vec3(0.085, 0.105, 0.050), vec3(0.150, 0.150, 0.075), nB);
    vec3 land = mix(dry * (0.84 + 0.32 * nB), scrub, bush * 0.85);
    float gravel = smoothstep(2.4, 0.3, abs(abs(P.x - LANE_X + LANE * 0.5) - (LANE + 1.6)));
    land = mix(land, vec3(0.330, 0.295, 0.250) * (0.82 + 0.36 * nB), gravel * 0.85);
    land = mix(land, land * vec3(0.72, 0.95, 0.62), uWet * 0.35);

    vec3 albedo = mix(land, rs.albedo, rs.isRoad);
    vec3 N = normalize(mix(n, vec3(0.0, 1.0, 0.0), rs.isRoad));

    // snow cover: land first, then the road except the wheel tracks
    float sx = P.x - LANE_X;
    float tracks = exp(-pow((abs(sx) - 0.82) / 0.34, 2.0)) + exp(-pow((abs(sx + LANE) - 0.82) / 0.34, 2.0));
    float snowLand = smoothstep(0.15, 0.55, uSnowCover + nA * 0.35 - 0.15);
    float snowRoad = smoothstep(0.35, 0.95, uSnowCover + nA * 0.2) * (1.0 - 0.82 * clamp(tracks, 0.0, 1.0));
    float snowK = mix(snowLand, snowRoad, rs.isRoad);
    vec3 snowCol = vec3(0.86, 0.88, 0.92) * (0.92 + 0.08 * nB);
    albedo = mix(albedo, snowCol, snowK);

    // wet: darker, and it mirrors the sky
    float wet = uWet * (1.0 - snowK);
    albedo *= mix(1.0, 0.50, wet * rs.isRoad) * mix(1.0, 0.78, wet * (1.0 - rs.isRoad));

    float ndl = max(dot(N, uSunDir.y > -0.05 ? uSunDir : uMoonDir), 0.0);
    // cloud shadows drifting over the land
    float shadow = 1.0;
    if (uCloud > 0.05 && uCloud < 0.9){
      vec3 sd = uSunDir;
      vec2 cp = P.xz + sd.xz / max(sd.y, 0.08) * 1500.0;
      shadow = 1.0 - smoothstep(0.0, 0.09, cloudField(cp) - cloudThreshold() - 0.05) * 0.72;
    }
    vec3 lit = albedo * (gL.sunCol * ndl * shadow + gL.skyAmb * (0.62 + 0.38 * N.y));

    // headlights
    float hl = 0.0;
    if (uLights > 0.01){
      float lat = (P.x - 0.2) / (tHit * 0.42 + 1.2);
      float beam = exp(-lat * lat) * smoothstep(95.0, 16.0, tHit) / (1.0 + pow(tHit / 26.0, 2.0));
      hl = beam * uLights;
      vec3 hc = vec3(0.92, 0.95, 1.0) * mix(1.25, 0.55, wet * rs.isRoad);
      lit += albedo * hc * hl * (1.0 + rs.paint * 2.6);
      // lightning lights the ground too
    }
    lit += albedo * vec3(0.75, 0.82, 1.0) * uFlash * 1.8;

    // wet road reflection of the sky ahead (grazing mirror)
    if (wet > 0.01){
      vec3 rr = reflect(rd, normalize(vec3((vnoise(P.xz * 3.0 + vec2(0.0, uTravel * 3.0)) - 0.5) * 0.05, 1.0, (vnoise(P.xz * 2.0 + 7.0) - 0.5) * 0.10)));
      rr.y = abs(rr.y);
      vec3 refl = mix(skyGradient(normalize(rr)), lid, lidK);
      refl = mix(refl, gL.skyAmb, cloudBlock * 0.5);
      float fres = pow(1.0 - max(dot(-rd, vec3(0.0, 1.0, 0.0)), 0.0), 4.0);
      float puddle = smoothstep(0.35, 0.75, vnoise(vec2(P.x * 0.8, z * 0.25)) + wet * 0.35);
      lit = mix(lit, refl, fres * wet * mix(0.25, 0.85, puddle) * mix(0.25, 1.0, rs.isRoad));
    }

    // fog and haze
    float f = 1.0 - exp(-tHit * fogK - tHit * 0.00006);
    vec3 fc = hazeCol + gL.sunCol * 0.10 * pow(mu, 8.0);
    // headlight glow scattered in the fog close to the car
    fc += vec3(0.92, 0.95, 1.0) * uLights * (uFog * 0.16 + uRain * 0.03 + uSnow * 0.08) * exp(-tHit / 38.0) * mix(1.0, 0.25, gL.day);
    col = mix(lit, fc, clamp(f, 0.0, 1.0));
  } else if (rd.y <= 0.0){
    // beyond the marched range: flat far plain, already deep in the haze
    vec3 farLand = vec3(0.27, 0.23, 0.14) * (gL.sunCol * max(uSunDir.y, 0.0) + gL.skyAmb);
    farLand = mix(farLand, vec3(0.85) * gL.skyAmb, uSnowCover * 0.8);
    float tf = CAM_H / max(-rd.y, 1e-4);
    col = mix(farLand, gL.fogCol, clamp(1.0 - exp(-min(tf, 30000.0) * (fogK + 0.00006)), 0.0, 1.0));
  }

  // fog also eats the lower sky
  {
    float h = max(rd.y, 0.0);
    float f = uFog * exp(-h * mix(26.0, 2.2, uFog)) ;
    f = max(f, (uRain * 0.40 + uSnow * 0.55) * exp(-h * 11.0));
    col = mix(col, gL.fogCol * 1.02 + gL.sunCol * 0.12 * pow(mu, 6.0), clamp(f, 0.0, 1.0));
  }

  // ----- delineator posts with reflectors -----
  {
    float spacing = 50.0;
    for (int side = 0; side < 2; side++){
      float px = side == 0 ? (LANE_X + LANE * 0.5 + 1.4) : (LANE_X - LANE * 1.5 - 1.4);
      float tx = px / rd.x;                         // ray parameter where it crosses the post plane
      if (tx > 4.0 && tx < 900.0){
        float zHit = rd.z * tx;
        float zw = zHit + uTravel;
        float k = floor(zw / spacing + 0.5);
        float dz = abs(zw - k * spacing);
        float y = CAM_H + rd.y * tx;
        float halfT = 0.06 + tx * pixAng * 0.8;
        float body = smoothstep(halfT, halfT * 0.4, dz) * step(0.0, y) * smoothstep(1.02, 0.98, y);
        float fz = 1.0 - exp(-tx * fogK);
        vec3 pc = vec3(0.80, 0.80, 0.78) * (gL.skyAmb * 0.9 + gL.sunCol * 0.5);
        float refl = smoothstep(0.10, 0.04, abs(y - 0.86)) * smoothstep(halfT, 0.0, dz);
        vec3 rc = (side == 0 ? vec3(1.0, 0.92, 0.80) : vec3(1.0, 0.55, 0.12)) * uLights * 9.0 * smoothstep(260.0, 20.0, tx);
        pc += vec3(0.92, 0.95, 1.0) * uLights * 3.0 / (1.0 + pow(tx / 28.0, 2.0));
        vec3 c = mix(pc, hazeCol, clamp(fz, 0.0, 1.0)) + rc * refl * (1.0 - fz * 0.8);
        if (tHit < 0.0 || tx < tHit) col = mix(col, c, body * min(1.0, 0.12 / (tx * pixAng + 0.02)));
      }
    }
  }

  // ----- traffic lights -----
  if (uLights > 0.01){
    float bok = 0.0012 + uDefocus * 0.014;
    for (int i = 0; i < 2; i++){
      vec4 car = i == 0 ? uCarA : uCarB;
      if (car.y > 0.01 && car.x > 6.0){
        float fz = exp(-car.x * fogK * 0.55);
        for (int s = 0; s < 2; s++){
          vec3 w = vec3(LANE_X - LANE + (s == 0 ? -0.72 : 0.72), 0.68, car.x);
          vec2 lp = project(w);
          float rad = bok + 0.09 * uFocal / car.x * 0.35;
          float pw = car.y * fz * uLights * (0.35 + 1.0 * smoothstep(400.0, 30.0, car.x));
          col += bokeh(p, lp, rad, vec3(1.0, 0.95, 0.86), pw);
          // streak on the wet road under the lamp
          vec2 d = p - lp; d.x *= uAspect;
          float dy = max(d.y, 0.0);
          float under = smoothstep(0.0, 0.004, d.y) * exp(-dy * mix(60.0, 20.0, uWet)) * exp(-abs(d.x) * 150.0 / (1.0 + dy * 9.0));
          float wob = 0.6 + 0.4 * vnoise(vec2(p.x * 160.0, p.y * 700.0 - uTime * 3.0));
          col += vec3(1.0, 0.93, 0.82) * under * wob * pw * (0.06 + 0.34 * uWet) * step(uVP.y, p.y);
        }
      }
    }
    if (uCarAhead.y > 0.01){
      float fz = exp(-uCarAhead.x * fogK * 0.55);
      for (int s = 0; s < 2; s++){
        vec3 w = vec3(LANE_X + uCarAhead.z + (s == 0 ? -0.70 : 0.70), 0.78, uCarAhead.x);
        vec2 lp = project(w);
        float rad = bok * 0.8 + 0.06 * uFocal / uCarAhead.x * 0.35;
        float pw = uCarAhead.y * fz * uLights * (0.20 + 0.5 * uCarAhead.w);
        col += bokeh(p, lp, rad, vec3(1.0, 0.06, 0.03), pw);
        vec2 d = p - lp; d.x *= uAspect;
        float dy = max(d.y, 0.0);
        float under = smoothstep(0.0, 0.004, d.y) * exp(-dy * mix(70.0, 20.0, uWet)) * exp(-abs(d.x) * 170.0 / (1.0 + dy * 9.0));
        col += vec3(1.0, 0.06, 0.03) * under * pw * (0.08 + 0.5 * uWet) * step(uVP.y, p.y);
      }
    }
  }

  // ----- rain and snow in the air -----
  if (uRain > 0.01){
    float slant = 0.10 + uWind * 0.45;
    float r1 = rainVeil(p, 150.0, 5.5, slant, 1.0);
    float r2 = rainVeil(p + 0.31, 260.0, 4.2, slant * 0.8, 5.0);
    float r3 = rainVeil(p + 0.57, 420.0, 3.4, slant * 0.6, 9.0);
    float beamBoost = uLights * exp(-pow((p.y - uVP.y - 0.045) / 0.07, 2.0)) * exp(-pow((p.x - uVP.x) / 0.5, 2.0));
    vec3 rc = gL.skyAmb * 0.9 + vec3(0.9, 0.95, 1.0) * beamBoost * 0.9 + vec3(0.02);
    col += rc * (r1 * 0.20 + r2 * 0.13 + r3 * 0.08) * uRain;
  }
  if (uSnow > 0.01){
    float s = snowPolar(p, 7.0, 1.7, 1.0) * 0.9 + snowPolar(p, 11.0, 1.3, 4.0) * 0.7 + snowPolar(p, 17.0, 1.0, 8.0) * 0.5;
    s += snowFall(p, 34.0, 0.3) * 0.5 + snowFall(p, 60.0, 0.7) * 0.35;
    float beamBoost = uLights * exp(-pow((p.y - uVP.y - 0.03) / 0.10, 2.0));
    vec3 sc = gL.skyAmb * 1.25 + gL.sunCol * 0.35 + vec3(0.9, 0.95, 1.0) * beamBoost * 2.2 + vec3(0.03);
    col = mix(col, sc, clamp(s * uSnow * 1.15, 0.0, 0.92));
  }

  col = aces(col * uExposure);
  col = pow(col, vec3(1.0 / 2.2));
  outColor = vec4(col, 1.0);
}
`;
