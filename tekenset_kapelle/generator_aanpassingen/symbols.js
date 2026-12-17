// Plan symbols derived from the model: door swings and stair walking lines.
const KEUKEN_KLEUR = '#a3a3a3'; // keukenblok en toestellen lichtgrijs, net als het meubilair
'use strict';
const G = require('./geom');
const { LW } = require('./styles');

const S = 100;
const lastSeg = (s) => s.path.split('/').pop();
const len = (a) => Math.hypot(a[0], a[1]);
const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
const add = (a, b) => [a[0] + b[0], a[1] + b[1]];
const mul = (a, k) => [a[0] * k, a[1] * k];

function distPtSeg(p, a, b) {
  const ab = sub(b, a), t = Math.max(0, Math.min(1, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / (ab[0] * ab[0] + ab[1] * ab[1] || 1)));
  return len(sub(p, add(a, mul(ab, t))));
}
function distToLoops(p, loops) {
  let d = Infinity;
  for (const L of loops) for (let i = 0; i < L.length; i++) d = Math.min(d, distPtSeg(p, L[i], L[(i + 1) % L.length]));
  return d;
}
const inLoops = (p, loops) => loops.some((L) => G.pointInPoly(p, L));

function arcPts(c, r, a0, a1, n = 18) {
  // shortest sweep from a0 to a1
  let d = a1 - a0;
  while (d > Math.PI) d -= 2 * Math.PI;
  while (d < -Math.PI) d += 2 * Math.PI;
  const out = [];
  for (let i = 0; i <= n; i++) { const a = a0 + (d * i) / n; out.push([c[0] + r * Math.cos(a), c[1] + r * Math.sin(a)]); }
  return out;
}

// ---------- doors on a crack ("deuren": "kier") ----------
// Elk deurblad als smalle, dik omlijnde wig: blad ~15° open vanuit het scharnier, zonder draaiboog.
// Draairichting: naar de privéruimte (niet naar hal/overloop/gang), buitendeuren naar binnen.
// Scharnier: aan het eind waar aan de draaikant een zijwand het dichtst bij staat (deur slaat tegen de wand).
function doorAjar(model, z0, wallLoops, rooms, angleDeg = 15) {
  const prims = [];
  const frames = model.solids.filter((f) => f.cat === 'kozijn' && f.bbox[2] < z0 + 300 && f.bbox[5] > z0 + 1000).map((f) => f.bbox);
  for (const s of model.solids) {
    if (!isLeaf(s, z0)) continue;
    const b = s.bbox, ex = b[3] - b[0], ey = b[4] - b[1];
    const alongX = ex > ey;
    const mid = alongX ? (b[1] + b[4]) / 2 : (b[0] + b[3]) / 2;
    let e0 = alongX ? [b[0], mid] : [mid, b[1]];
    let e1 = alongX ? [b[3], mid] : [mid, b[4]];
    // staat het blad open in het model (één eind los van de wand), dan geldt het wandeind als scharnier
    const d0 = distToLoops(e0, wallLoops), d1 = distToLoops(e1, wallLoops);
    // een blad tussen twee kozijnstijlen (bijv. de achterdeur in de pui) staat dicht, ook als er geen wand naast ligt
    const inFrame = (e) => frames.some((f) => e[0] > f[0] - 40 && e[0] < f[3] + 40 && e[1] > f[1] - 40 && e[1] < f[4] + 40);
    const framed = inFrame(e0) && inFrame(e1);
    if (!framed && Math.min(d0, d1) < 120 && Math.max(d0, d1) > 300) continue; // open bladen: laat staan (zeldzaam in VO-modellen)
    const L = alongX ? ex : ey;
    const ax = mul(sub(e1, e0), 1 / L), perp = [-ax[1], ax[0]];
    const c = mul(add(e0, e1), 0.5);
    const roomAt = (k) => { const p = add(c, mul(perp, k * (L * 0.6 + 150))); return rooms.find((R) => G.pointInPoly(p, R.loop)); };
    const score = (k) => {
      const r = roomAt(k);
      if (!r) return 0;
      return /trappenhuis|overloop|gang|hal\b/i.test(r.name) ? 1 : 2;
    };
    // toilet en badkamer draaien altijd naar buiten (de ruimte uit); de rest naar binnen (naar de privéruimte)
    const natte = (k) => { const r = roomAt(k); return !!r && /toilet|\bwc\b|badkamer|douche/i.test(r.name); };
    let k = score(-1) > score(1) ? -1 : 1;
    if (natte(k) && !natte(-k)) k = -k;
    // scharnierkant: zijwand vlak naast het eind, aan de draaikant
    const side = (e, out) => distToLoops(add(add(e, mul(perp, k * 250)), mul(ax, out * 60)), wallLoops);
    // geen duidelijke zijwand (gelijk aan beide kanten): kies een vaste kant en spiegel die mee in gespiegelde woningen
    const s1 = side(e1, 1), s0 = side(e0, -1);
    const mir = /Gespiegeld/i.test(s.path);
    let hingeAtE1 = Math.abs(s1 - s0) < 30 ? (alongX ? mir : false) : s1 < s0;
    // vaste scharnierkant via de naam (bijv. Binnendeur_Meterkast_ScharnierYmax): Xmin/Ymin = e0, Xmax/Ymax = e1
    const fx = /_Scharnier(X|Y)(min|max)$/i.exec(lastSeg(s));
    if (fx && (fx[1].toUpperCase() === 'X') === alongX) hingeAtE1 = fx[2].toLowerCase() === 'max';
    const hinge = hingeAtE1 ? e1 : e0, closed = hingeAtE1 ? e0 : e1;
    const dir = mul(sub(closed, hinge), 1 / L); // langs de dichte stand
    const nrm = mul(perp, k); // naar de draaikant
    const a = (angleDeg * Math.PI) / 180;
    const free = add(hinge, mul(add(mul(dir, Math.cos(a)), mul(nrm, Math.sin(a))), L));
    prims.push({ t: 'path', loops: [[hinge, free, closed]], fill: '#ffffff', stroke: '#000', lw: 0.18, layer: 'DEUREN' });
    // kozijnstijlen: aan beide kanten van het blad een blokje (60 langs de wand, 100 dik), zoals bij de ramen
    const fw = 60, fd = 50;
    for (const [e, out] of [[hinge, mul(dir, -1)], [closed, dir]]) {
      const p0 = add(e, mul(perp, fd)), p1 = add(e, mul(perp, -fd));
      prims.push({ t: 'path', loops: [[p0, p1, add(p1, mul(out, fw)), add(p0, mul(out, fw))]], hatch: 'kozijn', stroke: '#000', lw: 0.13, layer: 'DEUREN-KOZIJN' });
    }
  }
  return prims;
}

