// Weather data from Open-Meteo (no key), plus city search and the translation from
// "what the forecast says" to "what the scene should look like".

import { sunElevationSin, moonPhase } from './sun.js';

const FORECAST = 'https://api.open-meteo.com/v1/forecast';
const GEOCODE = 'https://geocoding-api.open-meteo.com/v1/search';
const REVERSE = 'https://api.bigdatacloud.net/data/reverse-geocode-client';

export const DEFAULT_PLACE = { name: 'תל אביב', region: 'ישראל', lat: 32.0853, lon: 34.7818 };

const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

// WMO weather codes -> Hebrew label, icon and the scene preset family
const CODES = {
  0: ['בהיר', 'sun', 'clear'],
  1: ['בהיר ברובו', 'sun', 'clear'],
  2: ['מעונן חלקית', 'partly', 'partly'],
  3: ['מעונן', 'cloud', 'overcast'],
  45: ['ערפל', 'fog', 'fog'],
  48: ['ערפל קפוא', 'fog', 'fog'],
  51: ['טפטוף קל', 'drizzle', 'drizzle'],
  53: ['טפטוף', 'drizzle', 'drizzle'],
  55: ['טפטוף חזק', 'drizzle', 'drizzle'],
  56: ['טפטוף קפוא', 'drizzle', 'drizzle'],
  57: ['טפטוף קפוא', 'drizzle', 'drizzle'],
  61: ['גשם קל', 'rain', 'rain'],
  63: ['גשם', 'rain', 'rain'],
  65: ['גשם כבד', 'rain', 'rain'],
  66: ['גשם קפוא', 'rain', 'rain'],
  67: ['גשם קפוא', 'rain', 'rain'],
  71: ['שלג קל', 'snow', 'snow'],
  73: ['שלג', 'snow', 'snow'],
  75: ['שלג כבד', 'snow', 'snow'],
  77: ['גרגירי שלג', 'snow', 'snow'],
  80: ['ממטרים קלים', 'rain', 'rain'],
  81: ['ממטרים', 'rain', 'rain'],
  82: ['ממטרים עזים', 'rain', 'rain'],
  85: ['ממטרי שלג', 'snow', 'snow'],
  86: ['ממטרי שלג כבדים', 'snow', 'snow'],
  95: ['סופת רעמים', 'storm', 'storm'],
  96: ['סופת רעמים וברד', 'storm', 'storm'],
  99: ['סופת רעמים וברד', 'storm', 'storm'],
};

export function describe(code, isDay = true) {
  const c = CODES[code] || CODES[3];
  let icon = c[1];
  if (!isDay) {
    if (icon === 'sun') icon = 'moon';
    else if (icon === 'partly') icon = 'partlyNight';
  }
  return { label: c[0], icon, kind: c[2] };
}

const RAIN = { 51: 0.16, 53: 0.24, 55: 0.32, 56: 0.20, 57: 0.30, 61: 0.38, 63: 0.62, 65: 0.90, 66: 0.42, 67: 0.80, 80: 0.45, 81: 0.70, 82: 1.0, 95: 0.92, 96: 1.0, 99: 1.0 };
const SNOW = { 71: 0.40, 73: 0.70, 75: 1.0, 77: 0.35, 85: 0.60, 86: 0.95 };

// What the scene should show for the current conditions.
export function toScene(cur, place, now = new Date()) {
  const code = cur.code;
  let rain = RAIN[code] || 0;
  const snow = SNOW[code] || 0;
  if (rain > 0 && cur.precip != null) rain = clamp(rain * 0.75 + Math.min(cur.precip, 8) / 8 * 0.4, 0.12, 1);
  const thunder = code >= 95 ? 1 : 0;
  let cloud = cur.cloud != null ? cur.cloud / 100 : 0.3;
  if (code === 0) cloud = Math.min(cloud, 0.12);
  if (code === 1) cloud = clamp(cloud, 0.10, 0.28);
  if (code === 2) cloud = clamp(cloud, 0.32, 0.68);
  if (code === 3) cloud = Math.max(cloud, 0.92);
  if (rain > 0 || snow > 0) cloud = Math.max(cloud, 0.96);
  let fog = 0;
  if (code === 45 || code === 48) fog = 0.78;
  else if (cur.visibility != null) fog = clamp((6000 - cur.visibility) / 6000, 0, 1) * 0.55;
  if (fog > 0.4) cloud = Math.max(cloud, 0.9);
  let storm = 0.05 * cloud;
  if (code === 3) storm = 0.10;
  if (rain > 0) storm = clamp(0.15 + rain * 0.65, 0, 1);
  if (snow > 0) storm = 0.22;
  if (thunder) storm = 1;
  const snowCover = (cur.snowDepth != null && cur.snowDepth > 0.02) || snow > 0 ? 1 : 0;
  return {
    cloud, storm, fog: Math.max(fog, rain * 0.14, snow * 0.13), rain, snow,
    wind: clamp((cur.wind || 0) / 60, 0.05, 1),
    snowCover, thunder,
    wetGround: fog > 0.5 ? 0.5 : (cur.precip > 0 ? 0.6 : 0),
    tempC: cur.temp, humidity: clamp((cur.humidity ?? 50) / 100, 0, 1),
    sunElevation: sunElevationSin(now, place.lat, place.lon),
    moonPhase: moonPhase(now),
  };
}

