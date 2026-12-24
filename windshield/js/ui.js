// Everything outside the canvas: the bar over the headliner, the forecast sheet,
// city search and the preview switches. Plain DOM, Hebrew, right to left.

import { iconSvg } from './icons.js';
import { describe, windName } from './weather.js';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const deg = (t) => (t == null || Number.isNaN(t) ? '--' : Math.round(t) + '°');
const hhmm = (iso) => (iso ? iso.slice(11, 16) : '--:--');

export const SIM_WEATHER = [
  ['clear', 'בהיר', 'sun'], ['partly', 'מעונן חלקית', 'partly'], ['overcast', 'מעונן', 'cloud'], ['drizzle', 'טפטוף', 'drizzle'],
  ['rain', 'גשם', 'rain'], ['storm', 'סופת רעמים', 'storm'], ['snow', 'שלג', 'snow'], ['fog', 'ערפל', 'fog'],
];
export const SIM_TIME = [['day', 'צהריים', 'sun'], ['sunset', 'שקיעה', 'sunset'], ['night', 'לילה', 'moon']];

function uvWord(uv) {
  if (uv == null) return '';
  if (uv < 3) return 'נמוכה';
  if (uv < 6) return 'בינונית';
  if (uv < 8) return 'גבוהה';
  if (uv < 11) return 'גבוהה מאוד';
  return 'קיצונית';
}

function dayName(dateStr, i) {
  if (i === 0) return 'היום';
  if (i === 1) return 'מחר';
  return new Date(dateStr + 'T12:00:00').toLocaleDateString('he-IL', { weekday: 'long' });
}

