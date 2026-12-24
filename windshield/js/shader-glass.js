// The windshield and the cabin: water on the glass, wipers, mist, frost, the interior
// photo plate, the instrument cluster and the head-up display, then the camera finish.

export const GLASS_FRAG = /* glsl */ `#version 300 es
precision highp float;
in vec2 vUv;
out vec4 outColor;

uniform sampler2D uWorld;
uniform sampler2D uPlate;
uniform sampler2D uMasks;
uniform sampler2D uCluster;
uniform sampler2D uNoise;

uniform vec4  uCrop;        // plate rect on screen (x0,y0,x1,y1), y down
uniform vec4  uWorldRect;   // plate rect the world texture covers
uniform vec2  uRes;
uniform float uAspect;      // plate width / height
uniform float uTime;
uniform vec2  uHead;        // head offset: shifts the cabin against the world
uniform float uRain;
uniform float uGlassWet;    // 0..1, lags the rain
uniform vec3  uWiper;       // x time in cycle, y period, z sweep duration
uniform float uWiperOn;
uniform float uMist;
uniform float uFrost;
uniform float uSnow;
uniform vec3  uCabin;       // cabin light
uniform vec3  uAmbient;     // colour of the light coming through the glass
uniform float uNight;
uniform float uFlash;
uniform vec3  uSunUv;       // sun in plate uv, z = strength of the glare
uniform vec3  uSunCol;
uniform float uDefocus;
uniform float uClusterOn;
uniform vec4  uScreenRect;  // cluster screen bbox in plate uv
uniform vec4  uHudRect;
uniform float uHudOn;
uniform float uDashRefl;
uniform float uGrain;
uniform vec2  uShake;

const float PI = 3.14159265;

float hash11(float p){ p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
float hash21(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * 0.1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
vec2  hash22(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.xx + p3.yz) * p3.zy); }
vec3  hash32(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); p3 += dot(p3, p3.yxz + 33.33); return fract((p3.xxy + p3.yzz) * p3.zyx); }
float vnoise(vec2 x){
  vec2 p = floor(x), f = fract(x);
  f = f * f * (3.0 - 2.0 * f);
  return textureLod(uNoise, (p + f + 0.5) / 256.0, 0.0).r;
}

vec2 worldUv(vec2 q){
  vec2 w = (q - uWorldRect.xy) / (uWorldRect.zw - uWorldRect.xy);
  return vec2(w.x, 1.0 - w.y);
}

// ---------- wipers ----------
const vec2  PIVOT_A = vec2(0.215, 0.590);
const vec2  PIVOT_B = vec2(0.905, 0.590);
const float LEN_A = 0.432;
const float LEN_B = 0.405;
const float TH0 = 0.04;
const float TH1_A = 1.63;
const float TH1_B = 1.52;

float wiperAngle(float th1){
  float s = clamp(uWiper.x / max(uWiper.z, 1e-3), 0.0, 1.0);
  return mix(TH0, th1, 0.5 - 0.5 * cos(2.0 * PI * s));
}
// seconds since a blade last passed the normalised sweep position u (0..1)
float wipeAge(float u){
  float tu = uWiper.z * acos(clamp(1.0 - 2.0 * u, -1.0, 1.0)) / (2.0 * PI);
  float td = uWiper.z - tu;
  float t = uWiper.x;
  if (t >= td) return t - td;
  if (t >= tu) return t - tu;
  return t + (uWiper.y - td);
}
// x = age in seconds (large outside the swept area), y = swept mask, z = rim of the swept arc
vec3 swept(vec2 g, vec2 pivot, float len, float th1){
  vec2 pv = vec2(pivot.x * uAspect, pivot.y);
  vec2 v = g - pv;
  float r = length(v);
  float a = atan(-v.y, v.x);
  float inR = smoothstep(len * 0.27, len * 0.30, r) * smoothstep(len * 1.005, len * 0.985, r);
  float inA = smoothstep(TH0 - 0.02, TH0 + 0.02, a) * smoothstep(th1 + 0.02, th1 - 0.02, a);
  float m = inR * inA;
  float u = clamp((a - TH0) / (th1 - TH0), 0.0, 1.0);
  float rim = smoothstep(0.012, 0.0, abs(r - len * 1.004)) * inA + smoothstep(0.03, 0.0, abs(a - th1)) * inR * 0.7;
  return vec3(mix(99.0, wipeAge(u), m), m, rim);
}
// blade and arm as seen against the outside; returns coverage
float blade(vec2 g, vec2 pivot, float len, float th1, out float shade){
  vec2 pv = vec2(pivot.x * uAspect, pivot.y);
  float th = wiperAngle(th1);
  vec2 dir = vec2(cos(th), -sin(th));
  vec2 v = g - pv;
  float along = dot(v, dir);
  float across = dot(v, vec2(dir.y, -dir.x));
  // speed for motion blur
  float s = clamp(uWiper.x / max(uWiper.z, 1e-3), 0.0, 1.0);
  float omega = abs(sin(2.0 * PI * s)) * (th1 - TH0) * PI / max(uWiper.z, 1e-3);
  float blur = omega * max(along, 0.0) * 0.011 * step(uWiper.x, uWiper.z);
  float w = 0.0042;
  float bl = smoothstep(w + blur + 0.0012, w * 0.6, abs(across)) * smoothstep(len * 0.27, len * 0.29, along) * smoothstep(len * 1.0, len * 0.985, along);
  bl *= w / (w + blur * 0.8);
  // the arm sits a little behind the blade and is thinner
  float armAcross = across - 0.006 - 0.012 * smoothstep(0.0, len * 0.6, along);
  float arm = smoothstep(0.0026 + blur, 0.0012, abs(armAcross)) * smoothstep(-0.01, 0.01, along) * smoothstep(len * 0.66, len * 0.63, along);
  arm *= 0.0026 / (0.0026 + blur * 0.8);
  shade = 0.5 + 0.5 * smoothstep(-w, w, across);
  return clamp(max(bl, arm * 0.95), 0.0, 1.0);
}

// ---------- water on the glass ----------
// Small beads that sit still. Each appears once the glass is wet enough for it.
// xy = lens normal, z = coverage, w = normalised radius
vec4 beads(vec2 g, float cells, float wet, float seed, float sizeK){
  vec2 st = g * cells;
  vec2 id = floor(st), f = fract(st);
  vec3 rnd = hash32(id + seed);
  vec2 c = 0.5 + (rnd.xy - 0.5) * 0.56;
  float thr = hash21(id + seed + 5.7);
  float grow = smoothstep(thr * 0.9, thr * 0.9 + 0.22, wet);
  float R = mix(0.07, 0.24, rnd.z * rnd.z) * sizeK * grow;
  vec2 d = f - c;
  vec2 sq = 1.0 + 0.30 * (hash22(id + seed + 9.1) - 0.5);
  d *= sq;
  float r = length(d) / max(R, 1e-4);
  float m = smoothstep(1.0, 0.72, r) * step(0.004, R);
  return vec4(d / max(R, 1e-4), m, r);
}

// Larger drops that creep down in stick-slip steps and leave a trail.
// xy = lens normal, z = coverage, w = trail mask (also clears the beads)
vec4 runners(vec2 g, float t, float wet, float seed){
  vec2 cells = vec2(11.0, 2.6);
  vec2 st = g * cells;
  float colId = floor(st.x);
  st.y += hash11(colId * 7.13 + seed) * 5.0;
  vec2 id = vec2(colId, floor(st.y));
  vec3 rnd = hash32(id + seed);
  vec2 f = fract(st);
  float on = step(1.0 - 0.55 * wet, rnd.z);
  float speed = 0.07 + rnd.x * 0.16;
  float ph = fract(t * speed + rnd.y * 9.0);
  // stick-slip: mostly still, then a quick slide
  float k = ph * 3.0;
  float y = (floor(k) + smoothstep(0.55, 1.0, fract(k))) / 3.0;
  y = 0.08 + y * 0.84;
  float pathX = 0.5 + (rnd.x - 0.5) * 0.45 + sin(f.y * 7.0 + rnd.y * 30.0) * 0.07 + sin(f.y * 19.0 + rnd.x * 11.0) * 0.025;
  float headX = 0.5 + (rnd.x - 0.5) * 0.45 + sin(y * 7.0 + rnd.y * 30.0) * 0.07 + sin(y * 19.0 + rnd.x * 11.0) * 0.025;
  vec2 d = vec2((f.x - headX) / cells.x, (f.y - y) / cells.y);
  float R = mix(0.0055, 0.0105, rnd.y);
  d.y *= d.y < 0.0 ? 0.72 : 1.08;                     // teardrop, tail up
  float r = length(d) / R;
  float head = smoothstep(1.0, 0.70, r);
  // trail above the head, thinning with age
  float above = (y - f.y) / cells.y;                   // distance above the head
  float tw = R * 0.42 * exp(-above * 9.0);
  float trail = smoothstep(tw, tw * 0.35, abs(f.x - pathX) / cells.x) * step(0.0, above) * exp(-above * 5.5) * step(f.y, y);
  // the trail breaks into droplets
  float bead = smoothstep(0.52, 0.20, abs(fract(f.y * 13.0 + rnd.x * 3.0) - 0.5)) * 0.8 + 0.2;
  vec2 tn = vec2((f.x - pathX) / cells.x / max(tw, 1e-4), 0.0);
  vec2 n = mix(tn * trail * bead * 0.6, d / R, head);
  float m = max(head, trail * bead * 0.75) * on;
  return vec4(n * on, m, max(trail, head) * on);
}

void main(){
  vec2 p = mix(uCrop.xy, uCrop.zw, vec2(vUv.x, 1.0 - vUv.y));   // where the world is sampled
  vec2 pp = p + uHead + uShake;                                // where the cabin is sampled
  vec2 g = vec2(pp.x * uAspect, pp.y);                         // glass space, plate-height units

  vec4 plate = texture(uPlate, pp);
  vec3 masks = texture(uMasks, pp).rgb;
  float glassA = 1.0 - plate.a;

  vec3 col = vec3(0.0);

  if (glassA > 0.003){
    // ---- how wet is this point of the glass ----
    vec3 sa = swept(g, PIVOT_A, LEN_A, TH1_A);
    vec3 sb = swept(g, PIVOT_B, LEN_B, TH1_B);
    float age = min(sa.x, sb.x);
    float sweptM = max(sa.y, sb.y);
    float rim = max(sa.z, sb.z) * uWiperOn;
    float refill = mix(7.0, 0.85, uRain);
    float fresh = mix(1.0, smoothstep(0.0, refill, age), uWiperOn);
    float wet = uGlassWet * fresh;
    wet = max(wet, rim * uGlassWet * 0.95);

    // ---- water ----
    vec2 n = vec2(0.0);
    float cover = 0.0;
    float t = uTime;
    vec4 rn = runners(g, t, wet * smoothstep(1.5, 4.0, age), 1.0);
    vec4 rn2 = runners(g * 1.37 + 3.1, t * 0.8, wet * smoothstep(1.5, 4.0, age), 7.0);
    float trailClear = max(rn.w, rn2.w);
    vec4 b1 = beads(g, 62.0, wet * (1.0 - trailClear), 3.0, 1.0);
    vec4 b2 = beads(g + 0.37, 118.0, wet * 1.15 * (1.0 - trailClear), 11.0, 1.1);
    vec4 b3 = beads(g + 0.71, 30.0, wet * 0.80 * (1.0 - trailClear) - 0.12, 23.0, 0.9);
    n += b2.xy * b2.z * 0.55; cover = max(cover, b2.z * 0.8);
    n = mix(n, b1.xy * 0.8, b1.z); cover = max(cover, b1.z);
    n = mix(n, b3.xy, b3.z); cover = max(cover, b3.z);
    n = mix(n, rn2.xy, rn2.z); cover = max(cover, rn2.z);
    n = mix(n, rn.xy, rn.z); cover = max(cover, rn.z);

    // melting snowflakes on the glass behave like slow beads
    if (uSnow > 0.01){
      vec4 s1 = beads(g + 1.3, 26.0, uSnow * fresh * 0.9, 41.0, 1.25);
      n = mix(n, s1.xy * 0.6, s1.z); cover = max(cover, s1.z);
    }

    // thin film right behind the blade
    float film = uWiperOn * uGlassWet * smoothstep(0.9, 0.0, age) * sweptM;
    vec2 pvA = vec2(PIVOT_A.x * uAspect, PIVOT_A.y);
    float rr = length(g - pvA);
    float streaks = vnoise(vec2(rr * 520.0, 3.0)) - 0.5;
    vec2 filmN = normalize(g - pvA + 1e-4) * streaks * film * 0.5;

    // ---- look through it ----
    float mist = uMist * smoothstep(0.75, 0.25, masks.g + 0.25 * vnoise(g * 9.0)) ;
    mist = max(mist, uMist * 0.25);
    float frostEdge = smoothstep(0.80 - uFrost * 0.5, 0.25 - uFrost * 0.2, masks.g + 0.18 * vnoise(g * 22.0));
    float frost = uFrost * frostEdge;

    float bgLod = uDefocus * 1.1 + mist * 5.0 + frost * 4.5 + film * 1.6 + uGlassWet * (1.0 - sweptM * uWiperOn) * 1.9 + wet * 0.8;
    vec2 off = filmN * 0.012;
    vec3 bg = textureLod(uWorld, worldUv(p + off), bgLod).rgb;

    // each drop is a tiny wide lens showing the scene upside down
    float lens = 0.050;
    vec3 inDrop = textureLod(uWorld, worldUv(p - n * lens), max(bgLod - 2.4, 0.4)).rgb;
    float rN = clamp(length(n), 0.0, 1.0);
    float rimDark = 1.0 - 0.55 * smoothstep(0.55, 1.0, rN);
    float spec = smoothstep(0.42, 0.10, length(n - vec2(-0.35, -0.48)));
    vec3 lightThrough = textureLod(uWorld, worldUv(p), 6.0).rgb;
    vec3 nearLight = textureLod(uWorld, worldUv(p), 3.5).rgb;
    inDrop = inDrop * rimDark + (lightThrough * 0.55 + nearLight * (0.30 + 0.35 * uNight) + uAmbient * 0.25 + 0.03) * spec * 0.75;
    vec3 glass = mix(bg, inDrop, clamp(cover, 0.0, 1.0));

    // mist: light scatters, contrast drops
    vec3 veil = textureLod(uWorld, worldUv(p), 6.5).rgb;
    glass = mix(glass, veil * 0.88 + uAmbient * 0.10, mist * 0.82);

    // frost: crystalline, bright, opaque toward the edges
    if (frost > 0.002){
      vec2 fq = g * 60.0;
      float cr = 0.0;
      for (int i = 0; i < 3; i++){
        float fi = float(i);
        vec2 q = fq * (1.0 + fi * 0.9) + fi * 13.0;
        cr += abs(vnoise(q) - 0.5) * 2.0 / (1.0 + fi);
      }
      float crystal = smoothstep(0.75, 0.15, cr);
      vec3 fc = (veil * 0.7 + uAmbient * 0.45 + 0.08) * (0.80 + 0.35 * crystal);
      glass = mix(glass, fc, frost * (0.55 + 0.45 * crystal));
    }

    // wipers, outside the glass
    float sh1, sh2;
    float w1 = blade(g, PIVOT_A, LEN_A, TH1_A, sh1);
    float w2 = blade(g, PIVOT_B, LEN_B, TH1_B, sh2);
    vec3 wcol = vec3(0.020, 0.021, 0.024) + uAmbient * 0.035;
    glass = mix(glass, wcol * (0.7 + 0.6 * sh1), w1 * uWiperOn);
    glass = mix(glass, wcol * (0.7 + 0.6 * sh2), w2 * uWiperOn);

    // the dashboard reflected in the lower glass
    float yEdge = 0.549 - 0.034 * pp.x;
    float up = yEdge - pp.y;
    if (uDashRefl > 0.002 && up < 0.16){
      vec4 rp = texture(uPlate, vec2(pp.x + (pp.x - 0.5) * up * 0.35, yEdge + up * 0.62 + 0.004));
      float k = uDashRefl * smoothstep(0.16, 0.0, up) * rp.a;
      glass += rp.rgb * uCabin * k;
    }

    // sun on a slightly dusty windshield
    if (uSunUv.z > 0.002){
      vec2 d = (p - uSunUv.xy) * vec2(uAspect, 1.0);
      float r = length(d);
      float ang = atan(d.y, d.x);
      vec2 dg = g * 420.0; vec2 did = floor(dg);
      float dust = smoothstep(0.30, 0.0, length(fract(dg) - 0.5 - (hash22(did) - 0.5) * 0.6)) * step(0.90, hash21(did + 3.0));
      float veilG = exp(-r * 7.0) * 0.13 + exp(-r * 26.0) * 0.42;
      float rays = pow(abs(cos(ang * 3.0 + 0.3)), 140.0) * exp(-r * 13.0) * 0.50 + pow(abs(cos(ang * 4.0 + 1.1)), 420.0) * exp(-r * 20.0) * 0.35;
      float scratch = pow(vnoise(vec2(r * 700.0, ang * 5.0)), 10.0) * exp(-r * 9.0);
      glass += uSunCol * uSunUv.z * (veilG + rays + dust * exp(-r * 6.0) * 0.22 + scratch * 0.05);
    }

    // head-up display
    if (uHudOn > 0.002){
      vec2 h = (pp - uHudRect.xy) / (uHudRect.zw - uHudRect.xy);
      if (h.x > 0.0 && h.x < 1.0 && h.y > -0.1 && h.y < 1.0){
        vec2 huv = vec2(h.x, (364.0 + clamp(h.y, 0.0, 1.0) * 148.0) / 512.0);
        vec3 hud = texture(uCluster, huv).rgb * step(0.0, h.y);
        vec2 huv2 = vec2(h.x, (364.0 + clamp(h.y + 0.085, 0.0, 1.0) * 148.0) / 512.0);
        vec3 ghost = texture(uCluster, huv2).rgb * step(h.y + 0.085, 1.0);
        float glow = textureLod(uCluster, huv, 3.5).g;
        float lum = dot(glass, vec3(0.3, 0.6, 0.1));
        glass *= 1.0 - 0.38 * glow * uHudOn * smoothstep(0.25, 0.8, lum);
        glass += (hud * 1.0 + ghost * 0.06) * uHudOn * mix(1.15, 0.80, uNight);
      }
    }

    // lightning flash through the glass
    glass += vec3(0.60, 0.68, 0.85) * uFlash * 0.10;
    col = glass * glassA;
  }

  // ---------- cabin ----------
  vec3 cabinLight = uCabin;
  // light spills in from the glass; surfaces near it get more
  cabinLight += uAmbient * 0.10 * masks.g * (1.0 - uNight * 0.6);
  cabinLight += vec3(0.60, 0.68, 0.85) * uFlash * (0.25 + 0.6 * masks.g);
  vec3 cabin = plate.rgb * cabinLight;

  // instrument cluster
  vec2 sc = (pp - uScreenRect.xy) / (uScreenRect.zw - uScreenRect.xy);
  vec2 cuv = vec2(sc.x, sc.y * (364.0 / 512.0));
  vec2 ccl = clamp(cuv, vec2(0.0), vec2(1.0, 364.0 / 512.0));
  vec3 scr = texture(uCluster, ccl).rgb;
  vec3 scrBloom = textureLod(uCluster, ccl, 4.0).rgb;
  float sm = masks.r;
  float inScr = step(0.0, sc.x) * step(sc.x, 1.0) * step(0.0, sc.y) * step(sc.y, 1.0);
  cabin += (scr * 1.05 + scrBloom * 0.30) * sm * inScr * uClusterOn;
  // the screen is glass too: a faint reflection of the bright windshield
  cabin += uAmbient * 0.020 * sm * smoothstep(0.9, 0.0, sc.y + (sc.x - 0.5) * 0.6);
  // glow of the screen on what surrounds it
  vec2 cd = (pp - 0.5 * (uScreenRect.xy + uScreenRect.zw)) * vec2(uAspect * 1.25, 1.9);
  float spill = exp(-dot(cd, cd) * 34.0) * (1.0 - sm);
  vec3 avg = textureLod(uCluster, vec2(0.5, 0.35), 7.0).rgb;
  cabin += plate.rgb * (avg * 3.0 + 0.02) * spill * uClusterOn * mix(0.25, 2.6, uNight);

  // bright sky bleeding over the edges of the cabin (lens halation)
  vec3 wrap = textureLod(uWorld, worldUv(p), 6.0).rgb;
  float edge = masks.g * plate.a;
  cabin += wrap * edge * edge * 0.16;

  col += cabin;

  // ---------- camera ----------
  vec2 vq = (vUv - 0.5) * vec2(1.0, 1.15);
  float vig = 1.0 - 0.34 * pow(dot(vq, vq) * 2.3, 1.3);
  col *= clamp(vig, 0.0, 1.0);
  float gr = hash21(gl_FragCoord.xy + fract(uTime * 7.31) * 517.0) - 0.5;
  col += gr * uGrain * (0.55 + 0.45 * (1.0 - dot(col, vec3(0.33))));
  outColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
`;

export const FULLSCREEN_VERT = /* glsl */ `#version 300 es
in vec2 aPos;
out vec2 vUv;
void main(){
  vUv = aPos * 0.5 + 0.5;
  gl_Position = vec4(aPos, 0.0, 1.0);
}
`;
