// Haim Carpets, the knit look: every knot of the carpet becomes one stitch of stockinette, drawn by a WebGL2 shader.
// A stitch is a V of two rounded legs of yarn. Each leg is lit from the upper left, has fibres along its length,
// and reaches up into the row above, so the rows interlock. The colour of a stitch is the colour of its knot: the
// carpet's inks multiplied over the paper, as in the print. Around the legs a halo of loose fibres; over the cloth a few
// stray threads (drawn after, on the 2D canvas). Everything depends only on the carpet and the seed, so it redraws the same.

const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const rgbLin = (hex) => [1, 3, 5].map((i) => lin(parseInt(hex.slice(i, i + 2), 16) / 255));

const VS = `#version 300 es
in vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }`;
const FS = `#version 300 es
precision highp float;
uniform sampler2D col;          // one texel a stitch: its colour (linear), alpha 1 inside the carpet
uniform vec2 grid, res, ofs;    // stitches across and down; the canvas in pixels; this tile's offset in pixels
uniform vec4 box;               // the carpet, in stitches: x0, y0, x1, y1
uniform vec3 paper;
uniform float halo, seed, px;   // px: pixels per stitch (fibre detail fades out when stitches are small)
out vec4 o;
float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21) + seed); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vnoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
vec3 colAt(vec2 c){ vec4 t = texelFetch(col, ivec2(clamp(c, vec2(0), grid - 1.)), 0); return t.a > .5 ? t.rgb : vec3(-1); }
// one leg: the ellipse at m, its long axis along a (unit), half lengths r. returns the height (0 outside), the normal, the
// coordinate along the leg (for the fibres) and how far out of the leg the point is (for the halo)
struct Leg { float h; vec3 n; float s; float e; };
Leg leg(vec2 q, vec2 m, vec2 a, vec2 r){
  vec2 d = q - m; vec2 l = vec2(dot(d, vec2(a.y, -a.x)), dot(d, a)) / r; float e = dot(l, l);
  Leg L; L.e = e; L.s = l.y; L.h = 0.; L.n = vec3(0, 0, 1);
  if (e < 1.) { float h = sqrt(1. - e); vec2 g = l / r / max(h, .08);          // the slope of a dome, in the leg's frame
    vec2 gw = g.x * vec2(a.y, -a.x) + g.y * a; L.h = h; L.n = normalize(vec3(-gw * .55, 1.)); }
  return L;
}
void main(){
  vec2 fc = vec2(gl_FragCoord.x, res.y - gl_FragCoord.y) + ofs;
  vec2 g = fc / px;                                     // in stitches, y down
  if (g.x < box.x || g.x > box.z || g.y < box.y || g.y > box.w) { o = vec4(pow(paper, vec3(1. / 2.2)), 1.); return; }
  vec2 cell = floor(g), uv = g - cell;
  vec3 best = vec3(0); float bh = 0., be = 9., bs = 0.; vec3 bn = vec3(0, 0, 1); vec3 bc = vec3(0); vec2 bcell = cell;
  // a stitch's legs reach above its own cell: look at this cell and the one below
  for (int dj = 0; dj <= 1; dj++) {
    vec2 c = cell + vec2(0, dj); vec3 k = colAt(c); if (k.x < 0.) continue;
    vec2 q = uv - vec2(0, dj);
    float jit = (h21(c) - .5) * .06;
    for (int side = 0; side < 2; side++) {
      float sx = side == 0 ? -1. : 1.;
      vec2 a = normalize(vec2(sx * .42, -1.));          // from the foot of the V up and out
      float sz = .94 + .12 * h21(c + 3.7 + sx);          // no two loops quite the same
      Leg L = leg(q, vec2(.5 + sx * .205 + jit, .42 + (h21(c + 9.1) - .5) * .05), a, vec2(.265, .64) * sz);
      if (L.h > bh) { bh = L.h; bn = L.n; bs = L.s; bc = k; bcell = c; }
      be = min(be, L.e);
    }
  }
  vec3 here = colAt(cell); if (here.x < 0.) here = paper;
  vec3 lightDir = normalize(vec3(-.45, -.55, .7));
  float fib = 1.; float detail = clamp((px - 3.) / 10., 0., 1.);
  vec3 c;
  if (bh > 0.) {
    float heather = .9 + .2 * h21(bcell + 7.1);
    float strand = vnoise(vec2(bs * 2.2, bn.x * 3. + bs * 9.) * 1.) ;            // two plies twisting
    float fibres = vnoise(vec2(g.x * 9. + bs * 2., bs * 26.));
    fib = mix(1., .82 + .3 * strand * fibres, detail);
    float dif = max(0., dot(bn, lightDir));
    float shade = (.38 + .78 * dif) * (.55 + .45 * bh);
    float spec = pow(max(0., dot(reflect(-lightDir, bn), vec3(0, 0, 1))), 18.) * .12;
    c = bc * heather * shade * fib + spec;
    float fleck = smoothstep(.86, .97, vnoise(vec2(bs * 7. + h21(bcell) * 31., g.x * 4.5 + g.y * 1.3))) * detail;          // pale fibres in the yarn
    c = mix(c, vec3(.8, .78, .74) * (.5 + .5 * shade), fleck * .45);
  } else {
    c = here * .3;                                      // the dark between the legs
  }
  // the halo: loose fibres just outside the legs, in the yarn's own colour
  if (halo > 0. && bh < .25) {
    float out_ = sqrt(be) - 1.; float reach = .45 * halo;
    if (out_ < reach) {
      float f = smoothstep(.55, .95, vnoise(g * vec2(38., 11.) + seed)) * (1. - out_ / reach) * detail;
      c = mix(c, here * .85, f * .8);
    }
  }
  o = vec4(pow(max(c, 0.), vec3(1. / 2.2)), 1.);
}`;

