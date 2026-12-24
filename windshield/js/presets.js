// Hand-set conditions for the simulator and for test stills.
export const PRESETS = {
  clear:    { cloud: 0.10, storm: 0, fog: 0, rain: 0, snow: 0, wind: 0.2, snowCover: 0, thunder: 0, tempC: 24, humidity: 0.40 },
  partly:   { cloud: 0.45, storm: 0, fog: 0, rain: 0, snow: 0, wind: 0.3, snowCover: 0, thunder: 0, tempC: 21, humidity: 0.50 },
  overcast: { cloud: 1.00, storm: 0.10, fog: 0, rain: 0, snow: 0, wind: 0.3, snowCover: 0, thunder: 0, tempC: 16, humidity: 0.65 },
  drizzle:  { cloud: 0.96, storm: 0.25, fog: 0.08, rain: 0.25, snow: 0, wind: 0.3, snowCover: 0, thunder: 0, tempC: 14, humidity: 0.85 },
  rain:     { cloud: 1.00, storm: 0.55, fog: 0.10, rain: 0.62, snow: 0, wind: 0.5, snowCover: 0, thunder: 0, tempC: 12, humidity: 0.90 },
  storm:    { cloud: 1.00, storm: 1.00, fog: 0.12, rain: 1.00, snow: 0, wind: 0.9, snowCover: 0, thunder: 1, tempC: 11, humidity: 0.95 },
  snow:     { cloud: 1.00, storm: 0.22, fog: 0.10, rain: 0, snow: 0.75, wind: 0.4, snowCover: 1, thunder: 0, tempC: -2, humidity: 0.90 },
  fog:      { cloud: 0.90, storm: 0.05, fog: 0.78, wetGround: 0.5, rain: 0, snow: 0, wind: 0.1, snowCover: 0, thunder: 0, tempC: 9, humidity: 0.97 },
};
