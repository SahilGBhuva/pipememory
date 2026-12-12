// PIPEMEMORY contamination colormap, shared by the 3D pipe, the app's ring thumbnails and the landing page.
// Sequential graphite -> ember -> cream ramp (clean polymer is dark graphite, the most benzene is pale cream).
// Amber is reserved for uncertainty elsewhere; this ramp is reserved for concentration.
export const COLORMAP_STOPS = [
  [0.0, '#262b28'],
  [0.22, '#3f2b25'],
  [0.45, '#7c2f22'],
  [0.65, '#b8492a'],
  [0.83, '#e88a4a'],
  [1.0, '#ffe3b5'],
];

const STOP_RGB = COLORMAP_STOPS.map(([t, hex]) => {
  const v = parseInt(hex.slice(1), 16);
  return [t, [((v >> 16) & 255) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255]];
});

/** Map t in [0,1] to an sRGB triple in [0,1] (piecewise-linear between stops). */
export function contaminationColor(t) {
  if (!Number.isFinite(t)) t = 0;
  t = Math.min(1, Math.max(0, t));
  for (let i = 1; i < STOP_RGB.length; i++) {
    const [t1, c1] = STOP_RGB[i];
    if (t <= t1) {
      const [t0, c0] = STOP_RGB[i - 1];
      const f = t1 > t0 ? (t - t0) / (t1 - t0) : 0;
      return [c0[0] + (c1[0] - c0[0]) * f, c0[1] + (c1[1] - c0[1]) * f, c0[2] + (c1[2] - c0[2]) * f];
    }
  }
  return STOP_RGB[STOP_RGB.length - 1][1].slice();
}

export const rampCSS = () => `linear-gradient(90deg, ${COLORMAP_STOPS.map(([t, c]) => `${c} ${t * 100}%`).join(',')})`;
