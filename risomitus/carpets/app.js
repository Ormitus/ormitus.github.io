// Haim Carpets, the studio in the browser. The engine (Pyodide, worker.js) lays the carpet out with the Blender add-on's own
// core.py and sends it as plain geometry. Everything after that is here and in live.js, on the page: reading the knots, tying
// them, drawing either look, recolouring, the exports. So only a change to the layout (the word, the carpet, the colours, the
// proportions, the seed, the look) asks the engine; the carpet feel, the number of knots and the inks answer at once.
// Layouts are kept (the last twelve), so going back to one is instant too.
import { knitColours, drawKnit } from "./knit.js";
import { prepare, readKnots, tie, drawFlat, drawKnots, flatSvg, knotSvg, tint, setChunk } from "./live.js";

const $ = (id) => document.getElementById(id);
const CAP = 525, DESC = "קךןףץ";
// ---------------------------------------------------------------- two languages: every line in Hebrew and in English
let LANG = (() => { try { return localStorage.haimLang === "en" ? "en" : "he"; } catch { return "he"; } })();
const T = {
  sub: ["בפונט חיים", "in the Haim font"], settings: ["הגדרות השטיח", "Carpet settings"], word: ["מילה", "Word"], carpet: ["שטיח", "Carpet"], parts: ["חלקי הקומפוזיטור", "Composer parts"],
  look: ["מראה", "Look"], fmt: ["פורמט", "Format"], shaped: ["אותיות שממלאות צורה", "Letters fill shapes"], colours: ["צבעים", "Colours"], dice: ["קובייה", "Dice"], seed: ["זרע", "Seed"],
  props: ["פרופורציות", "Proportions"], seedhint: ["זרע 0 הוא השטיח כפי שעוצב. כל מספר אחר הוא זריקה אחת.", "Seed 0 is the carpet as designed. Any other number is one throw."],
  feel: ["תחושת השטיח", "Carpet feel"], knotshape: ["צורת הקשר", "Knot shape"], guards: ["פסי שומר", "Guard stripes"], asdesigned: ["כפי שעוצב", "As designed"], inks: ["דיו ונייר", "Inks and paper"],
  risoinks: ["הדיו של הריזו", "The riso inks"], export: ["ייצוא", "Export"], thecarpet: ["השטיח", "The carpet"], zoom: ["קרוב / כל השטיח", "Close / whole carpet"],
  hint: ["2 עד 10 אותיות, עברית או אנגלית", "2 to 10 letters, Hebrew or Latin"], len: ["המילה צריכה 2 עד 10 אותיות", "The word needs 2 to 10 letters"],
  nofont: ["אין בפונט חיים: ", "Not in the Haim font: "], mix: ["עברית או אנגלית, לא שתיהן באותה מילה", "Hebrew or Latin, not both in one word"],
  python: ["טוען פייתון", "Loading Python"], numpy: ["טוען numpy", "Loading numpy"], engine: ["טוען את השטיחים", "Loading the carpets"], failed: ["המנוע לא נטען: ", "The engine did not load: "],
  laying: ["פורש את השטיח", "Laying out the carpet"], knots: ["קשרים", "knots"], pieces: ["חלקים", "pieces"], seedw: ["זרע", "seed"], ready: ["מוכן", "Ready"], live: ["חי", "Live"], s: ["ש׳", "s"], ms: ["מ״ש", "ms"],
  svgk: ["SVG וקטורי: כל קשר צורה, כל דיו בשכבה משלה ב-Multiply", "Vector SVG: every knot a shape, each ink its own Multiply layer"], svgf: ["SVG וקטורי, כל דיו בשכבה משלה ב-Multiply", "Vector SVG, each ink its own Multiply layer"],
  writing: ["כותב SVG", "Writing SVG"], svgsaved: ["ה-SVG נשמר", "SVG saved"], drawing: ["מצייר PNG", "Drawing PNG"], pngsaved: ["ה-PNG נשמר", "PNG saved"], stopped: ["משהו נעצר", "Something stopped"],
  pngw: ["רוחב ה-PNG", "PNG width"], stitches: ["תפרים", "stitches"], pngonly: ["סרוג: PNG בלבד. כל תפר מצויר בשיידר", "Knit: PNG only. Every stitch is drawn by a shader"], riso: ["אפקט ריזו", "Riso effect"], back: ["חזרה לשטיח", "Back to the carpet"],
  risohint: ["השטיח החי עובר במכונת הריזו. כל שינוי בשטיח מודפס מחדש.", "The live carpet runs through the riso press. Every change to the carpet is printed again."], compose: ["קומפוזיטור", "Composer"], title: ["שטיחים", "CARPETS"], yes: ["כן", "Yes"], no: ["לא", "No"],
};
const t = (k) => (T[k] || [k, k])[LANG === "en" ? 1 : 0];
const L2 = (he, en) => (LANG === "en" ? en : he);
const isLatin = (c) => /[A-Z0-9]/.test(c);
const WAYS_T = { classic: ["קלאסי", "Classic"], night: ["לילה", "Night"], garden: ["גן", "Garden"], wine: ["יין", "Wine"], sea: ["ים", "Sea"] };
const WAY_HE = new Proxy({}, { get: (_, k) => (WAYS_T[k] ? L2(...WAYS_T[k]) : k) });
const FMTS = [["post", "4:5"], ["story", "9:16"], ["a3", "A3"]];
const LOOKS_T = [["knotted", "קשור", "Knotted"], ["knit", "סרוג", "Knit"], ["print", "הדפס", "Print"]];
const SHAPES_T = [["cut", "חתוך", "Cut"], ["round", "עגול", "Round"], ["square", "מרובע", "Square"]];
const GUARDS_T = [["2", "כולם", "All"], ["1", "פחות", "Fewer"], ["0", "בלי", "None"]];
const pick = (arr) => arr.map(([k, he, en]) => [k, L2(he, en)]);
const PART_HE = {
  border: ["גבול", { cartouche: "קרטושים", letters: "אותיות גדולות", chain: "שרשרת מדליונים", hexagons: "משושים", flowers: "פרחים" }],
  ground: ["רקע", { red: "אדום", indigo: "אינדיגו", wine: "יין", green: "ירוק", teal: "טורקיז", cream: "שמנת" }],
  centre: ["מרכז", { pointed: "מדליון מחודד", round: "מדליון עגול", angular: "מדליון זוויתי", wheel: "גלגל כוכבים", flower: "פרח גדול", none: "בלי" }],
  field: ["שדה", { rosettes: "רוזטות", guls: "גולים", boteh: "שורות בוטה", diamonds: "מעוינים", vines: "גפנים", none: "חלק" }],
  corner: ["פינות", { quarter: "רבעי מדליון", spandrel: "משולשים", rosette: "רוזטות", none: "בלי" }],
  pendant: ["תליונים", { yes: "כן", no: "לא" }],
};
const PROP_EN = { stitches: "Stitches across (knit)", halo: "Fuzz (knit)", strays: "Stray threads (knit)", border: "Border width", motif: "Motif size", letters: "Letter size", repeat: "Repeats", outline: "Outlines", dens: "The small word", abr: "Tone bands", lobes: "Lobes (0 as designed)", margin: "Paper margin", fringe: "Fringe", fillup: "Fill the field",
  knots: "Knots across", hand: "Hand", knot_gap: "Gap between knots", pile: "Pile shadow", wool_depth: "Wool colour", wear: "Wear", fade: "Fade" };
