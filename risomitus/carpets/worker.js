// The carpets' engine, off the page's thread: Pyodide runs the same core.py as the Blender add-on.
// Messages in: {id, fn, args}. Out: {id, ok, value} or {id, ok:false, error}. Progress while loading: {progress}.
const CDN = new URL("pyodide/", self.location.href).href;          // Pyodide 0.27.7 and numpy 2.0.2, served beside the page (a Claude page may not fetch from other hosts)
// a Claude page serves no .zip or .whl, so those two are kept as base64 text beside the page and turned back into bytes here
const realFetch = self.fetch.bind(self);
self.fetch = async (input, init) => {
  const url = String(input instanceof Request ? input.url : input);          // Pyodide passes a URL object
  if (/\.(zip|whl)(\?|$)/.test(url)) {
    const r = await realFetch(url.split("?")[0] + ".b64.txt"); if (!r.ok) return r;          // without the wheel's integrity: that hash is of the bytes, not of this text
    const s = atob((await r.text()).replace(/\s+/g, "")), b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i);
    return new Response(b, { status: 200, headers: { "Content-Type": "application/octet-stream" } });
  }
  return realFetch(input, init);
};
try { importScripts(CDN + "pyodide.js"); } catch (e) { postMessage({ progress: "failed", error: "pyodide.js: " + (e && e.message || e) }); throw e; }

const FILES = [                                   // the engine's own folder layout, so haim_engine.py finds core.py where it expects it
  ["py/core.py", "/haim/blender/addon/haim_carpets/core.py"],
  ["py/haim_paths.json", "/haim/blender/addon/haim_carpets/haim_paths.json"],
  ["py/haim_engine.py", "/haim/illustrator/haim_engine.py"],
  ["py/haim_web.py", "/haim/web/haim_web.py"],
];
let py = null, web = null;
// Python bytes, copied out of Python's memory into an ArrayBuffer the page can own
function take(bytesProxy) { const view = bytesProxy.getBuffer("u8"); const buf = view.data.slice().buffer; view.release(); bytesProxy.destroy(); return buf; }

const ready = (async () => {
  postMessage({ progress: "python" });
  const slow = setTimeout(() => postMessage({ progress: "failed", error: "Python is not answering (" + CDN + ")" }), 60000);
  py = await loadPyodide({ indexURL: CDN }); clearTimeout(slow);
  postMessage({ progress: "numpy" });
  await py.loadPackage("numpy");
  postMessage({ progress: "engine" });
  for (const [src, dst] of FILES) {
    const r = await fetch(src, { cache: "no-cache" });
    if (!r.ok) throw new Error(`Could not load ${src} (${r.status})`);
    py.FS.mkdirTree(dst.slice(0, dst.lastIndexOf("/")));
    py.FS.writeFile(dst, await r.text());
  }
  py.runPython("import sys; sys.path[:0] = ['/haim/illustrator', '/haim/web']; import haim_web");
  web = py.pyimport("haim_web");
  postMessage({ progress: "ready", catalog: web.catalog() });
})();

onmessage = async (e) => {
  const { id, fn, args } = e.data;
  try {
    await ready;
    let value, transfer = [];
    if (fn === "tie") {
      const [buf, nx, ny] = args;
      const res = web.tie(new Uint8Array(buf), nx, ny);
      const meta = res.get(0), bytesProxy = res.get(1), view = bytesProxy.getBuffer("u8");
      const f32 = new Float32Array(view.data.slice().buffer);           // a copy out of Python's memory, then handed to the page
      view.release(); bytesProxy.destroy(); res.destroy();
      value = { meta: JSON.parse(meta), data: f32 }; transfer = [f32.buffer];
    } else if (fn === "knot_svg") {
      const [buf, nx, ny, inks, paper] = args;
      value = web.knot_svg(new Uint8Array(buf), nx, ny, JSON.stringify(inks), paper);
    } else if (fn === "flat_svg") {
      const [inks, paper] = args;
      value = web.flat_svg(JSON.stringify(inks), paper);
    } else if (fn === "geometry") {
      // the carpet as plain geometry: its groups (JSON), every outline's points (Float32) and where each loop starts (Int32)
      const res = web.geometry(JSON.stringify(args[0])); const meta = JSON.parse(res.get(0));
      if (meta.ok) { const P = new Float32Array(take(res.get(1))), L = new Int32Array(take(res.get(2))); value = { meta, P, L }; transfer = [P.buffer, L.buffer]; }
      else value = { meta };
      res.destroy();
    } else if (fn === "tie_inputs") {
      const res = web.tie_inputs(JSON.stringify(args[0])); const meta = JSON.parse(res.get(0)); const F = new Float64Array(take(res.get(1)));
      res.destroy(); value = { meta, F }; transfer = [F.buffer];
    } else if (fn === "layout") {
      value = JSON.parse(web.layout(JSON.stringify(args[0])));
    } else throw new Error("unknown call " + fn);
    postMessage({ id, ok: true, value }, transfer);
  } catch (err) {
    postMessage({ id, ok: false, error: String(err && err.message || err) });
  }
};
ready.catch((err) => postMessage({ progress: "failed", error: String(err && err.message || err) }));