let GL = null;
function setup() {
  if (GL) return GL;
  const cv = document.createElement("canvas"), gl = cv.getContext("webgl2", { preserveDrawingBuffer: true, premultipliedAlpha: false });
  if (!gl) return null;
  const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
  const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(pr);
  if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(pr));
  const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(pr, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  const U = {}; for (const n of ["col", "grid", "res", "ofs", "box", "paper", "halo", "seed", "px"]) U[n] = gl.getUniformLocation(pr, n);
  GL = { cv, gl, pr, tex, U }; return GL;
}
export const knitAvailable = () => { try { return !!setup(); } catch { return false; } };

// the colour of every stitch (linear RGB, alpha = inside the carpet), from the inks the page read at every knot
export function knitColours(G, D, nx, ny, inks, paper) {
  const { width: W, height: H, inks: names, box: [X0, X1, Y0, Y1] } = G.meta, n = nx * ny, kx = W / nx, ky = H / ny;
  const P = rgbLin(paper), I = names.map((k) => rgbLin(inks[k])), out = new Float32Array(n * 4);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const c = j * nx + i, x = (i + .5) * kx, y = (j + .5) * ky, inside = x >= X0 && x <= X1 && y >= Y0 && y <= Y1;
    let r = P[0], g = P[1], b = P[2];
    for (let k = 0; k < names.length; k++) { const a = D[k * n + c]; if (a > 0) { r *= 1 - a * (1 - I[k][0]); g *= 1 - a * (1 - I[k][1]); b *= 1 - a * (1 - I[k][2]); } }
    out[4 * c] = r; out[4 * c + 1] = g; out[4 * c + 2] = b; out[4 * c + 3] = inside ? 1 : 0;
  }
  return { rgba: out, box: [X0 / kx, Y0 / ky, X1 / kx, Y1 / ky], nx, ny };
}