const PART_EN = { border: "Border", ground: "Ground", centre: "Centre", field: "Field", corner: "Corners", pendant: "Pendants" };
const PROPS = [["fillup", "מילוי השדה", 1, 2], ["border", "רוחב הגבול", 1, 2], ["motif", "גודל המוטיב", 1, 2], ["letters", "גודל האותיות", 1, 2], ["repeat", "חזרות", 1, 2], ["outline", "קווי מתאר", 1, 2],
  ["dens", "המילה הקטנה", 1, 2], ["abr", "פסי גוון", 1, 2], ["lobes", "אונות (0 כפי שעוצב)", 0, 0], ["margin", "שולי נייר", 26, 0], ["fringe", "פרנזים", 49, 0]];
// the carpet feel. "layout": the engine lays the carpet out again (dyed wool changes the recipes); the rest is tied on the page
const FEEL = [["stitches", "תפרים לרוחב (סרוג)", 150, 0, 60, 320], ["halo", "שיער צמר (סרוג)", 0.5, 2, 0, 1], ["strays", "חוטים תועים (סרוג)", 0.3, 2, 0, 1], ["knots", "קשרים לרוחב", 320, 0, 160, 600], ["hand", "יד", 0.5, 2, 0, 1], ["knot_gap", "רווח בין קשרים", 0.2, 2, 0, 0.45], ["pile", "צל ערמה", 0.2, 2, 0, 0.5],
  ["wool_depth", "צבע צמר", 1, 2, 0, 1, "layout"], ["wear", "שחיקה", 0, 2, 0, 1], ["fade", "דהייה", 0, 2, 0, 1]];