// ---------- doors ----------
function isLeaf(s, z0) {
  const nm = lastSeg(s);
  if (!/deur/i.test(nm) || /Kozijn|Greep|Lijn|Slot|Nummer|Glas|Huisnummer|Drempel|Stijl/i.test(nm)) return false;
  const b = s.bbox, ex = b[3] - b[0], ey = b[4] - b[1], ez = b[5] - b[2];
  const t = Math.min(ex, ey), L = Math.max(ex, ey);
  return ez > 1800 && b[2] > z0 - 60 && b[2] < z0 + 120 && t <= 90 && L >= 550 && L <= 1300;
}

function doorSwings(model, z0, wallLoops, rooms) {
  const prims = [];
  const style = { stroke: '#000', lw: LW.proj, layer: 'DEUREN' };
  for (const s of model.solids) {
    if (!isLeaf(s, z0)) continue;
    const b = s.bbox, ex = b[3] - b[0], ey = b[4] - b[1];
    const alongX = ex > ey;
    const L = alongX ? ex : ey;
    const mid = alongX ? (b[1] + b[4]) / 2 : (b[0] + b[3]) / 2;
    const e0 = alongX ? [b[0], mid] : [mid, b[1]];
    const e1 = alongX ? [b[3], mid] : [mid, b[4]];
    const d0 = distToLoops(e0, wallLoops), d1 = distToLoops(e1, wallLoops);
    let hinge, free, closed;
    if (Math.min(d0, d1) < 120 && Math.max(d0, d1) > 300) {
      // leaf open in the model: hinge is the end against the wall; draw it closed in the wall opening
      const h = d0 < d1 ? e0 : e1;
      const fr = d0 < d1 ? e1 : e0;
      const a = mul(sub(h, fr), 1 / L); // towards the wall
      const perp = [-a[1], a[0]];
      const probe = (k) => add(add(h, mul(a, 60)), mul(perp, (k * L) / 2));
      const k = inLoops(probe(1), wallLoops) && !inLoops(probe(-1), wallLoops) ? -1 : 1;
      hinge = add(h, mul(a, 50));
      closed = add(hinge, mul(perp, k * L));
      free = add(hinge, mul(a, -L));
      const q = mul(a, 20);
      prims.push({ t: 'path', loops: [[add(hinge, q), add(hinge, mul(q, -1)), add(closed, mul(q, -1)), add(closed, q)]], fill: '#ffffff', stroke: '#000', lw: 0.18, layer: 'DEUREN' });
    } else {
      // leaf drawn closed in the wall: hinge at the low end, swing into the private room
      hinge = e0;
      closed = e1;
      const ax = mul(sub(e1, e0), 1 / L), perp = [-ax[1], ax[0]];
      const c = mul(add(e0, e1), 0.5);
      const score = (k) => {
        const p = add(c, mul(perp, k * (L * 0.6 + 150)));
        const r = rooms.find((R) => G.pointInPoly(p, R.loop));
        if (!r) return 0;
        return /trappenhuis|overloop|gang|hal\b/i.test(r.name) ? 1 : 2;
      };
      const k = score(-1) > score(1) ? -1 : 1;
      free = add(hinge, mul(perp, k * L));
      const q = mul(perp, (alongX ? ey : ex) / 2);
      prims.push({ t: 'path', loops: [[add(e0, q), add(e0, mul(q, -1)), add(e1, mul(q, -1)), add(e1, q)]], fill: '#ffffff', stroke: '#000', lw: 0.18, layer: 'DEUREN' });
    }
    const a0 = Math.atan2(free[1] - hinge[1], free[0] - hinge[0]);
    const a1 = Math.atan2(closed[1] - hinge[1], closed[0] - hinge[0]);
    prims.push(Object.assign({ t: 'line', pts: arcPts(hinge, L, a0, a1) }, style));
  }
  return prims;
}