async function getJson(url, signal) {
  const res = await fetch(url, { signal });
  if (!res.ok) throw new Error('HTTP ' + res.status);
  return res.json();
}

const CURRENT_FULL = 'temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,cloud_cover,pressure_msl,wind_speed_10m,wind_direction_10m,wind_gusts_10m,visibility,snow_depth';
const CURRENT_BASIC = 'temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,cloud_cover,pressure_msl,wind_speed_10m,wind_direction_10m,wind_gusts_10m';

function forecastUrl(place, currentVars) {
  const q = new URLSearchParams({
    latitude: place.lat.toFixed(4),
    longitude: place.lon.toFixed(4),
    current: currentVars,
    hourly: 'temperature_2m,weather_code,precipitation_probability,is_day',
    daily: 'weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,precipitation_probability_max,uv_index_max',
    timezone: 'auto',
    forecast_days: '7',
    wind_speed_unit: 'kmh',
  });
  return FORECAST + '?' + q.toString();
}

export function normalize(raw, place) {
  const c = raw.current || {};
  const current = {
    time: c.time,
    temp: c.temperature_2m,
    feels: c.apparent_temperature,
    humidity: c.relative_humidity_2m,
    isDay: c.is_day !== 0,
    precip: c.precipitation ?? 0,
    code: c.weather_code ?? 3,
    cloud: c.cloud_cover,
    pressure: c.pressure_msl,
    wind: c.wind_speed_10m ?? 0,
    windDir: c.wind_direction_10m,
    gusts: c.wind_gusts_10m,
    visibility: c.visibility ?? null,
    snowDepth: c.snow_depth ?? null,
  };
  const h = raw.hourly || { time: [] };
  const nowHour = (c.time || '').slice(0, 13);
  let start = h.time.findIndex((t) => t.slice(0, 13) === nowHour);
  if (start < 0) start = 0;
  const hourly = [];
  for (let i = start; i < Math.min(start + 24, h.time.length); i++) {
    hourly.push({
      time: h.time[i],
      temp: h.temperature_2m[i],
      code: h.weather_code[i],
      pop: h.precipitation_probability ? h.precipitation_probability[i] : null,
      isDay: h.is_day ? h.is_day[i] !== 0 : true,
    });
  }
  const d = raw.daily || { time: [] };
  const daily = d.time.map((t, i) => ({
    date: t,
    code: d.weather_code[i],
    max: d.temperature_2m_max[i],
    min: d.temperature_2m_min[i],
    sunrise: d.sunrise ? d.sunrise[i] : null,
    sunset: d.sunset ? d.sunset[i] : null,
    pop: d.precipitation_probability_max ? d.precipitation_probability_max[i] : null,
    uv: d.uv_index_max ? d.uv_index_max[i] : null,
  }));
  return { place, fetchedAt: Date.now(), timezone: raw.timezone, current, hourly, daily };
}

export async function fetchForecast(place, signal) {
  let raw;
  try {
    raw = await getJson(forecastUrl(place, CURRENT_FULL), signal);
  } catch (e) {
    if (e.name === 'AbortError') throw e;
    // a variable the service does not offer for this place makes the whole request fail: ask for less
    raw = await getJson(forecastUrl(place, CURRENT_BASIC), signal);
  }
  return normalize(raw, place);
}

export async function searchPlaces(name, signal) {
  const q = new URLSearchParams({ name, count: '6', language: 'he', format: 'json' });
  const raw = await getJson(GEOCODE + '?' + q.toString(), signal);
  return (raw.results || []).map((r) => ({
    name: r.name,
    region: [r.admin1, r.country].filter((x) => x && x !== r.name).join(', '),
    lat: r.latitude,
    lon: r.longitude,
  }));
}

export async function reverseName(lat, lon, signal) {
  const q = new URLSearchParams({ latitude: lat.toFixed(3), longitude: lon.toFixed(3), localityLanguage: 'he' });
  const raw = await getJson(REVERSE + '?' + q.toString(), signal);
  return { name: raw.city || raw.locality || raw.principalSubdivision || 'המיקום שלי', region: raw.countryName || '' };
}

const WINDS = ['צפון', 'צפון־מזרח', 'מזרח', 'דרום־מזרח', 'דרום', 'דרום־מערב', 'מערב', 'צפון־מערב'];
export function windName(deg) {
  if (deg == null || Number.isNaN(deg)) return '';
  return WINDS[Math.round(deg / 45) % 8];
}

// ---- storage ----
const K_PLACE = 'windshield.place.v1';
const K_DATA = 'windshield.forecast.v1';
export const store = {
  place() { try { return JSON.parse(localStorage.getItem(K_PLACE)) || null; } catch { return null; } },
  setPlace(p) { try { localStorage.setItem(K_PLACE, JSON.stringify(p)); } catch { /* private mode */ } },
  forecast() { try { return JSON.parse(localStorage.getItem(K_DATA)) || null; } catch { return null; } },
  setForecast(f) { try { localStorage.setItem(K_DATA, JSON.stringify(f)); } catch { /* private mode */ } },
};