const state = {
  word: LANG === "en" ? "ACAB" : "אגאב", shaped: "1", carpet: "kashan", fmt: "post", way: "classic", look: "knotted", seed: 0, guards: "2", knot_shape: "cut",
  props: Object.fromEntries(PROPS.map(([k, , d]) => [k, d])), feel: Object.fromEntries(FEEL.map(([k, , d]) => [k, d])), parts: {}, inks: {}, paper: "#F2EDE1",
};
let CAT = null, PATHS = null;
let KN = null; let G = null, K = null, shownKey = "", wantKey = "";          // the carpet on the sheet (its geometry, and its knots when knotted)
const LAYOUTS = new Map();          // layout key -> prepared geometry, the last twelve
let failedKey = "", inFlight = false, diceWanted = false, frame = 0, workingTimer = 0, lastMs = 0;

// ---------------------------------------------------------------- the engine, in its worker
const worker = new Worker("worker.js");
worker.onerror = (e) => { fail(t("failed") + (e.message || "worker") + (e.filename ? " · " + e.filename.split("/").pop() + ":" + e.lineno : "")); };
const calls = new Map(); let nextId = 1;
const call = (fn, args = [], transfer = []) => new Promise((resolve, reject) => { const id = nextId++; calls.set(id, { resolve, reject }); worker.postMessage({ id, fn, args }, transfer); });
const LOADING = { get python() { return t("python"); }, get numpy() { return t("numpy"); }, get engine() { return t("engine"); } };
worker.onmessage = (e) => {
  const m = e.data;
  if (m.progress) {
    if (m.progress === "ready") { CAT = JSON.parse(m.catalog); pathsReady.then(setup); return; }
    if (m.progress === "failed") { fail(t("failed") + m.error); return; }
    setStatus(LOADING[m.progress] || m.progress, true); return;
  }
  const c = calls.get(m.id); calls.delete(m.id);
  if (m.ok) c.resolve(m.value); else c.reject(new Error(m.error));
};

// ---------------------------------------------------------------- the title, drawn in the Haim font from its own outlines
function lift(ch) { const h = PATHS[ch].h; if (isLatin(ch)) return 0; return ch === "ל" ? -(h - CAP) / 2 : DESC.includes(ch) ? (h - CAP) / 2 : ch === "י" ? -(CAP - h) / 2 : 0; }
function drawTitle(word) {
  const svg = $("title"); let x = 0; const gap = CAP * 0.1, parts = []; const ltr = isLatin([...word][0]);
  for (const ch of [...word]) {                          // right to left: the first letter on the right
    const g = PATHS[ch]; x += g.w / 2;
    parts.push({ ch, x }); x += g.w / 2 + gap;
  }
  const total = x - gap, top = -CAP * 0.62, height = CAP * 1.24;
  svg.setAttribute("viewBox", `0 ${top} ${total} ${height}`);
  svg.innerHTML = parts.map(({ ch, x }) => `<path d="${PATHS[ch].d}" transform="translate(${ltr ? x : total - x} ${lift(ch)})" fill="currentColor"/>`).join("");
}