// ---------- stairs ----------
function stairLines(model, z0, zc) {
  const prims = [];
  for (const s of model.solids) {
    if (s.cat !== 'trap' || !/^Trap_/.test(lastSeg(s)) || /Leuning|Balustrade/.test(lastSeg(s))) continue;
    const b = s.bbox;
    if (Math.abs(b[2] - z0) > 120) continue; // only flights that start on this floor
    const treads = [];
    for (const f of s.faces) {
      if (!f.n || f.n[2] * (s.flip ? -1 : 1) < 0.9) continue; // alleen bovenvlakken (treden), geen onderkanten
      const L = f.loops[0];
      const z = L[0][2];
      if (z < b[2] + 50) continue; // underside / floor contact
      let cx = 0, cy = 0;
      for (const p of L) { cx += p[0]; cy += p[1]; }
      treads.push({ z, c: [cx / L.length, cy / L.length] });
    }
    if (treads.length < 3) continue;
    treads.sort((p, q) => p.z - q.z);
    const lo = treads[0], hi = treads[treads.length - 1];
    const alongX = b[3] - b[0] > b[4] - b[1];
    const mid = alongX ? (b[1] + b[4]) / 2 : (b[0] + b[3]) / 2;
    const dir = alongX ? Math.sign(hi.c[0] - lo.c[0]) : Math.sign(hi.c[1] - lo.c[1]);
    const start = alongX ? [dir > 0 ? b[0] : b[3], mid] : [mid, dir > 0 ? b[1] : b[4]];
    const end = alongX ? [dir > 0 ? b[3] : b[0], mid] : [mid, dir > 0 ? b[4] : b[1]];
    const run = len(sub(end, start)), rise = b[5] - b[2];
    const u = mul(sub(end, start), 1 / run), perp = [-u[1], u[0]];
    const st = { stroke: '#000', lw: LW.annot, layer: 'TRAP' };
    // looplijn langs de treden (ook door kwartslagen), tot de snijhoogte doorgetrokken, daarna gestippeld
    const wp = walkPath(s);
    if (wp) {
      const ci = wp.z.findIndex((z) => z > zc);
      let solid = wp.pts, dashed = null, cutPt = null, cutDir = null;
      if (ci > 0) {
        const t = (zc - wp.z[ci - 1]) / (wp.z[ci] - wp.z[ci - 1]);
        cutPt = add(wp.pts[ci - 1], mul(sub(wp.pts[ci], wp.pts[ci - 1]), t));
        cutDir = unit(sub(wp.pts[ci], wp.pts[ci - 1]));
        solid = [...wp.pts.slice(0, ci), cutPt];
        dashed = [cutPt, ...wp.pts.slice(ci)];
      }
      prims.push({ t: 'circle', c: wp.pts[0], r: 0.7 * S, stroke: '#000', lw: LW.annot, fill: '#fff', layer: 'TRAP' });
      prims.push(Object.assign({ t: 'line', pts: [add(wp.pts[0], mul(unit(sub(wp.pts[1], wp.pts[0])), 0.7 * S)), ...solid.slice(1)] }, st));
      if (dashed) prims.push(Object.assign({ t: 'line', pts: dashed, dash: [1.5, 1] }, st));
      prims.push(arrowHead(wp.pts[wp.pts.length - 1], wp.endDir));
      if (cutPt) {
        // breeklijn dwars over de trap op de snijhoogte
        const w = Math.min(b[3] - b[0], b[4] - b[1]), pp = [-cutDir[1], cutDir[0]];
        const bl = [add(cutPt, mul(pp, w / 2)), add(add(cutPt, mul(pp, 0.15 * w)), mul(cutDir, 250)), add(add(cutPt, mul(pp, -0.15 * w)), mul(cutDir, -250)), add(cutPt, mul(pp, -w / 2))];
        prims.push(Object.assign({ t: 'line', pts: bl }, st, { lw: 0.25 }));
      }
    }
    const w = alongX ? b[4] - b[1] : b[3] - b[0];
    // optrede uit de treden zelf (trede tot trede), zodat het niet uitmaakt of de trap tot de vloer doorloopt
    const zs = [...new Set(treads.map((t) => Math.round(t.z)))];
    const nsteps = zs.length + 1;
    const rr = zs.length > 1 ? Math.round((Math.max(...zs) - Math.min(...zs)) / (zs.length - 1)) : Math.round(rise / nsteps);
    // label aan de buitenkant van de trap (tegenover de kant waar de looplijn begint), zodat het de looplijn niet raakt
    const side = wp ? -Math.sign((wp.pts[0][0] - start[0]) * perp[0] + (wp.pts[0][1] - start[1]) * perp[1]) || 1 : 1;
    const tp = add(add(start, mul(u, run * 0.22)), mul(perp, w * 0.3 * side));
    prims.push({ t: 'text', at: tp, str: `${nsteps}x ${rr}`, size: 1.8, anchor: 'middle', rot: (Math.atan2(u[1], u[0]) * 180) / Math.PI, layer: 'TRAP' });
  }
  return prims;
}