// draw the knitted carpet onto a 2D context of w x h pixels (the whole sheet). opt: {halo 0..1, strays 0..1, seed}
export function drawKnit(ctx, w, h, KC, paper, opt = {}) {
  const S = setup(); if (!S) throw new Error("WebGL2 is not available here");
  const { cv, gl, pr, tex, U } = S, { rgba, box, nx, ny } = KC, px = w / nx;
  gl.useProgram(pr); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, nx, ny, 0, gl.RGBA, gl.FLOAT, rgba);
  gl.uniform1i(U.col, 0); gl.uniform2f(U.grid, nx, ny); gl.uniform4f(U.box, ...box); gl.uniform3f(U.paper, ...rgbLin(paper));
  gl.uniform1f(U.halo, opt.halo ?? .5); gl.uniform1f(U.seed, ((opt.seed || 0) % 997) / 997); gl.uniform1f(U.px, px);
  const T = Math.min(2048, gl.getParameter(gl.MAX_RENDERBUFFER_SIZE));          // large sheets are drawn in tiles
  for (let y0 = 0; y0 < h; y0 += T) for (let x0 = 0; x0 < w; x0 += T) {
    const tw = Math.min(T, w - x0), th = Math.min(T, h - y0);
    if (cv.width !== tw || cv.height !== th) { cv.width = tw; cv.height = th; }
    gl.viewport(0, 0, tw, th); gl.uniform2f(U.res, tw, th); gl.uniform2f(U.ofs, x0, y0);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); ctx.drawImage(cv, 0, 0, tw, th, x0, y0, tw, th);
  }
  strays(ctx, w, h, KC, px, opt);
}

// a few threads that wandered over the cloth: soft curves in a yarn of the carpet, with a shadow under them
function strays(ctx, w, h, KC, px, opt) {
  const amount = opt.strays ?? .3; if (amount <= 0) return;
  let s = (opt.seed || 0) * 9301 + 49297; const rnd = () => ((s = (s * 9301 + 49297) % 233280) / 233280);
  const { rgba, box, nx, ny } = KC, n = Math.round(1 + amount * 9), enc = (v) => Math.round(255 * Math.min(1, Math.max(0, v <= .0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - .055)));
  ctx.save(); ctx.lineCap = "round"; ctx.beginPath(); ctx.rect(box[0] * px, box[1] * px, (box[2] - box[0]) * px, (box[3] - box[1]) * px); ctx.clip();          // threads stay on the cloth
  for (let k = 0; k < n; k++) {
    const x0 = (box[0] + rnd() * (box[2] - box[0])) * px, y0 = (box[1] + rnd() * (box[3] - box[1])) * px, len = (6 + rnd() * 26) * px, a = rnd() * Math.PI * 2;
    const x3 = x0 + Math.cos(a) * len, y3 = y0 + Math.sin(a) * len, bend = (rnd() - .5) * len * .8;
    const x1 = x0 + (x3 - x0) / 3 - Math.sin(a) * bend, y1 = y0 + (y3 - y0) / 3 + Math.cos(a) * bend, x2 = x0 + 2 * (x3 - x0) / 3 + Math.sin(a) * bend * .6, y2 = y0 + 2 * (y3 - y0) / 3 - Math.cos(a) * bend * .6;
    const ci = Math.min(nx * ny - 1, Math.floor(rnd() * nx * ny)), [r, g, b] = [rgba[4 * ci], rgba[4 * ci + 1], rgba[4 * ci + 2]].map(enc), lw = Math.max(1, px * .14);
    const path = () => { ctx.beginPath(); ctx.moveTo(x0, y0); ctx.bezierCurveTo(x1, y1, x2, y2, x3, y3); };
    ctx.strokeStyle = "rgba(0,0,0,.35)"; ctx.lineWidth = lw * 1.3; ctx.translate(lw * .5, lw * .7); path(); ctx.stroke(); ctx.translate(-lw * .5, -lw * .7);
    ctx.strokeStyle = `rgb(${r},${g},${b})`; ctx.lineWidth = lw; path(); ctx.stroke();
    ctx.strokeStyle = "rgba(255,255,255,.28)"; ctx.lineWidth = lw * .35; path(); ctx.stroke();
  }
  ctx.restore();
}