// ---------------------------------------------------------------- the panel
function radios(el, items, get, set) {
  el.innerHTML = items.map(([k, label]) => `<button type="button" role="radio" data-k="${k}">${label}</button>`).join("");
  const sync = () => el.querySelectorAll("button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.k === String(get()))));
  el.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; set(b.dataset.k); sync(); });
  sync(); return sync;
}
function slider(parent, key, label, value, digits, lo, hi, onInput) {
  const row = document.createElement("label"); row.className = "slider";
  const step = digits === 0 ? 1 : 1 / 10 ** digits;
  row.innerHTML = `<span>${label}</span><input type="range" min="${lo}" max="${hi}" step="${step}" value="${value}"><output>${(+value).toFixed(digits)}</output>`;
  const input = row.querySelector("input"), out = row.querySelector("output");
  input.addEventListener("input", () => { out.textContent = (+input.value).toFixed(digits); onInput(key, +input.value); });
  parent.append(row); return (v) => { input.value = v; out.textContent = (+v).toFixed(digits); };
}
const syncs = {};
let built = false;
function setup() {
  state.inks = { ...CAT.inks }; state.paper = CAT.paper; state.parts = { ...CAT.part_default };
  $("word").value = state.word; build(); once(); feelOn(); update();
}
function build() {
  const L = CAT.limits;
  for (const id of ["carpets", "look", "fmt", "way", "guards", "knot_shape", "shaped", "parts", "props", "feel", "inks"]) { const el = $(id); const fresh = el.cloneNode(false); el.replaceWith(fresh); }
  syncs.carpet = radios($("carpets"), CAT.carpets.map(([k, en, he]) => [k, LANG === "en" ? `${en.split(" · ")[0]}<span class="en">${he}</span>` : `${he}<span class="en">${k === "compose" ? "Composer" : en.split(" ")[0]}</span>`]),
    () => state.carpet, (k) => { state.carpet = k; $("parts-group").hidden = k !== "compose"; update(); });
  $("carpets").querySelectorAll("button").forEach((b) => b.classList.add("choice"));
  syncs.shaped = radios($("shaped"), [["1", t("yes")], ["0", t("no")]], () => state.shaped, (k) => { state.shaped = k; update(); });
  syncs.look = radios($("look"), pick(LOOKS_T), () => state.look, (k) => { state.look = k; feelOn(); update(); });
  syncs.fmt = radios($("fmt"), FMTS, () => state.fmt, (k) => { state.fmt = k; update(); });
  syncs.way = radios($("way"), CAT.ways.map(([k]) => [k, WAY_HE[k] || k]), () => state.way, (k) => { state.way = k; update(); });
  syncs.guards = radios($("guards"), pick(GUARDS_T), () => state.guards, (k) => { state.guards = k; update(); });
  syncs.shape = radios($("knot_shape"), pick(SHAPES_T), () => state.knot_shape, (k) => { state.knot_shape = k; update(); });
  const parts = $("parts");
  for (const [k, choices] of Object.entries(CAT.parts)) {
    const [labelHe, he] = PART_HE[k] || [k, {}]; const label = L2(labelHe, PART_EN[k] || k);
    const l = document.createElement("label"); l.innerHTML = `<span>${label}</span><select>${choices.map(([v, en]) => `<option value="${v}">${LANG === "en" ? en : he[v] || en}</option>`).join("")}</select>`;
    const sel = l.querySelector("select"); sel.value = state.parts[k]; sel.addEventListener("change", () => { state.parts[k] = sel.value; update(); });
    syncs["part_" + k] = () => { sel.value = state.parts[k]; }; parts.append(l);
  }
  for (const [k, label, d, digits] of PROPS) {
    const [lo, hi] = L[k] || [0, 2];
    syncs["prop_" + k] = slider($("props"), k, L2(label, PROP_EN[k]), state.props[k], digits, lo, hi, (key, v) => { state.props[key] = v; update(); });
  }
  for (const [k, label, d, digits, lo, hi] of FEEL) syncs["feel_" + k] = slider($("feel"), k, L2(label, PROP_EN[k]), state.feel[k], digits, lo, hi, (key, v) => { state.feel[key] = v; update(); });
  const inks = $("inks");
  for (const [k, nhe, nen] of [["yellow", "צהוב", "Yellow"], ["pink", "ורוד", "Pink"], ["aqua", "תכלת", "Aqua"], ["blue", "כחול", "Blue"], ["paper", "נייר", "Paper"]]) {
    const name = L2(nhe, nen);
    const l = document.createElement("label"); l.className = "ink";
    l.innerHTML = `<input type="color" value="${(k === "paper" ? state.paper : state.inks[k]).toLowerCase()}" aria-label="${name}"><span>${name}</span>`;
    const input = l.querySelector("input");
    input.addEventListener("input", () => { if (k === "paper") state.paper = input.value.toUpperCase(); else state.inks[k] = input.value.toUpperCase(); update(); });
    syncs["ink_" + k] = () => { input.value = (k === "paper" ? state.paper : state.inks[k]).toLowerCase(); }; inks.append(l);
  }
  statics(); $("parts-group").hidden = state.carpet !== "compose";
}
function statics() {
  const html = document.documentElement; html.lang = LANG; html.dir = LANG === "en" ? "ltr" : "rtl"; document.title = L2("שטיחים · חיים", "Haim Carpets");
  document.querySelectorAll("[data-t]").forEach((e) => { e.textContent = t(e.dataset.t); });
  document.querySelectorAll("[data-ta]").forEach((e) => e.setAttribute("aria-label", t(e.dataset.ta)));
  document.querySelectorAll("[data-tt]").forEach((e) => e.setAttribute("title", t(e.dataset.tt)));
  $("png-width").setAttribute("aria-label", t("pngw")); $("lang").textContent = LANG === "en" ? "עברית" : "English"; $("lang").lang = LANG === "en" ? "he" : "en";
  if (PATHS) drawTitle(t("title")); if (G) show(G, shownKey);
}
function once() {
  if (built) return; built = true;
  $("lang").addEventListener("click", () => {
    LANG = LANG === "en" ? "he" : "en"; try { localStorage.haimLang = LANG; } catch {}
    if (CAT) { build(); feelOn(); update(); } else statics();
  });
  $("reset-inks").addEventListener("click", () => { state.inks = { ...CAT.inks }; state.paper = CAT.paper; Object.keys(syncs).filter((s) => s.startsWith("ink_")).forEach((s) => syncs[s]()); update(); });
  $("reset-props").addEventListener("click", () => { for (const [k, , d] of PROPS) { state.props[k] = d; syncs["prop_" + k](d); } state.guards = "2"; syncs.guards(); update(); });
  $("word").addEventListener("input", () => { state.word = $("word").value.trim().toUpperCase(); update(); });
  $("seed").addEventListener("input", () => { state.seed = Math.max(0, parseInt($("seed").value, 10) || 0); update(); });
  $("dice").addEventListener("click", () => { diceWanted = true; update(); });
  $("riso").addEventListener("click", () => risoShow(!risoOpen)); $("riso-close").addEventListener("click", () => risoShow(false));
  addEventListener("keydown", (e) => { if (e.key === "Escape" && risoOpen) risoShow(false); });
  $("export-svg").addEventListener("click", exportSvg);
  $("export-png").addEventListener("click", exportPng);
  $("zoom").addEventListener("click", () => { const z = $("zoom").getAttribute("aria-pressed") !== "true"; $("zoom").setAttribute("aria-pressed", String(z)); place(); });
}
function feelOn() {
  const woven = state.look !== "print"; $("feel-group").classList.toggle("off", !woven); $("feel-group").open = woven;
  $("export-hint").textContent = state.look === "knit" ? t("pngonly") : t(state.look === "knotted" ? "svgk" : "svgf");
}