// ---------- stairs seen from the floor where they arrive ----------
// Op de verdieping waar een trap aankomt: alle treden (bovenvlakken) als dun lijnwerk in het trapgat,
// plus de looplijn over de hele trap met rondje bij de start en pijl bij de aankomst.
// Treden (bovenvlakken) van een steekarm, op hoogte gesorteerd: [{ L: 2D-loop, z }]
function treadLoops(s) {
  const b = s.bbox, out = [];
  for (const f of s.faces) {
    if (!f.n || f.n[2] * (s.flip ? -1 : 1) < 0.9) continue;
    const L = f.loops[0];
    if (L[0][2] < b[2] + 50) continue;
    out.push({ L: L.map((p) => [p[0], p[1]]), z: L.reduce((a, p) => a + p[2], 0) / L.length });
  }
  return out.sort((p, q) => p.z - q.z);
}
const unit = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l]; };
// Looplijn: door de (vlak)zwaartepunten van de treden, licht afgevlakt; begint 200 voor de eerste trede
// en eindigt 150 voorbij de laatste, zodat ook kwartslagen gevolgd worden. pts[i] hoort bij hoogte z[i].
// Looplijn op de halve trapbreedte: per optrede (gedeelde rand van twee opeenvolgende treden) een punt.
// Bij een kwartslag waaieren de optreden uit één hoekpunt; daar ligt het punt op w/2 van dat hoekpunt (boog),
// bij rechte treden op het midden van de optrede. pts[i] hoort bij hoogte z[i].
function walkPath(s) {
  const tr = treadLoops(s);
  if (tr.length < 3) return null;
  const b = s.bbox, w = Math.min(b[3] - b[0], b[4] - b[1]);
  const risers = [], rz = [];
  for (let i = 0; i + 1 < tr.length; i++) {
    let best = null, bl = 50;
    const A = tr[i].L, B = tr[i + 1].L;
    for (let j = 0; j < A.length; j++) {
      const a = A[j], a2 = A[(j + 1) % A.length], la = len(sub(a2, a));
      if (la < 1) continue;
      const u = mul(sub(a2, a), 1 / la), n = [-u[1], u[0]];
      for (let k = 0; k < B.length; k++) {
        const c = B[k], d = B[(k + 1) % B.length];
        const dot2 = (p, q) => p[0] * q[0] + p[1] * q[1];
        if (Math.abs(dot2(n, sub(c, a))) > 3 || Math.abs(dot2(n, sub(d, a))) > 3) continue;
        const tc = dot2(u, sub(c, a)), td = dot2(u, sub(d, a));
        const t0 = Math.max(0, Math.min(tc, td)), t1 = Math.min(la, Math.max(tc, td));
        if (t1 - t0 > bl) { bl = t1 - t0; best = [add(a, mul(u, t0)), add(a, mul(u, t1))]; }
      }
    }
    if (best) { risers.push(best); rz.push((tr[i].z + tr[i + 1].z) / 2); }
  }
  if (risers.length < 2) return null;
  const near = (p, q) => len(sub(p, q)) < 5;
  const shared = (p) => risers.filter((r) => near(r[0], p) || near(r[1], p)).length >= 3;
  const pts = risers.map(([p, q]) => {
    if (shared(p) && !shared(q)) return add(p, mul(unit(sub(q, p)), w / 2));
    if (shared(q) && !shared(p)) return add(q, mul(unit(sub(p, q)), w / 2));
    return mul(add(p, q), 0.5);
  });
  const n = pts.length;
  const d0 = unit(sub(pts[1], pts[0])), d1 = unit(sub(pts[n - 1], pts[n - 2]));
  const st0 = len(sub(pts[1], pts[0])), st1 = len(sub(pts[n - 1], pts[n - 2]));
  const first = sub(pts[0], mul(d0, st0)), last = add(pts[n - 1], mul(d1, st1));
  return { pts: [first, ...pts, last], z: [b[2], ...rz, b[5]], endDir: d1 };
}
function arrowHead(tip, d) {
  const ah = 2.6 * S, aw = 1.0 * S, p = [-d[1], d[0]];
  return { t: 'path', loops: [[tip, add(add(tip, mul(d, -ah)), mul(p, aw)), add(add(tip, mul(d, -ah)), mul(p, -aw))]], fill: '#000', stroke: '#000', lw: 0.1, layer: 'TRAP' };
}
// Is (x,y) op deze verdieping afgedekt door de kap (dakvlak tussen vloer en snijhoogte)? Dan is de trap daar niet zichtbaar.
function roofCover(model, z0, zc) {
  const fs = [];
  for (const s of model.solids) {
    if (s.cat !== 'dak') continue;
    if (s.bbox[2] > zc || s.bbox[5] < z0) continue;
    for (const f of s.faces) {
      if (!f.n || Math.abs(f.n[2]) < 0.2) continue;
      const L = f.loops[0], P = L.map((p) => [p[0], p[1]]);
      let bx0 = Infinity, by0 = Infinity, bx1 = -Infinity, by1 = -Infinity;
      for (const [x, y] of P) { bx0 = Math.min(bx0, x); by0 = Math.min(by0, y); bx1 = Math.max(bx1, x); by1 = Math.max(by1, y); }
      fs.push({ P, n: f.n, o: L[0], bb: [bx0, by0, bx1, by1] });
    }
  }
  return (x, y) => fs.some((f) => {
    if (x < f.bb[0] || x > f.bb[2] || y < f.bb[1] || y > f.bb[3] || !G.pointInPoly([x, y], f.P)) return false;
    const z = f.o[2] - (f.n[0] * (x - f.o[0]) + f.n[1] * (y - f.o[1])) / f.n[2];
    return z < zc && z > z0 - 50;
  });
}
// Polylijn opknippen: alleen de stukken die niet afgedekt zijn
function clipVisible(pts, hidden) {
  const runs = []; let cur = [];
  for (let i = 0; i + 1 < pts.length; i++) {
    const a = pts[i], b = pts[i + 1], n = Math.max(1, Math.ceil(len(sub(b, a)) / 25));
    for (let k = 0; k < n; k++) {
      const p = add(a, mul(sub(b, a), k / n)), q = add(a, mul(sub(b, a), (k + 1) / n));
      if (hidden((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)) { if (cur.length > 1) runs.push(cur); cur = []; continue; }
      if (!cur.length) cur.push(p);
      cur.push(q);
    }
  }
  if (cur.length > 1) runs.push(cur);
  return runs;
}
function stairUpper(model, z0, zc) {
  const prims = [];
  const hidden = zc != null ? roofCover(model, z0, zc) : () => false;
  for (const s of model.solids) {
    if (s.cat !== 'trap' || !/^Trap_/.test(lastSeg(s)) || /Leuning|Balustrade/.test(lastSeg(s))) continue;
    const b = s.bbox;
    if (z0 - b[5] < -20 || z0 - b[5] > 400 || z0 - b[2] < 1000) continue; // alleen trappen die op deze vloer aankomen
    const st = { stroke: '#000', lw: LW.annot, layer: 'TRAP' };
    for (const t of treadLoops(s)) for (const r of clipVisible([...t.L, t.L[0]], hidden)) prims.push(Object.assign({ t: 'line', pts: r }, st));
    const wp = walkPath(s);
    if (!wp) continue;
    const p0 = wp.pts[0], tip = wp.pts[wp.pts.length - 1];
    if (!hidden(p0[0], p0[1])) prims.push({ t: 'circle', c: p0, r: 0.7 * S, stroke: '#000', lw: LW.annot, fill: '#fff', layer: 'TRAP' });
    for (const r of clipVisible(wp.pts, hidden)) prims.push(Object.assign({ t: 'line', pts: r }, st));
    if (!hidden(tip[0], tip[1])) prims.push(arrowHead(tip, wp.endDir));
  }
  return prims;
}

// ---------- wall outline continued across door openings ----------
// For every door leaf: find the opening in the wall it belongs to and draw the two wall-face
// lines straight through it, so the opening reads as a white patch inside a continuous wall.
function doorWallLines(model, z0, wallLoops, lw = 0.25) {
  const prims = [];
  const inWall = (p) => inLoops(p, wallLoops);
  for (const s of model.solids) {
    if (!isLeaf(s, z0)) continue;
    const b = s.bbox, ex = b[3] - b[0], ey = b[4] - b[1];
    const alongX = ex > ey, L = alongX ? ex : ey;
    const mid = alongX ? (b[1] + b[4]) / 2 : (b[0] + b[3]) / 2;
    const e0 = alongX ? [b[0], mid] : [mid, b[1]];
    const e1 = alongX ? [b[3], mid] : [mid, b[4]];
    // Open or closed? Look just beyond each end of the leaf along its axis (a little to both
    // sides, the leaf may stand slightly off the jamb): wall material there means a jamb/wall.
    const ax = mul(sub(e1, e0), 1 / L), side = [-ax[1], ax[0]];
    const wallBeyond = (e, dir) => [0, 40, -40, 80, -80].some((o) => inWall(add(add(e, mul(ax, dir * 60)), mul(side, o))));
    const w0 = wallBeyond(e0, -1), w1 = wallBeyond(e1, 1);
    let p0, p1; // opening, along the wall
    if (w0 && w1) { p0 = e0; p1 = e1; } // closed in the wall
    else if (w0 || w1) {
      const h = w0 ? e0 : e1, fr = w0 ? e1 : e0;
      const a = mul(sub(h, fr), 1 / L), perp = [-a[1], a[0]];
      p0 = add(h, mul(a, 50));
      // the opening lies on the side where the wall stops next to the hinge
      const wallAt = (k) => [40, 80].some((d) => inWall(add(p0, mul(perp, k * d))));
      const k = wallAt(1) && !wallAt(-1) ? -1 : 1;
      p1 = add(p0, mul(perp, k * L));
    } else continue;
    const u = mul(sub(p1, p0), 1 / len(sub(p1, p0))), n = [-u[1], u[0]];
    const m = mul(add(p0, p1), 0.5);
    // jambs: walk outward along the wall line until we hit wall material (narrow sweep, so a
    // perpendicular wall right next to the opening is not mistaken for the jamb)
    const hit = (pt) => { for (let o = -40; o <= 40; o += 10) if (inWall(add(pt, mul(n, o)))) return true; return false; };
    const jamb = (sign) => { for (let t = 0; t <= L / 2 + 400; t += 10) if (hit(add(m, mul(u, sign * t)))) return sign * t; return null; };
    const sA = jamb(-1), sB = jamb(1);
    if (sA === null || sB === null || sB - sA < 400) continue;
    // wall faces at a jamb: the contiguous run of wall material through the wall line
    const faces = (t) => {
      const c = add(m, mul(u, t));
      let o0 = null;
      for (let o = 0; o <= 60 && o0 === null; o += 2) { if (inWall(add(c, mul(n, o)))) o0 = o; else if (inWall(add(c, mul(n, -o)))) o0 = -o; }
      if (o0 === null) return null;
      let lo = o0, hi = o0;
      while (lo > -500 && inWall(add(c, mul(n, lo - 2)))) lo -= 2;
      while (hi < 500 && inWall(add(c, mul(n, hi + 2)))) hi += 2;
      return [lo, hi];
    };
    const fa = faces(sA - 25), fb = faces(sB + 25); // just inside each jamb
    const f = fa && fb ? [Math.max(fa[0], fb[0]), Math.min(fa[1], fb[1])] : fa || fb;
    if (!f || f[1] - f[0] < 10) continue;
    for (const o of f) {
      prims.push({ t: 'line', pts: [add(add(m, mul(u, sA)), mul(n, o)), add(add(m, mul(u, sB)), mul(n, o))], stroke: '#000', lw, layer: 'DOORSNEDE-wand' });
    }
  }
  return prims;
}

// ---------- doors as plain openings / kitchens as blocks ----------
function isDoorPart(s) {
  return /\/Binnendeuren\/|Voordeur|Achterdeur|Deurgreep|Greep_Steun|Huisnummer|Bergingdeur|Drempel/i.test(s.path);
}
function isKitchen(s) { return /\/Keuken\//.test(s.path); }

// One rectangle per kitchen (per apartment instance), `depth` deep, against the wall it stands on.
function kitchenBlocks(model, z0, wallLoops, depth) {
  const groups = new Map();
  for (const s of model.solids) {
    if (!isKitchen(s) || s.bbox[2] < z0 - 60 || s.bbox[2] > z0 + 300) continue;
    const key = s.path.slice(0, s.path.indexOf('/Keuken/'));
    const b = groups.get(key) || [Infinity, Infinity, -Infinity, -Infinity];
    b[0] = Math.min(b[0], s.bbox[0]); b[1] = Math.min(b[1], s.bbox[1]); b[2] = Math.max(b[2], s.bbox[3]); b[3] = Math.max(b[3], s.bbox[4]);
    groups.set(key, b);
  }
  const prims = [];
  for (const b of groups.values()) {
    const alongY = b[3] - b[1] >= b[2] - b[0];
    let r, hi; // hi: de wand ligt aan de hoge kant (x max / y max)
    if (alongY) {
      const dl = distToLoops([b[0], (b[1] + b[3]) / 2], wallLoops), dr = distToLoops([b[2], (b[1] + b[3]) / 2], wallLoops);
      hi = dr <= dl;
      r = hi ? [b[2] - depth, b[1], b[2], b[3]] : [b[0], b[1], b[0] + depth, b[3]];
    } else {
      const dd = distToLoops([(b[0] + b[2]) / 2, b[1]], wallLoops), du = distToLoops([(b[0] + b[2]) / 2, b[3]], wallLoops);
      hi = du <= dd;
      r = hi ? [b[0], b[3] - depth, b[2], b[3]] : [b[0], b[1], b[2], b[1] + depth];
    }
    prims.push({ t: 'path', loops: [[[r[0], r[1]], [r[2], r[1]], [r[2], r[3]], [r[0], r[3]]]], fill: '#ffffff', stroke: KEUKEN_KLEUR, lw: 0.13, layer: 'KEUKEN' });
    // lokaal assenstelsel: o = begin van het blok op de wandlijn, a = langs het blok, n = van de wand de ruimte in
    let o, a, n;
    if (alongY) { o = hi ? [r[2], r[1]] : [r[0], r[1]]; a = [0, 1]; n = hi ? [-1, 0] : [1, 0]; }
    else { o = hi ? [r[0], r[3]] : [r[0], r[1]]; a = [1, 0]; n = hi ? [0, -1] : [0, 1]; }
    const L = alongY ? r[3] - r[1] : r[2] - r[0];
    prims.push(...kitchenFittings(model, z0, o, a, n, L, depth));
  }
  return prims;
}

// Spoelbak + gasfornuis (5 pits) in het keukenblok. De spoelbak komt voor het raam achter het aanrecht
// (midden van het glas), anders op 70% van de lengte; het fornuis in het grootste vrije deel ernaast.
function kitchenFittings(model, z0, o, a, n, L, depth) {
  const P = (t, d) => add(add(o, mul(a, t)), mul(n, d));
  const st = { stroke: KEUKEN_KLEUR, lw: 0.1, layer: 'KEUKEN' };
  const rect = (t0, t1, d0, d1) => ({ t: 'path', loops: [[P(t0, d0), P(t1, d0), P(t1, d1), P(t0, d1)]], fill: '#ffffff', stroke: KEUKEN_KLEUR, lw: 0.1, layer: 'KEUKEN' });
  const circ = (t, d, r, fill) => ({ t: 'circle', c: P(t, d), r, stroke: KEUKEN_KLEUR, lw: 0.1, fill: fill || 'none', layer: 'KEUKEN' });
  const line = (pts) => Object.assign({ t: 'line', pts: pts.map(([t, d]) => P(t, d)) }, st);
  const out = [];
  if (L < 900 || depth < 450) return out;
  // raam achter het aanrecht: glas binnen 700 mm achter de wandlijn, tussen 900 en 2400 boven de vloer
  let tSink = null;
  for (const s of model.solids) {
    if (s.cat !== 'glas') continue;
    const bb = s.bbox;
    if (bb[5] < z0 + 900 || bb[2] > z0 + 2400) continue;
    const c = [(bb[0] + bb[3]) / 2, (bb[1] + bb[4]) / 2];
    const behind = -((c[0] - o[0]) * n[0] + (c[1] - o[1]) * n[1]);
    if (behind < -50 || behind > 700) continue;
    const t0 = (bb[0] - o[0]) * a[0] + (bb[1] - o[1]) * a[1], t1 = (bb[3] - o[0]) * a[0] + (bb[4] - o[1]) * a[1];
    const lo = Math.min(t0, t1), hi = Math.max(t0, t1);
    if (hi < 300 || lo > L - 300) continue;
    // middelpunt van alle glasdelen samen
    tSink = tSink ? [Math.min(tSink[0], lo), Math.max(tSink[1], hi)] : [lo, hi];
  }
  const SW = 500; // spoelbak breed
  let ts = tSink ? (Math.max(0, tSink[0]) + Math.min(L, tSink[1])) / 2 : L * 0.7;
  ts = Math.max(SW / 2 + 50, Math.min(L - SW / 2 - 50, ts));
  // spoelbak: bak, binnenrand, afvoer, kraan (achter) en zeeppompje
  out.push(rect(ts - SW / 2, ts + SW / 2, 60, 480));
  out.push(rect(ts - SW / 2 + 30, ts + SW / 2 - 30, 90, 450));
  out.push(circ(ts, 300, 22));
  out.push(rect(ts - 18, ts + 18, 25, 60), line([[ts, 60], [ts, 190]]), circ(ts - SW / 2 + 60, 40, 12));
  // gasfornuis in het grootste vrije deel naast de spoelbak
  const HW = 740, HD = 520;
  const left = ts - SW / 2 - 100, right = L - (ts + SW / 2 + 100);
  if (Math.max(left, right) >= HW + 40) {
    const th = left >= right ? Math.max(HW / 2 + 40, left - HW / 2 - Math.min(250, (left - HW) / 2)) : ts + SW / 2 + 100 + Math.min(250, (right - HW) / 2) + HW / 2;
    const d0 = 30, d1 = d0 + HD;
    out.push(rect(th - HW / 2, th + HW / 2, d0, d1));
    const burner = (t, d, r) => { out.push(circ(t, d, r), circ(t, d, r * 0.45), line([[t - r * 1.3, d], [t + r * 1.3, d]]), line([[t, d - r * 1.3], [t, d + r * 1.3]])); };
    burner(th - 220, d0 + 120, 60); burner(th + 220, d0 + 120, 60);
    burner(th - 220, d0 + 330, 75); burner(th + 220, d0 + 330, 60);
    burner(th, d0 + 225, 95);
    // bedieningsknoppen aan de voorkant
    out.push(rect(th + 20, th + 330, d1 - 70, d1 - 15));
    for (let k = 0; k < 5; k++) out.push(circ(th + 50 + k * 62, d1 - 42, 16));
  }
  return out;
}

// ---------- wastafel en douche als symbool (lichtgrijs, net als keuken en meubels) ----------
// Wastafel: blad + ovale kom + kraan tegen de wand. Douche: vloervlak met diagonalen en een doucheput in het midden.
function sanitairSymbols(model, z0, wallLoops) {
  const out = [];
  const st = { stroke: KEUKEN_KLEUR, lw: 0.13, layer: 'SANITAIR' };
  const rectP = (x0, y0, x1, y1, fill) => ({ t: 'path', loops: [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]], fill: fill || null, ...st });
  const poly = (pts) => ({ t: 'line', pts, ...st });
  const circ = (cx, cy, r) => { const C = []; for (let i = 0; i < 20; i++) { const t = 2 * Math.PI * i / 20; C.push([cx + r * Math.cos(t), cy + r * Math.sin(t)]); } return { t: 'path', loops: [C], fill: '#ffffff', ...st }; };
  const rrect = (x0, y0, x1, y1, r) => { // afgeronde rechthoek (kom)
    const C = [], arc = (cx, cy, a0) => { for (let i = 0; i <= 6; i++) { const t = (a0 + 90 * i / 6) * Math.PI / 180; C.push([cx + r * Math.cos(t), cy + r * Math.sin(t)]); } };
    arc(x1 - r, y0 + r, 270); arc(x1 - r, y1 - r, 0); arc(x0 + r, y1 - r, 90); arc(x0 + r, y0 + r, 180);
    return { t: 'path', loops: [C], fill: '#ffffff', ...st };
  };
  const inWall = (q) => wallLoops.some((W) => G.pointInPoly(q, W));
  const wallSide = (x0, y0, x1, y1, pref) => {
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    const cand = [['x0', [x0 - 60, cy]], ['x1', [x1 + 60, cy]], ['y0', [cx, y0 - 60]], ['y1', [cx, y1 + 60]]];
    const hits = cand.filter(([, q]) => inWall(q)).map(([k]) => k);
    return hits.find((k) => k[0] === pref) || hits[0] || 'y1';
  };
  for (const s of model.solids) {
    const m = /\/(Wastafel|Douche|Toiletpot)[^/]*$/i.exec(s.path);
    if (!m) continue;
    const b = s.bbox;
    if (b[5] < z0 - 50 || b[2] > z0 + 1500) continue;
    const [x0, y0, x1, y1] = [b[0], b[1], b[3], b[4]], cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    if (/toiletpot/i.test(m[1])) {
      // toilet (hangend): inbouwreservoir/drukplaat tegen de wand, ovale pot met zitting de ruimte in.
      // De wand ligt aan een korte zijde (de diepte van de pot); daardoor staat hij altijd goed gespiegeld.
      const alongX = (x1 - x0) >= (y1 - y0);
      const ends = alongX ? [['x0', [x0 - 60, cy]], ['x1', [x1 + 60, cy]]] : [['y0', [cx, y0 - 60]], ['y1', [cx, y1 + 60]]];
      const hit = ends.filter(([, q]) => inWall(q)).map(([k]) => k);
      const side = hit[0] || (alongX ? 'x0' : 'y0');
      const L = alongX ? x1 - x0 : y1 - y0, Wd = alongX ? y1 - y0 : x1 - x0;
      const base = side === 'x0' ? [x0, cy] : side === 'x1' ? [x1, cy] : side === 'y0' ? [cx, y0] : [cx, y1];
      const nrm = { x0: [1, 0], x1: [-1, 0], y0: [0, 1], y1: [0, -1] }[side], tan = [-nrm[1], nrm[0]];
      const P = (sx, d) => [base[0] + tan[0] * sx + nrm[0] * d, base[1] + tan[1] * sx + nrm[1] * d];
      const tk = Math.min(160, 0.28 * L);
      out.push({ t: 'path', loops: [[P(-Wd / 2, 0), P(Wd / 2, 0), P(Wd / 2, tk), P(-Wd / 2, tk)]], fill: '#f1f1f1', ...st });
      out.push({ t: 'path', loops: [[P(-70, tk * 0.3), P(70, tk * 0.3), P(70, tk * 0.75), P(-70, tk * 0.75)]], fill: '#ffffff', ...st });
      const ell = (d0, d1, hw, nf) => { const C = [], cd = (d0 + d1) / 2, rd = (d1 - d0) / 2; for (let i = 0; i < 32; i++) { const t = 2 * Math.PI * i / 32; C.push(P(hw * Math.cos(t), cd + rd * Math.sin(t))); } return { t: 'path', loops: [C], fill: nf ? null : '#ffffff', ...st }; };
      // pot: achterkant recht tegen het reservoir, voorkant ovaal
      const C = [P(-Wd * 0.42, tk), P(Wd * 0.42, tk)];
      const cd = tk + 0.3 * (L - tk), rd = L - 20 - cd;
      for (let i = 0; i <= 16; i++) { const t = Math.PI * i / 16; C.push(P(Wd * 0.42 * Math.cos(t), cd + rd * Math.sin(t))); }
      out.push({ t: 'path', loops: [C], fill: '#ffffff', ...st });
      out.push(ell(tk + 0.22 * (L - tk), L - 70, Wd * 0.27, true));
      continue;
    }
    if (/douche/i.test(m[1])) {
      // douchegoot (rooster) langs de wand, zoals in het voorbeeld van de gebruiker
      const side = wallSide(x0, y0, x1, y1, 'x');
      const gw = 70, inset = 100, step = 35;
      if (side[0] === 'x') {
        const gx0 = side === 'x0' ? x0 + 20 : x1 - 20 - gw, ya = y0 + inset, yb = y1 - inset;
        out.push(rectP(gx0, ya, gx0 + gw, yb, '#ffffff'));
      } else {
        const gy0 = side === 'y0' ? y0 + 20 : y1 - 20 - gw, xa = x0 + inset, xb = x1 - inset;
        out.push(rectP(xa, gy0, xb, gy0 + gw, '#ffffff'));
      }
      // regendouche (bovenaanzicht) aan de andere wand: muurplaat, arm, ronde douchekop, thermostaatkraan met handdouche
      {
        const cx0 = (x0 + x1) / 2, cy0 = (y0 + y1) / 2;
        const sides = [['x0', [x0 - 60, cy0]], ['x1', [x1 + 60, cy0]], ['y0', [cx0, y0 - 60]], ['y1', [cx0, y1 + 60]]].filter(([, q]) => inWall(q)).map(([k]) => k);
        const ws = sides.find((k) => k !== side) || side;
        const nrm = { x0: [1, 0], x1: [-1, 0], y0: [0, 1], y1: [0, -1] }[ws];
        const tan = [-nrm[1], nrm[0]];
        const base = ws === 'x0' ? [x0, cy0] : ws === 'x1' ? [x1, cy0] : ws === 'y0' ? [cx0, y0] : [cx0, y1];
        // schuif de kop iets weg van de goot zodat ze niet overlappen
        const awayGoot = side[0] !== ws[0] ? (side[1] === '0' ? 1 : -1) * (side[0] === 'x' ? Math.sign(tan[0]) || 1 : Math.sign(tan[1]) || 1) : 0;
        const sOff = 90 * awayGoot;
        const W = (sx, d) => [base[0] + tan[0] * (sx + sOff) + nrm[0] * d, base[1] + tan[1] * (sx + sOff) + nrm[1] * d];
        const circW = (sx, d, r) => { const C = []; for (let i = 0; i < 32; i++) { const t = 2 * Math.PI * i / 32; C.push(W(sx + r * Math.cos(t), d + r * Math.sin(t))); } return { t: 'path', loops: [C], fill: '#ffffff', ...st }; };
        const rW = (s0, d0, s1, d1) => ({ t: 'path', loops: [[W(s0, d0), W(s1, d0), W(s1, d1), W(s0, d1)]], fill: '#ffffff', ...st });
        const hs = 120, hd = 420; // arm op 120 naast het midden, kraan aan de andere kant
        out.push(circW(hs, hd, 150));
        out.push(rW(hs - 60, 0, hs + 60, 18), rW(hs - 12, 18, hs + 12, hd - 10));
        out.push(circW(hs, hd - 2, 10));
        // thermostaatkraan met handgreep en glijstang-handdouche
        const ks = -170;
        // witte achtergrond onder de hele kraan, zodat de tegels er niet tussendoor lopen
        out.push({ ...rW(ks - 135, 0, ks + 115, 270), stroke: null });
        out.push(rW(ks - 110, 0, ks + 110, 40), rW(ks - 70, 40, ks - 50, 75), rW(ks + 50, 40, ks + 70, 75));
        out.push(poly([W(ks - 130, 85), W(ks - 40, 55)]));
        out.push(rW(ks - 10, 40, ks + 10, 170), circW(ks, 215, 50));
      }
      continue;
    }
    // wastafel: blad (licht gevuld), afgeronde kom, kraan vanaf de wand met afvoerputje
    const side = wallSide(x0, y0, x1, y1);
    out.push(rectP(x0, y0, x1, y1, '#f1f1f1'));
    const sg = side[1] === '1' ? 1 : -1;
    if (side[0] === 'x') {
      const wx = sg > 0 ? x1 : x0, d = x1 - x0, w = y1 - y0;
      const kx0 = sg > 0 ? x0 + 0.12 * d : x0 + 0.3 * d, kx1 = sg > 0 ? x1 - 0.3 * d : x1 - 0.12 * d;
      out.push(rrect(kx0, y0 + 0.14 * w, kx1, y1 - 0.14 * w, 0.18 * d));
      const tipX = sg > 0 ? kx1 - 60 : kx0 + 60;
      out.push(rectP(wx - sg * 70, cy - 25, wx - sg * 10, cy + 25, '#ffffff'), poly([[wx - sg * 70, cy], [tipX, cy]]));
      out.push(poly([[wx - sg * 50, cy - 45], [wx - sg * 50, cy + 45]]));
      out.push(circ((kx0 + kx1) / 2 - sg * 20, cy, 18));
    } else {
      const wy = sg > 0 ? y1 : y0, d = y1 - y0, w = x1 - x0;
      const ky0 = sg > 0 ? y0 + 0.12 * d : y0 + 0.3 * d, ky1 = sg > 0 ? y1 - 0.3 * d : y1 - 0.12 * d;
      out.push(rrect(x0 + 0.14 * w, ky0, x1 - 0.14 * w, ky1, 0.18 * d));
      const tipY = sg > 0 ? ky1 - 60 : ky0 + 60;
      out.push(rectP(cx - 25, wy - sg * 70, cx + 25, wy - sg * 10, '#ffffff'), poly([[cx, wy - sg * 70], [cx, tipY]]));
      out.push(poly([[cx - 45, wy - sg * 50], [cx + 45, wy - sg * 50]]));
      out.push(circ(cx, (ky0 + ky1) / 2 - sg * 20, 18));
    }
  }
  return out;
}

// v38: lift in de schacht (ruimte met naam "lift"): kooi 1100 x 1400 (lange zijde in de looprichting),
// kooiwand, diagonaalkruis en contragewicht in de bredere zijspleet.
function liftSymbols(model, z0) {
  const out = [];
  const st = { stroke: '#000000', lw: 0.13, layer: 'LIFT' };
  const rect = (x0, y0, x1, y1, fill, lw) => ({ t: 'path', loops: [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]], fill: fill || null, ...st, lw: lw || st.lw });
  for (const r of model.rooms) {
    const rz = r.pts[0][2];
    if (rz < z0 - 50 || rz > z0 + 300 || !/^lift$/i.test(r.name)) continue;
    const xs = r.pts.map((p) => p[0]), ys = r.pts.map((p) => p[1]);
    const bx0 = Math.min(...xs), bx1 = Math.max(...xs), by0 = Math.min(...ys), by1 = Math.max(...ys);
    const along = (by1 - by0) >= (bx1 - bx0) ? 'y' : 'x';
    const W = Math.min(1100, (along === 'y' ? bx1 - bx0 : by1 - by0) - 300), Dp = Math.min(1400, (along === 'y' ? by1 - by0 : bx1 - bx0) - 300);
    const cx = (bx0 + bx1) / 2, cy = (by0 + by1) / 2;
    const [hx, hy] = along === 'y' ? [W / 2, Dp / 2] : [Dp / 2, W / 2];
    const [x0, y0, x1, y1] = [cx - hx, cy - hy, cx + hx, cy + hy];
    out.push(rect(x0, y0, x1, y1, '#ffffff', 0.18));
    out.push(rect(x0 + 40, y0 + 40, x1 - 40, y1 - 40, null, 0.1));
    out.push({ t: 'line', pts: [[x0 + 40, y0 + 40], [x1 - 40, y1 - 40]], ...st, lw: 0.1 });
    out.push({ t: 'line', pts: [[x0 + 40, y1 - 40], [x1 - 40, y0 + 40]], ...st, lw: 0.1 });
    // contragewicht in de bredere spleet naast de kooi
    if (along === 'y') {
      const gl = x0 - bx0, gr = bx1 - x1, left = gl >= gr, g = left ? gl : gr;
      if (g >= 120) { const a = left ? bx0 + (g - 90) / 2 : x1 + (g - 90) / 2; out.push(rect(a, cy - 400, a + 90, cy + 400, '#bdbdbd', 0.1)); }
    } else {
      const gl = y0 - by0, gr = by1 - y1, low = gl >= gr, g = low ? gl : gr;
      if (g >= 120) { const a = low ? by0 + (g - 90) / 2 : y1 + (g - 90) / 2; out.push(rect(cx - 400, a, cx + 400, a + 90, '#bdbdbd', 0.1)); }
    }
  }
  return out;
}

module.exports = { liftSymbols, doorAjar, doorSwings,doorWallLines, stairLines, stairUpper,isLeaf, isDoorPart, isKitchen, kitchenBlocks, sanitairSymbols };
