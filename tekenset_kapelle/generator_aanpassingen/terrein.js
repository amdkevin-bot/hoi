// Maaiveld uit het model (groep /Maaiveld/, bijv. AHN-raster): hoogte z (mm t.o.v. peil) op een punt (x, y).
'use strict';
function maakTerrein(solids) {
  const tris = [];
  for (const s of solids) for (const f of s.faces) {
    const L = f.loops[0];
    for (let i = 1; i + 1 < L.length; i++) tris.push([L[0], L[i], L[i + 1]]);
  }
  if (!tris.length) return null;
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const t of tris) for (const p of t) { x0 = Math.min(x0, p[0]); y0 = Math.min(y0, p[1]); x1 = Math.max(x1, p[0]); y1 = Math.max(y1, p[1]); }
  const C = 2000, nx = Math.ceil((x1 - x0) / C) + 1, ny = Math.ceil((y1 - y0) / C) + 1, grid = new Map();
  tris.forEach((t, k) => {
    const a = Math.floor((Math.min(t[0][0], t[1][0], t[2][0]) - x0) / C), b = Math.floor((Math.max(t[0][0], t[1][0], t[2][0]) - x0) / C);
    const c = Math.floor((Math.min(t[0][1], t[1][1], t[2][1]) - y0) / C), d = Math.floor((Math.max(t[0][1], t[1][1], t[2][1]) - y0) / C);
    for (let i = a; i <= b; i++) for (let j = c; j <= d; j++) { const key = i * ny + j; if (!grid.has(key)) grid.set(key, []); grid.get(key).push(k); }
  });
  function h(x, y) {
    // buiten het raster: op de rand vastzetten
    x = Math.min(Math.max(x, x0), x1); y = Math.min(Math.max(y, y0), y1);
    const key = Math.floor((x - x0) / C) * ny + Math.floor((y - y0) / C);
    for (const k of grid.get(key) || []) {
      const [A, B, P] = tris[k];
      const det = (B[1] - P[1]) * (A[0] - P[0]) + (P[0] - B[0]) * (A[1] - P[1]);
      if (Math.abs(det) < 1e-9) continue;
      const l1 = ((B[1] - P[1]) * (x - P[0]) + (P[0] - B[0]) * (y - P[1])) / det;
      const l2 = ((P[1] - A[1]) * (x - P[0]) + (A[0] - P[0]) * (y - P[1])) / det;
      const l3 = 1 - l1 - l2;
      if (l1 >= -1e-6 && l2 >= -1e-6 && l3 >= -1e-6) return l1 * A[2] + l2 * B[2] + l3 * P[2];
    }
    return null;
  }
  return { h, bbox: [x0, y0, x1, y1] };
}
module.exports = { maakTerrein };