// ---------------------------------------------------------------- what the engine is asked: the layout only
function wordError(w) {
  const n = [...w].length;
  if (n < 2 || n > 10) return t("len");
  const missing = [...w].filter((c) => !PATHS[c]);
  if (missing.length) return t("nofont") + [...new Set(missing)].join(" ");
  return new Set([...w].map(isLatin)).size > 1 ? t("mix") : "";
}
function layoutRequest() {
  const look = state.look === "knit" ? "knotted" : state.look;          // knit is read from the same wool colours as knotted
  const r = { carpet: state.carpet, word: state.word, shaped: state.shaped === "1", fmt: state.fmt, way: state.way, seed: state.seed, look, guards: +state.guards, ...state.props };
  r.lobes = Math.round(r.lobes);
  if (look === "knotted") Object.assign(r, { knots: 320, wool_depth: state.feel.wool_depth });          // the layout knows only that it is knotted, not how finely
  if (state.carpet === "compose") r.parts = { ...state.parts };
  return r;
}
const keyOf = (r) => JSON.stringify(r);
const feelNow = () => ({ hand: state.feel.hand, knot_gap: state.feel.knot_gap, knot_shape: state.knot_shape, pile: state.feel.pile, wear: state.feel.wear, fade: state.feel.fade });
const knotsNow = () => Math.min(640, Math.max(120, Math.round(state.feel.knots)));