export function createUI(on) {
  const sheet = $('sheet');
  const el = {
    place: $('place-btn'), placeName: $('place-name'), nowTemp: $('now-temp'), nowLabel: $('now-label'),
    notice: $('notice'), open: $('open-forecast'), close: $('sheet-close'), refresh: $('refresh'),
    title: $('sheet-title'), now: $('now'), status: $('status'), hours: $('hours'), days: $('days'),
    details: $('details'), form: $('search-form'), q: $('q'), msg: $('search-msg'), results: $('results'),
    gps: $('use-gps'), simW: $('sim-weather'), simT: $('sim-time'), simReset: $('sim-reset'),
    updated: $('updated'), view: $('view'),
  };

  // icons declared in the markup
  document.querySelectorAll('[data-icon]').forEach((n) => { n.innerHTML = iconSvg(n.dataset.icon); });

  // ---- sheet open / close ----
  let opener = null;
  function openSheet(focusSearch) {
    if (sheet.open) return;
    opener = document.activeElement;
    sheet.classList.remove('closing');
    if (sheet.showModal) sheet.showModal(); else sheet.setAttribute('open', '');
    const body = sheet.querySelector('.sheet-body');
    if (focusSearch) {
      $('h-place').scrollIntoView({ block: 'start' });
      el.q.focus({ preventScroll: true });
    } else {
      body.scrollTop = 0;
      el.close.focus({ preventScroll: true });
    }
  }
  function closeSheet() {
    if (!sheet.open || sheet.classList.contains('closing')) return;
    sheet.classList.add('closing');
    const done = () => {
      sheet.classList.remove('closing');
      if (sheet.close) sheet.close(); else sheet.removeAttribute('open');
      if (opener && opener.focus) opener.focus({ preventScroll: true });
    };
    let fired = false;
    const once = () => { if (!fired) { fired = true; done(); } };
    sheet.addEventListener('animationend', once, { once: true });
    setTimeout(once, 320);
  }
  el.open.addEventListener('click', () => openSheet(false));
  el.place.addEventListener('click', () => openSheet(true));
  el.close.addEventListener('click', closeSheet);
  sheet.addEventListener('cancel', (e) => { e.preventDefault(); closeSheet(); });
  sheet.addEventListener('click', (e) => { if (e.target === sheet) closeSheet(); });   // tap on the dimmed road

  // pull the header down to close
  const head = sheet.querySelector('.sheet-head');
  let drag = null;
  head.addEventListener('pointerdown', (e) => {
    if (e.target.closest('button')) return;
    drag = { y: e.clientY, dy: 0 };
    head.setPointerCapture(e.pointerId);
  });
  head.addEventListener('pointermove', (e) => {
    if (!drag) return;
    drag.dy = Math.max(0, e.clientY - drag.y);
    sheet.style.transform = `translateY(${drag.dy}px)`;
    sheet.style.animation = 'none';
  });
  const endDrag = () => {
    if (!drag) return;
    const far = drag.dy > 90;
    drag = null;
    sheet.style.transform = '';
    sheet.style.animation = '';
    if (far) closeSheet();
  };
  head.addEventListener('pointerup', endDrag);
  head.addEventListener('pointercancel', endDrag);

  el.refresh.addEventListener('click', () => on.refresh());

  // ---- search ----
  let timer = 0;
  const submit = () => {
    clearTimeout(timer);
    const q = el.q.value.trim();
    if (q.length < 2) { setSearch({ state: 'idle' }); return; }
    on.search(q);
  };
  el.form.addEventListener('submit', (e) => { e.preventDefault(); submit(); });
  el.q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(submit, 380); });
  el.results.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-i]');
    if (!b) return;
    on.pick(Number(b.dataset.i));
    el.q.value = '';
    setSearch({ state: 'idle' });
    closeSheet();
  });
  el.gps.addEventListener('click', () => on.gps());

  function setSearch(s) {
    const show = (text) => { el.msg.hidden = !text; el.msg.textContent = text || ''; };
    if (s.state === 'idle') { show(''); el.results.innerHTML = ''; return; }
    if (s.state === 'loading') { show('מחפש…'); return; }
    if (s.state === 'error') { show('החיפוש לא הצליח. כדאי לבדוק את החיבור ולנסות שוב.'); el.results.innerHTML = ''; return; }
    if (!s.items.length) { show('לא מצאנו מקום בשם הזה. אפשר לנסות כתיב אחר או שם באנגלית.'); el.results.innerHTML = ''; return; }
    show('');
    el.results.innerHTML = s.items.map((p, i) => `<li><button type="button" data-i="${i}"><span class="r-name">${esc(p.name)}</span>${p.region ? `<span class="r-region">${esc(p.region)}</span>` : ''}</button></li>`).join('');
  }

  function setGps(s) {
    el.gps.disabled = s === 'loading';
    el.gps.lastElementChild.textContent = s === 'loading' ? 'מאתר מיקום…' : 'המיקום שלי';
  }

  // ---- preview switches ----
  el.simW.innerHTML = SIM_WEATHER.map(([k, label, icon]) => `<button type="button" class="chip" data-k="${k}" aria-pressed="false">${iconSvg(icon)}<span>${label}</span></button>`).join('');
  el.simT.innerHTML = SIM_TIME.map(([k, label, icon]) => `<button type="button" class="chip" data-k="${k}" aria-pressed="false">${iconSvg(icon)}<span>${label}</span></button>`).join('');
  el.simW.addEventListener('click', (e) => { const b = e.target.closest('.chip'); if (b) on.sim({ preset: b.getAttribute('aria-pressed') === 'true' ? null : b.dataset.k }); });
  el.simT.addEventListener('click', (e) => { const b = e.target.closest('.chip'); if (b) on.sim({ tod: b.getAttribute('aria-pressed') === 'true' ? null : b.dataset.k }); });
  el.simReset.addEventListener('click', () => on.sim({ preset: null, tod: null }));

  // ---- rendering ----
  function skeleton() {
    el.now.innerHTML = '<span class="skel" style="width:120px;height:72px"></span><div><span class="skel" style="width:140px;height:22px"></span><span class="skel" style="width:190px;height:16px;margin-top:10px"></span></div>';
    el.hours.innerHTML = Array.from({ length: 7 }, () => '<li><span class="skel" style="width:34px;height:13px"></span><span class="skel" style="width:24px;height:24px"></span><span class="skel" style="width:30px;height:20px"></span></li>').join('');
    el.days.innerHTML = Array.from({ length: 5 }, () => '<li><span class="skel" style="width:70px;height:16px"></span><span></span><span></span><span></span><span class="skel" style="height:5px"></span><span></span></li>').join('');
    el.details.innerHTML = '';
  }

  function render(app, v) {
    const f = app.forecast;
    el.placeName.textContent = app.place.name;
    el.title.textContent = 'תחזית · ' + app.place.name;
    el.nowTemp.textContent = v.ready ? deg(v.temp) : '--';
    el.nowLabel.textContent = v.ready ? v.label : (app.status === 'error' ? 'אין נתונים' : 'טוען נתונים');
    el.view.setAttribute('aria-label', v.ready
      ? `מבט מכיסא הנהג דרך השמשה: ${v.label}, ${Math.round(v.temp)} מעלות, ${app.place.name}`
      : 'מבט מכיסא הנהג דרך השמשה הקדמית');
    document.title = v.ready ? `${deg(v.temp)} ${app.place.name} · שמשה` : 'שמשה · מזג האוויר מתוך האוטו';

    el.refresh.setAttribute('aria-busy', app.status === 'loading' || app.status === 'refreshing' ? 'true' : 'false');

    // preview state
    const sim = app.sim;
    el.simW.querySelectorAll('.chip').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.k === sim.preset)));
    el.simT.querySelectorAll('.chip').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.k === sim.tod)));
    const simOn = !!(sim.preset || sim.tod);
    el.simReset.hidden = !simOn;

    // the strip under the top bar: preview mode, or a problem the person can act on
    let notice = '';
    if (simOn && !app.quiet) notice = `<p>תצוגה מקדימה, לא מזג האוויר האמיתי</p><button type="button" class="btn" data-act="real">חזרה</button>`;
    else if (simOn) notice = '';
    else if (app.status === 'error' && !f) notice = `<p>${app.error === 'offline' ? 'אין חיבור לרשת.' : 'לא הצלחנו לטעון את מזג האוויר.'}</p><button type="button" class="btn" data-act="retry">לנסות שוב</button>`;
    else if (app.gpsError) notice = `<p>${app.gpsError === 'denied' ? 'אין הרשאה למיקום. אפשר לחפש עיר במקום.' : 'לא הצלחנו לאתר את המיקום. אפשר לחפש עיר במקום.'}</p><button type="button" class="btn" data-act="dismiss">הבנתי</button>`;
    if (el.notice.dataset.html !== notice) { el.notice.dataset.html = notice; el.notice.innerHTML = notice; }
    el.notice.hidden = !notice;

    // the sheet
    const noData = !f && app.status === 'error';
    for (const id of ['h-hours', 'h-days', 'h-details']) $(id).parentElement.hidden = noData;
    el.now.hidden = noData;
    if (!f) {
      if (app.status === 'error') {
        el.now.innerHTML = '';
        el.hours.innerHTML = ''; el.days.innerHTML = ''; el.details.innerHTML = '';
      } else skeleton();
    } else {
      const c = f.current;
      const d0 = f.daily[0] || {};
      const real = describe(c.code, c.isDay);
      el.now.innerHTML = `<div class="big">${deg(c.temp)}</div><div>
        <p class="cond">${iconSvg(real.icon)}<span>${esc(real.label)}</span></p>
        <p class="sub">מרגיש כמו <span class="num">${deg(c.feels)}</span> · בין <span class="num">${deg(d0.min)}</span> ל־<span class="num">${deg(d0.max)}</span></p>
        ${simOn ? '<p class="demo">על השמשה מוצגת עכשיו תצוגה מקדימה</p>' : ''}</div>`;

      el.hours.innerHTML = f.hourly.map((h, i) => {
        const d = describe(h.code, h.isDay);
        const pop = h.pop != null && h.pop >= 20 ? h.pop + '%' : '';
        return `<li><span class="t ${i ? 'num' : ''}">${i ? hhmm(h.time) : 'עכשיו'}</span>${iconSvg(d.icon)}<span class="sr-only">${esc(d.label)}</span><span class="v">${deg(h.temp)}</span><span class="p">${pop}</span></li>`;
      }).join('');

      const lo = Math.min(...f.daily.map((d) => d.min)), hi = Math.max(...f.daily.map((d) => d.max));
      const span = Math.max(hi - lo, 1);
      el.days.innerHTML = f.daily.map((d, i) => {
        const w = describe(d.code, true);
        const a = ((d.min - lo) / span) * 100, b = ((hi - d.max) / span) * 100;
        const pop = d.pop != null && d.pop >= 20 ? d.pop + '%' : '';
        return `<li><span class="d">${dayName(d.date, i)}</span>${iconSvg(w.icon)}<span class="p">${pop}</span><span class="lo">${deg(d.min)}</span><span class="bar" aria-hidden="true"><i style="inset-inline-start:${a.toFixed(1)}%;inset-inline-end:${b.toFixed(1)}%"></i></span><span class="hi">${deg(d.max)}</span><span class="sr-only">${esc(w.label)}</span></li>`;
      }).join('');

      const row = (icon, label, value, sub) => `<div>${iconSvg(icon)}<div><dt>${label}</dt><dd>${value}${sub ? `<small>${sub}</small>` : ''}</dd></div></div>`;
      const windSub = [windName(c.windDir) ? 'מכיוון ' + windName(c.windDir) : '', c.gusts != null ? `משבים עד <span class="num">${Math.round(c.gusts)}</span>` : ''].filter(Boolean).join(' · ');
      const rows = [
        row('wind', 'רוח', `<span class="num">${Math.round(c.wind)}</span> קמ״ש`, windSub),
        row('drop', 'לחות', `<span class="num">${Math.round(c.humidity ?? 0)}%</span>`),
        row('umbrella', 'סיכוי למשקעים היום', `<span class="num">${d0.pop != null ? d0.pop + '%' : '--'}</span>`),
        row('uv', 'קרינת UV', `<span class="num">${d0.uv != null ? Math.round(d0.uv) : '--'}</span>`, uvWord(d0.uv)),
        row('gauge', 'לחץ אוויר', `<span class="num">${c.pressure != null ? Math.round(c.pressure) : '--'}</span> hPa`),
      ];
      if (c.visibility != null) rows.push(row('eye', 'ראות', c.visibility >= 1000 ? `<span class="num">${Math.round(c.visibility / 1000)}</span> ק״מ` : `<span class="num">${Math.round(c.visibility / 10) * 10}</span> מ׳`));
      rows.push(row('sunrise', 'זריחה', `<span class="num">${hhmm(d0.sunrise)}</span>`));
      rows.push(row('sunset', 'שקיעה', `<span class="num">${hhmm(d0.sunset)}</span>`));
      el.details.innerHTML = rows.join('');
    }

    let status = '';
    if (app.status === 'error' && f) status = `<p>לא הצלחנו לעדכן. מוצגים נתונים מהשעה <span class="num">${new Date(f.fetchedAt).toLocaleTimeString('he-IL', { hour: '2-digit', minute: '2-digit' })}</span>.</p><button type="button" class="btn" data-act="retry">לנסות שוב</button>`;
    else if (app.status === 'error') status = `<p>${app.error === 'offline' ? 'אין חיבור לרשת, ולכן אין תחזית להציג.' : 'השירות לא החזיר נתונים. זה בדרך כלל זמני.'}</p><button type="button" class="btn" data-act="retry">לנסות שוב</button>`;
    if (el.status.dataset.html !== status) { el.status.dataset.html = status; el.status.innerHTML = status; }
    el.status.hidden = !status;

    el.updated.textContent = f ? 'עודכן ב־' + new Date(f.fetchedAt).toLocaleTimeString('he-IL', { hour: '2-digit', minute: '2-digit' }) + '.' : '';
  }

  const act = (e) => {
    const b = e.target.closest('button[data-act]');
    if (!b) return;
    if (b.dataset.act === 'retry') on.refresh();
    if (b.dataset.act === 'real') on.sim({ preset: null, tod: null });
    if (b.dataset.act === 'dismiss') on.dismiss();
  };
  el.notice.addEventListener('click', act);
  el.status.addEventListener('click', act);

  return { render, setSearch, setGps, openSheet, closeSheet };
}
