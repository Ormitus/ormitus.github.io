import { WORLD_FRAG } from './shader-world.js';
import { GLASS_FRAG, FULLSCREEN_VERT } from './shader-glass.js';

// Plate geometry, measured from the photo (see dev/plate-geometry.json). Plate uv, y down.
export const PLATE = {
  w: 1536,
  h: 2720,
  aspect: 1536 / 2720,
  vp: [0.515, 0.433],            // vanishing point of the road
  focal: 0.667,                  // plate-height units, about a 24mm phone lens
  screen: [0.276, 0.6246, 0.7285, 0.7206],
  hud: [0.385, 0.468, 0.645, 0.512],
  cropY: [0.04, 0.91],           // rows of the plate shown on a phone
  worldY: [0.125, 0.575],        // rows the outside world can be seen in
};
export const MAX_ASPECT = PLATE.aspect / (PLATE.cropY[1] - PLATE.cropY[0]);

function compile(gl, type, src) {
  const sh = gl.createShader(type);
  gl.shaderSource(sh, src);
  gl.compileShader(sh);
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
    const log = gl.getShaderInfoLog(sh);
    gl.deleteShader(sh);
    throw new Error('Shader compile failed: ' + log);
  }
  return sh;
}

function program(gl, vs, fs) {
  const p = gl.createProgram();
  gl.attachShader(p, compile(gl, gl.VERTEX_SHADER, vs));
  gl.attachShader(p, compile(gl, gl.FRAGMENT_SHADER, fs));
  gl.bindAttribLocation(p, 0, 'aPos');
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
    throw new Error('Program link failed: ' + gl.getProgramInfoLog(p));
  }
  const uniforms = {};
  const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
  for (let i = 0; i < n; i++) {
    const info = gl.getActiveUniform(p, i);
    uniforms[info.name] = gl.getUniformLocation(p, info.name);
  }
  return { p, u: uniforms };
}

async function loadBitmap(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error('Could not load ' + url);
  const blob = await res.blob();
  if ('createImageBitmap' in window) {
    try {
      return await createImageBitmap(blob, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
    } catch (e) { /* fall through to <img> */ }
  }
  return await new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('Could not decode ' + url));
    img.src = URL.createObjectURL(blob);
  });
}