// ---------------------------------------------------------------- one update per frame, whatever changed
// a frame when the page is on screen; a timer as well, so a page in the background (where frames stop) still answers
function update() {
  if (frame) return;
  const run = () => { if (!frame) return; cancelAnimationFrame(frame.raf); clearTimeout(frame.timer); frame = 0; render(); };
  frame = { raf: requestAnimationFrame(run), timer: setTimeout(run, 120) };
}
async function render() {
  const err = wordError(state.word);
  $("word").classList.toggle("bad", !!err); $("word-hint").classList.toggle("err", !!err); $("word-hint").textContent = err || t("hint"); $("word").dir = state.word && isLatin([...state.word][0]) ? "ltr" : "rtl";
  if (err) return;
  const req = layoutRequest(), key = keyOf(req); wantKey = key;
  if (key === failedKey && !diceWanted) { redraw(); return; }
  if (diceWanted || !LAYOUTS.has(key)) { layout(req, key); redraw(); return; }          // the engine works; the sheet keeps the last carpet (in the new inks) until it answers
  touch(key); await show(LAYOUTS.get(key), key);
}
function touch(key) { const g = LAYOUTS.get(key); LAYOUTS.delete(key); LAYOUTS.set(key, g); }
// ask the engine for a layout. one at a time; when it answers, whatever is wanted by then is asked next (the latest wins)
async function layout(req, key) {
  if (inFlight) return; inFlight = true; const dice = diceWanted; diceWanted = false; const t0 = performance.now();
  clearTimeout(workingTimer); workingTimer = setTimeout(() => $("sheet").classList.add("working"), 260);
  setStatus(t("laying"), true); $("error").hidden = true;
  try {
    const r = dice ? { ...req, dice: true, dice_carpet: $("dice-carpet").checked, dice_colours: $("dice-way").checked, dice_proportions: $("dice-prop").checked, dice_seed: Math.floor(Math.random() * 2 ** 31) } : req;
    const res = await call("geometry", [r]);
    if (!res.meta.ok) { failedKey = key; $("word-hint").textContent = res.meta.error; $("word-hint").classList.add("err"); return; }
    const g = prepare(res); g.reads = new Map(); g.ties = new Map(); g.layoutMs = performance.now() - t0;
    if (dice) { takeDice(res.meta.settings); key = keyOf(layoutRequest()); }
    LAYOUTS.set(key, g); if (LAYOUTS.size > 12) LAYOUTS.delete(LAYOUTS.keys().next().value);
  } catch (e) { failedKey = key; fail(e.message); }
  finally {
    inFlight = false; clearTimeout(workingTimer); $("sheet").classList.remove("working", "loading"); update();
  }
}
function takeDice(st) {
  Object.assign(state, { carpet: st.carpet, way: st.way, seed: st.seed });
  for (const [k] of PROPS) if (st[k] !== undefined) { state.props[k] = st[k]; syncs["prop_" + k](st[k]); }
  if (st.guards !== undefined) state.guards = String(st.guards);
  if (st.parts) { state.parts = { ...st.parts }; Object.keys(st.parts).forEach((k) => syncs["part_" + k] && syncs["part_" + k]()); }
  $("seed").value = st.seed; syncs.carpet(); syncs.way(); syncs.guards(); $("parts-group").hidden = state.carpet !== "compose";
}

// ---------------------------------------------------------------- the carpet on the sheet
async function show(g, key) {
  const t0 = performance.now(), fresh = key !== shownKey;
  if (state.look === "knotted") {
    const nx = knotsNow();
    if (!g.reads.has(nx)) g.reads.set(nx, readKnots(g, nx));          // the knots read once for every count, then kept
    if (!g.ties.has(nx)) g.ties.set(nx, call("tie_inputs", [{ nx, width: g.meta.width, height: g.meta.height, box: g.meta.box, fringe: g.meta.fringe, seed: g.meta.seed }]));
    const R = await g.ties.get(nx);
    if (wantKey !== key || knotsNow() !== nx) { update(); return; }          // something else is wanted by now
    K = tie(g, g.reads.get(nx), R, feelNow()); KN = null;
  } else if (state.look === "knit") {
    const nx = Math.round(state.feel.stitches), ny = Math.round(nx * g.meta.height / g.meta.width);
    if (!g.reads.has(nx)) g.reads.set(nx, readKnots(g, nx));
    KN = knitColours(g, g.reads.get(nx), nx, ny, state.inks, state.paper); K = null;
  } else { K = null; KN = null; }
  G = g; shownKey = key; drawStage(); lastMs = performance.now() - t0;
  const c_ = CAT.carpets.find((c) => c[0] === state.carpet); const name = LANG === "en" ? c_[1].split(" · ")[0] : c_[2];
  const note = K ? `${K.meta.count.toLocaleString("en-US")} ${t("knots")} · ${K.nx}×${K.ny}` : KN ? `${(KN.nx * KN.ny).toLocaleString("en-US")} ${t("stitches")} · ${KN.nx}×${KN.ny}` : `${G.meta.pieces.toLocaleString("en-US")} ${t("pieces")}`;
  $("facts").textContent = `${name} · ${state.word} · ${WAY_HE[state.way]} · ${t("seedw")} ${state.seed} · ${note}`;
  setStatus(fresh ? `${t("ready")} · ${(((G.layoutMs || 0) + lastMs) / 1000).toFixed(1)} ${t("s")}` : `${t("live")} · ${Math.max(1, Math.round(lastMs))} ${t("ms")}`, false);
  $("export-png").disabled = false; $("export-svg").disabled = !!KN;
  if (fresh) settle();
}
function redraw() { if (G) drawStage(); }
// the carpet on a canvas of w x h pixels, in whichever look is on
function paint(ctx, w, h) {
  const W = G.meta.width;
  if (KN) drawKnit(ctx, w, h, KN, state.paper, { halo: state.feel.halo, strays: state.feel.strays, seed: state.seed + 1 });
  else if (K) drawKnots(ctx, w / W, K, state.inks, state.paper); else drawFlat(ctx, w / W, G, state.inks, state.paper);
}

// ---------------------------------------------------------------- the riso press, on the same page
// RISO PRESS (riso/index.html, the press of ormitus.com/risomitus) runs in a frame of this page. Its source is a canvas
// of the carpet drawn here at 1600 px; every redraw of the carpet redraws it and tells the press to print again.
const RISO_W = 1600; let risoSrc = null, risoOpen = false;
let risoReady = false;
function risoPress() { return risoReady; }
async function risoFeed() {
  if (!risoOpen || !G || !risoReady) return;
  const W = G.meta.width, H = G.meta.height; risoSrc = risoSrc || document.createElement("canvas");
  const h = Math.round(RISO_W * H / W); if (risoSrc.width !== RISO_W || risoSrc.height !== h) { risoSrc.width = RISO_W; risoSrc.height = h; }
  paint(risoSrc.getContext("2d"), RISO_W, h);
  const bmp = await createImageBitmap(risoSrc);
  $("riso-frame").contentWindow.postMessage({ haim: "src", bmp, paper: state.paper, inks: ["pink", "yellow", "aqua", "blue"].map((k) => state.inks[k]) }, "*", [bmp]);
}
addEventListener("message", async (e) => {          // the press asks: ready, or a file to save (a frame inside a frame cannot save one itself)
  const fr = $("riso-frame"); if (!fr || e.source !== fr.contentWindow) return; const m = e.data || {};
  if (m.haim === "ready") { risoReady = true; risoFeed(); setTimeout(risoFeed, 700); setTimeout(risoFeed, 2000); }
  if (m.haim === "save") {
    const reply = (ok, error) => fr.contentWindow.postMessage({ haim: "saved", id: m.id, ok, error }, "*");
    if (DL) DL.save({ filename: m.filename, data: m.data }).then(() => reply(true), (er) => reply(false, { code: er?.code || "unavailable", message: er?.message || "" }));
    else { download(m.data instanceof Blob ? m.data : new Blob([m.data]), m.filename); reply(true); }
  }
});
function risoShow(on) {
  risoOpen = on; $("riso-layer").hidden = !on; $("riso").setAttribute("aria-pressed", String(on));
  if (!on) return; const fr = $("riso-frame");
  if (!fr.src) fr.src = "riso/index.html?embed=1"; else risoFeed();
}
function drawStage() {
  const cv = $("canvas"), r = $("sheet").getBoundingClientRect(), W = G.meta.width, H = G.meta.height;
  place();
  const dpr = Math.min(window.devicePixelRatio || 1, 2), w = Math.max(1, Math.min(4096, Math.round(r.width * dpr))), h = Math.round(w * H / W);
  if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  paint(cv.getContext("2d"), w, h);
  cv.hidden = false; $("riso").disabled = false; if (risoOpen) risoFeed();
}
function place() {
  // before the first carpet: a sheet of the post format, so the loading state has a place
  const res = G ? G.meta : { width: 1080, height: 1350 }; const wrap = $("sheet-wrap"), cs = getComputedStyle(wrap);
  const aw = wrap.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight), ah = wrap.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
  let w = Math.min(aw, ah * res.width / res.height); if ($("zoom").getAttribute("aria-pressed") === "true") w *= 2.5;
  const sheet = $("sheet"), changed = Math.abs(sheet.offsetWidth - w) > 1;
  sheet.style.width = `${Math.round(w)}px`; sheet.style.height = `${Math.round(w * res.height / res.width)}px`;
  if (changed && G) update();
}
function settle() { const s = $("sheet"); s.classList.remove("settle"); void s.offsetWidth; s.classList.add("settle"); }