export class Renderer {
  constructor(canvas) {
    this.canvas = canvas;
    const gl = canvas.getContext('webgl2', {
      alpha: false, antialias: false, depth: false, stencil: false,
      powerPreference: 'high-performance', preserveDrawingBuffer: false,
    });
    if (!gl) throw new Error('WebGL2 is not available');
    this.gl = gl;
    this.quality = 1;              // multiplies the device pixel ratio
    this.worldScale = 0.6;         // world pass resolution relative to the glass pass
    this.crop = [0, 0, 1, 1];
    this.worldRect = [0, 0, 1, 1];
    this.lost = false;

    canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); this.lost = true; });
    canvas.addEventListener('webglcontextrestored', () => { this.lost = false; this._init(); this._upload(); this.resize(true); });
    this._init();
  }

  _init() {
    const gl = this.gl;
    this.world = program(gl, FULLSCREEN_VERT, WORLD_FRAG);
    this.glass = program(gl, FULLSCREEN_VERT, GLASS_FRAG);

    this.vao = gl.createVertexArray();
    gl.bindVertexArray(this.vao);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);

    // tileable value noise source
    const N = 256;
    const data = new Uint8Array(N * N * 4);
    let s = 1234567;
    for (let i = 0; i < data.length; i++) {
      s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
      data[i] = s >>> 24;
    }
    for (let y = 0; y < N; y++) {
      for (let x = 0; x < N; x++) {
        data[(y * N + x) * 4 + 1] = data[(((y + 17) & 255) * N + ((x + 37) & 255)) * 4];
      }
    }
    this.noiseTex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, this.noiseTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, N, N, 0, gl.RGBA, gl.UNSIGNED_BYTE, data);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);

    this.plateTex = gl.createTexture();
    this.masksTex = gl.createTexture();
    this.clusterTex = gl.createTexture();
    this.worldTex = gl.createTexture();
    this.fbo = gl.createFramebuffer();
    this.worldSize = [0, 0];
  }

  async load(base) {
    const [plate, masks] = await Promise.all([
      loadBitmap(base + 'assets/plate.webp'),
      loadBitmap(base + 'assets/masks.png'),
    ]);
    this.images = { plate, masks };
    this._upload();
  }

  _upload() {
    const gl = this.gl;
    if (!this.images) return;
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);

    gl.bindTexture(gl.TEXTURE_2D, this.plateTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, this.images.plate);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

    gl.bindTexture(gl.TEXTURE_2D, this.masksTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, this.images.masks);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

    if (this.clusterCanvas) this.setCluster(this.clusterCanvas);
  }

  // The instrument cluster and HUD are drawn on a 2D canvas and used as a texture.
  setCluster(canvas) {
    const gl = this.gl;
    this.clusterCanvas = canvas;
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.bindTexture(gl.TEXTURE_2D, this.clusterTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, canvas);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  }

  resize(force) {
    const gl = this.gl;
    const c = this.canvas;
    const dpr = Math.min(window.devicePixelRatio || 1, 3) * this.quality;
    const w = Math.max(2, Math.round(c.clientWidth * dpr));
    const h = Math.max(2, Math.round(c.clientHeight * dpr));
    if (!force && w === c.width && h === c.height) return;
    c.width = w;
    c.height = h;

    // which part of the plate fills the screen
    const aspect = w / h;
    const [y0, y1] = PLATE.cropY;
    let ch = y1 - y0;
    let cw = aspect * ch / PLATE.aspect;
    let cy0 = y0;
    if (cw > 1) {                      // very wide window: show the whole width, fewer rows
      ch = ch / cw; cw = 1;
      cy0 = y0 + ((y1 - y0) - ch) * 0.42;
    }
    const cx0 = 0.502 - cw / 2;
    const x0 = Math.min(Math.max(cx0, 0), 1 - cw);
    this.crop = [x0, cy0, x0 + cw, cy0 + ch];

    // the world target covers the glass with a margin for refraction and head movement
    const m = 0.05;
    const wx0 = this.crop[0] - m, wx1 = this.crop[2] + m;
    const wy0 = Math.max(PLATE.worldY[0], this.crop[1] - 0.01), wy1 = Math.min(PLATE.worldY[1], this.crop[3] + 0.01);
    this.worldRect = [wx0, wy0, wx1, wy1];
    const pxPerU = w / cw;            // output pixels per plate-width unit
    const pxPerV = h / ch;
    const ww = Math.max(16, Math.round((wx1 - wx0) * pxPerU * this.worldScale));
    const wh = Math.max(16, Math.round((wy1 - wy0) * pxPerV * this.worldScale));
    this.worldSize = [ww, wh];
    this.worldDirty = true;

    gl.bindTexture(gl.TEXTURE_2D, this.worldTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, ww, wh, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.worldTex, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }

  // skipWorld reuses the last picture of the road (used to halve the cost on slow phones)
  render(s, skipWorld = false) {
    if (this.lost || !this.images) return;
    const gl = this.gl;
    this.resize(false);
    gl.bindVertexArray(this.vao);
    gl.disable(gl.BLEND);

    // ---- pass 1: the world ----
    let u;
    if (!skipWorld || this.worldDirty) {
    this.worldDirty = false;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fbo);
    gl.viewport(0, 0, this.worldSize[0], this.worldSize[1]);
    gl.useProgram(this.world.p);
    u = this.world.u;
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.noiseTex);
    gl.uniform1i(u.uNoise, 0);
    gl.uniform4fv(u.uRect, this.worldRect);
    gl.uniform2fv(u.uVP, PLATE.vp);
    gl.uniform1f(u.uFocal, PLATE.focal);
    gl.uniform1f(u.uAspect, PLATE.aspect);
    gl.uniform1f(u.uTime, s.time);
    gl.uniform1f(u.uTravel, s.travel);
    gl.uniform3fv(u.uSunDir, s.sunDir);
    gl.uniform3fv(u.uMoonDir, s.moonDir);
    gl.uniform1f(u.uMoonPhase, s.moonPhase);
    gl.uniform1f(u.uCloud, s.cloud);
    gl.uniform1f(u.uStorm, s.storm);
    gl.uniform1f(u.uFog, s.fog);
    gl.uniform1f(u.uRain, s.rain);
    gl.uniform1f(u.uSnow, s.snow);
    gl.uniform1f(u.uWet, s.wet);
    gl.uniform1f(u.uSnowCover, s.snowCover);
    gl.uniform1f(u.uFlash, s.flash);
    gl.uniform2fv(u.uFlashPos, s.flashPos);
    gl.uniform1f(u.uWind, s.wind);
    gl.uniform1f(u.uLights, s.lights);
    gl.uniform1f(u.uDefocus, s.defocus);
    gl.uniform1f(u.uExposure, s.exposure);
    gl.uniform1f(u.uSpeed, s.speed);
    gl.uniform4fv(u.uCarA, s.carA);
    gl.uniform4fv(u.uCarB, s.carB);
    gl.uniform4fv(u.uCarAhead, s.carAhead);
    gl.drawArrays(gl.TRIANGLES, 0, 3);

    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.bindTexture(gl.TEXTURE_2D, this.worldTex);
    gl.generateMipmap(gl.TEXTURE_2D);
    }

    // ---- pass 2: glass and cabin ----
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.useProgram(this.glass.p);
    u = this.glass.u;
    const bind = (unit, tex, loc) => {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.uniform1i(loc, unit);
    };
    bind(0, this.worldTex, u.uWorld);
    bind(1, this.plateTex, u.uPlate);
    bind(2, this.masksTex, u.uMasks);
    bind(3, this.clusterTex, u.uCluster);
    bind(4, this.noiseTex, u.uNoise);
    gl.uniform4fv(u.uCrop, this.crop);
    gl.uniform4fv(u.uWorldRect, this.worldRect);
    gl.uniform2f(u.uRes, this.canvas.width, this.canvas.height);
    gl.uniform1f(u.uAspect, PLATE.aspect);
    gl.uniform1f(u.uTime, s.time);
    gl.uniform2fv(u.uHead, s.head);
    gl.uniform2fv(u.uShake, s.shake);
    gl.uniform1f(u.uRain, s.rain);
    gl.uniform1f(u.uGlassWet, s.glassWet);
    gl.uniform3fv(u.uWiper, s.wiper);
    gl.uniform1f(u.uWiperOn, s.wiperOn);
    gl.uniform1f(u.uMist, s.mist);
    gl.uniform1f(u.uFrost, s.frost);
    gl.uniform1f(u.uSnow, s.snow);
    gl.uniform3fv(u.uCabin, s.cabin);
    gl.uniform3fv(u.uAmbient, s.ambient);
    gl.uniform1f(u.uNight, s.night);
    gl.uniform1f(u.uFlash, s.flash);
    gl.uniform3fv(u.uSunUv, s.sunUv);
    gl.uniform3fv(u.uSunCol, s.sunCol);
    gl.uniform1f(u.uDefocus, s.defocus);
    gl.uniform1f(u.uClusterOn, s.clusterOn);
    gl.uniform4fv(u.uScreenRect, PLATE.screen);
    gl.uniform4fv(u.uHudRect, PLATE.hud);
    gl.uniform1f(u.uHudOn, s.hudOn);
    gl.uniform1f(u.uDashRefl, s.dashRefl);
    gl.uniform1f(u.uGrain, s.grain);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}