// ---------------------------------------------------------------- export
function fileName(ext) { return `${state.carpet}_${state.word}_${state.way}_${state.seed}${K ? "_knotted" : KN ? "_knit" : ""}.${ext}`; }
// on a Claude page a file is offered through the page's downloads capability (the viewer confirms); served locally, the browser saves it
let DL = null; try { window.claude?.use?.("downloads").then((d) => { DL = d; }, () => {}); } catch {}
function download(blob, name) {
  if (DL) { DL.save({ filename: name, data: blob }).then(() => setStatus(t(name.endsWith(".svg") ? "svgsaved" : "pngsaved"), false), (e) => { if (e?.code !== "declined") fail(e?.message || String(e)); else setStatus(t("ready"), false); }); return; }
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
function exportSvgText() { return K ? knotSvg(K, state.inks, state.paper) : flatSvg(G, state.inks, state.paper); }
function exportSvg() {
  setStatus(t("writing"), true);
  try { download(new Blob([exportSvgText()], { type: "image/svg+xml" }), fileName("svg")); setStatus(t("svgsaved"), false); }
  catch (e) { fail(e.message); }
}
function exportPng() {
  const W = G.meta.width, H = G.meta.height, w = +$("png-width").value, cv = document.createElement("canvas"); cv.width = w; cv.height = Math.round(w * H / W);
  setStatus(t("drawing"), true); paint(cv.getContext("2d"), cv.width, cv.height);
  cv.toBlob((b) => { download(b, fileName("png")); setStatus(t("pngsaved"), false); }, "image/png");
}

// ---------------------------------------------------------------- status
function setStatus(text, busy) { const s = $("status"); s.textContent = text; s.classList.toggle("busy", !!busy); }
function fail(msg) { setStatus(t("stopped"), false); const e = $("error"); e.textContent = msg; e.hidden = false; }

async function loadPaths() { const r = await fetch("py/haim_paths.json"); PATHS = await r.json(); statics(); }
const pathsReady = loadPaths();
new ResizeObserver(() => place()).observe($("sheet-wrap")); place();          // the sheet has its place from the first moment, before the engine is ready
window.haimDebug = {          // for the tests (test.html)
  call, state, update, setChunk, prepare, readKnots, tie, drawFlat, drawKnots, flatSvg, knotSvg, tint, exportSvgText, LAYOUTS,
  risoShow, risoPress, get KN() { return KN; }, get G() { return G; }, get K() { return K; }, get shownKey() { return shownKey; }, get lastMs() { return lastMs; }, get busy() { return inFlight || !!frame; },
  get settled() { return !inFlight && !frame && shownKey === wantKey; },
};
