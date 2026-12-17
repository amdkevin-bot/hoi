// Assembles complete views (geometry + annotations) in model mm.
'use strict';
const G = require('./geom');
const D = require('./draw');
const { LW, SHADOW, HATCH, rollaagHatch } = require('./styles');
const fs = require('fs');
const path = require('path');
const MV = 0; // maaiveld = peil 0 (onderkant deur)
const SYM = require('./symbols');

const S = 100; // 1:100 — paper mm * S = model mm

const txt = (at, str, size, o = {}) => Object.assign({ t: 'text', at, str: String(str), size, anchor: 'middle', rot: 0, layer: 'TEKST' }, o);
const ln = (pts, o = {}) => Object.assign({ t: 'line', pts, stroke: '#000', lw: LW.annot, layer: 'ANNOTATIE' }, o);
const DASHDOT = [6, 1.2, 0.8, 1.2];

// ---------- dimension chain ----------
function dimChain(vals, pos, horizontal, side) {
  // vals: sorted coordinates along the chain; pos: offset coordinate of the dimension line
  const prims = [];
  const v = [...new Set(vals.map((x) => Math.round(x)))].sort((a, b) => a - b);
  if (v.length < 2) return prims;
  const P = (a, b) => (horizontal ? [a, b] : [b, a]);
  const tick = 1.2 * S / 2, ext = 1.5 * S;
  prims.push(ln([P(v[0] - 1.5 * S, pos), P(v[v.length - 1] + 1.5 * S, pos)], { lw: LW.dim, layer: 'MAATVOERING' }));
  for (const x of v) {
    prims.push(ln([P(x - tick, pos - tick), P(x + tick, pos + tick)], { lw: 0.25, layer: 'MAATVOERING' }));
    prims.push(ln([P(x, pos - ext * 0.5 * side), P(x, pos + ext * 0.5 * side)], { lw: LW.dim, layer: 'MAATVOERING' }));
  }
  for (let i = 0; i + 1 < v.length; i++) {
    const m = (v[i] + v[i + 1]) / 2, d = v[i + 1] - v[i];
    // short segments: push the figure outward so it doesn't sit on the ticks
    const tw = String(d).length * 1.1 * S + 1.2 * S;
    let mm = m;
    if (d < tw) mm = i === 0 ? v[0] - tw / 2 - 0.6 * S : i === v.length - 2 ? v[v.length - 1] + tw / 2 + 0.6 * S : m;
    const off = d < tw && mm === m ? 2.9 * S : 0.9 * S;
    const at = horizontal ? [mm, pos + off] : [pos - off, mm];
    prims.push(txt(at, d, 1.8, { rot: horizontal ? 0 : 90, layer: 'MAATVOERING' }));
  }
  return prims;
}

function bubble(c, label) {
  return [
    { t: 'circle', c, r: 2.4 * S, stroke: '#000', lw: LW.annot, fill: '#fff', layer: 'STRAMIEN' },
    txt([c[0], c[1] - 0.9 * S], label, 2.2, { layer: 'STRAMIEN' }),
  ];
}

function levelMarks(levels, nok, u0, u1) {
  const prims = [];
  const all = levels.map((z) => ({ z, label: z === 0 ? '+0' : '+' + z })).concat([{ z: nok, label: '+' + nok }]);
  for (const L of all) {
    prims.push(ln([[u0, L.z], [u1, L.z]], { lw: LW.level, dash: DASHDOT, stroke: '#555', layer: 'PEILMATEN' }));
    const tri = [[u1 - 1.0 * S, L.z + 1.6 * S], [u1 + 1.0 * S, L.z + 1.6 * S], [u1, L.z]];
    prims.push({ t: 'path', loops: [tri], fill: '#fff', stroke: '#000', lw: LW.annot, layer: 'PEILMATEN' });
    prims.push(txt([u1 + 1.6 * S, L.z + 0.6 * S], L.label, 2.2, { anchor: 'start', layer: 'PEILMATEN' }));
  }
  return prims;
}

function gridLinesVertical(grids, map, vBottom, vTop) {
  const prims = [];
  for (const g of grids) {
    const u = map(g.pos);
    prims.push(ln([[u, vBottom], [u, vTop]], { lw: LW.grid, dash: DASHDOT, stroke: '#333', layer: 'STRAMIEN' }));
    prims.push(...bubble([u, vTop + 2.4 * S], g.label));
  }
  return prims;
}

// opening chain along a facade from the cut loops of facade walls
function facadeChain(cutPrims, axisCoord, fixed, tol = 2) {
  // collect edges lying on the line (coord[1-axis] == fixed)
  const iv = [];
  for (const p of cutPrims) {
    if (p.t !== 'path' || (!p.stroke && !p.hatch)) continue;
    if (!/gevel/.test(p.layer)) continue;
    for (const L of p.loops) for (let i = 0; i < L.length; i++) {
      const a = L[i], b = L[(i + 1) % L.length];
      const o = 1 - axisCoord;
      if (Math.abs(a[o] - fixed) < tol && Math.abs(b[o] - fixed) < tol) iv.push([Math.min(a[axisCoord], b[axisCoord]), Math.max(a[axisCoord], b[axisCoord])]);
    }
  }
  iv.sort((a, b) => a[0] - b[0]);
  const merged = [];
  for (const x of iv) {
    if (merged.length && x[0] <= merged[merged.length - 1][1] + 1) merged[merged.length - 1][1] = Math.max(merged[merged.length - 1][1], x[1]);
    else merged.push([...x]);
  }
  return merged.flat();
}

// ---------- MEUBELS UIT DXF ----------
// cfg.meubels = { dxf, lagen (regex op laagnaam), verberg (regex op modelpad), plaatsing: { <levelKey>: { dx, dy, bbox:[x0,y0,x1,y1] } } }
// Alle blokken (INSERT) op de opgegeven lagen binnen bbox worden als lijnwerk in die plattegrond getekend,
// verschoven met (dx, dy) naar de modelcoördinaten.
let meubelDXF = null;
function meubelHide(cfg, level) {
  const m = cfg.meubels;
  if (!m || !m.verberg || !m.plaatsing || !m.plaatsing[level.key]) return null;
  return new RegExp(m.verberg);
}
// cfg.meubels.kopieer = [{ blok, van, naar: [levelKeys], spiegel: true }]: zet een blok uit de ene plattegrond ook in
// andere plattegronden (zelfde modelpositie) en/of gespiegeld om cfg.meubels.spiegelas (de andere woning).
function meubelFlat(cfg, key, blockName) {
  const m = cfg.meubels, R = require('./dxfread');
  if (!meubelDXF) meubelDXF = R.parseDXF(require('path').resolve(cfg._root || '.', m.dxf));
  const pl = m.plaatsing[key];
  if (!pl) return [];
  const lagen = new RegExp(m.lagen || '^Imported blocks');
  const bb = pl.bbox;
  return R.flatten(meubelDXF, (e) => {
    if (e.type !== 'INSERT' || !lagen.test(R.layerOf(e))) return false;
    if (blockName && R.blockOf(e) !== blockName) return false;
    const [x, y] = R.insertPoint(e);
    return !bb || (x >= bb[0] && x <= bb[2] && y >= bb[1] && y <= bb[3]);
  }).map((f) => Object.assign({}, f, { pts: f.pts.map((p) => [p[0] + pl.dx, p[1] + pl.dy]) }));
}
function meubelPrims(cfg, level) {
  const m = cfg.meubels;
  if (!m || !m.dxf || !m.plaatsing) return [];
  let flat = m.plaatsing[level.key] ? meubelFlat(cfg, level.key) : [];
  for (const k of m.kopieer || []) {
    const targets = [k.van, ...(k.naar || [])];
    if (!targets.includes(level.key)) continue;
    const src = meubelFlat(cfg, k.van, k.blok);
    if (level.key !== k.van) flat = flat.concat(src);
    if (k.spiegel && m.spiegelas != null) flat = flat.concat(src.map((f) => Object.assign({}, f, { pts: f.pts.map((p) => [2 * m.spiegelas - p[0], p[1]]) })));
  }
  return flat.map((f) => {
    const pts = f.pts.slice();
    // dichte arceringen uit de blokken (kasten, tafelbladen, zittingen): lichtgrijs vlak dat afdekt wat eronder ligt
    // ook polylijnen op een laag "..._VULLING" (opgeschoonde meubel-DXF in R12, zonder HATCH) zijn vullingen
    if (f.fill || /VULLING$/i.test(f.layer || '')) return { t: 'path', loops: [pts], fill: /WIT_VULLING$/i.test(f.layer || '') ? '#ffffff' : m.vulkleur || '#e4e4e4', stroke: null, layer: 'MEUBILAIR' };
    if (f.closed) pts.push(pts[0]);
    return ln(pts, { lw: m.lijndikte || 0.13, stroke: m.kleur || '#444', layer: 'MEUBILAIR' });
  });
}

// ---------- BALKONS / TERRASSEN ----------
// Groep `Balkons` met `Balkonplaat*` (balkon) en `Terras*` (terras): grijs vlak met omtrek; een balkon krijgt
// een railing (lijn 60 mm binnen de vrije randen) en een stempel "balkon / x m²".
function balconyPrims(model, M, z0) {
  const prims = [];
  const bb = M.bb; // [x0, y0, z0, x1, y1, z1] of the building
  for (const s of model.solids) {
    const mm = /\/Balkons\/(Balkonplaat|Terras)[^/]*$/.exec(s.path);
    if (!mm) continue;
    const top = s.bbox[5];
    if (top < z0 - 300 || top > z0 + 60) continue;
    const [x0, y0, , x1, y1] = s.bbox;
    const balk = mm[1] === 'Balkonplaat';
    prims.push({ t: 'path', loops: [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]], fill: '#e6e6e6', stroke: '#000', lw: 0.25, layer: 'BALKON' });
    if (balk) {
      const o = 60, t = 5;
      // which side is against the facade?
      const sides = { s: Math.abs(y0 - bb[4]) < t || Math.abs(y0 - bb[1]) < t, n: Math.abs(y1 - bb[1]) < t || Math.abs(y1 - bb[4]) < t,
        w: Math.abs(x0 - bb[3]) < t || Math.abs(x0 - bb[0]) < t, e: Math.abs(x1 - bb[0]) < t || Math.abs(x1 - bb[3]) < t };
      const a = [x0 + o, y0 + o], b = [x1 - o, y0 + o], c = [x1 - o, y1 - o], d = [x0 + o, y1 - o];
      let path;
      if (sides.s) path = [[x0 + o, y0], d, c, [x1 - o, y0]];
      else if (sides.n) path = [[x0 + o, y1], a, b, [x1 - o, y1]];
      else if (sides.w) path = [[x0, y0 + o], b, c, [x0, y1 - o]];
      else if (sides.e) path = [[x1, y0 + o], a, d, [x1, y1 - o]];
      else path = [a, b, c, d, a];
      prims.push(ln(path, { lw: 0.25, stroke: '#000', layer: 'BALKON' }));
    }
    const area = ((x1 - x0) * (y1 - y0) / 1e6).toFixed(1);
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    prims.push(txt([cx, cy + 0.4 * S], balk ? 'balkon' : 'terras', 2.0, { layer: 'RUIMTES' }));
    prims.push(txt([cx, cy - 2.0 * S], area + ' m²', 1.8, { layer: 'RUIMTES' }));
  }
  return prims;
}

// ---------- PLAN ----------
// kort ruimtenummer voor de plattegrond: '1.0.03' -> '03'; ruimtes buiten de woningen ('0.0.02') -> 'B2'
function ruimteLabel(nr) {
  const p = String(nr).split('.');
  if (p.length < 3) return String(nr);
  return p[0] === '0' ? 'B' + String(Number(p[2])) : p[2];
}

function plan(model, M, cfg, level) {
  const z0 = level.z, zc = z0 + cfg.plancut;
  const view = G.makeView('plan');
  // VO: geen los meubilair; deurbladen worden apart (dicht) getekend
  // VO-plattegrond: geen meubilair, geen deuren (bladen, kozijntjes, beslag): deur = witte opening.
  // De keuken wordt vervangen door een eenvoudig blok van 600 diep (SYM.kitchenBlocks).
  const solids = model.solids.filter((s) => s.cat !== 'meubel' && !SYM.isLeaf(s, z0) && !SYM.isDoorPart(s) && !SYM.isKitchen(s)
    && !/\/Vloerafwerking\/|\/Halvloer/.test(s.path) // vloerafwerking geeft alleen ruis in een VO
    && !(meubelHide(cfg, level) && meubelHide(cfg, level).test(s.path)) // vervangen door de meubels uit de DXF
    && !/\/(Wastafel|Douche|Toiletpot)[^/]*$/i.test(s.path) // eigen symbool (SYM.sanitairSymbols)
    && !/\/Balkons\//.test(s.path) // balkons/terrassen: eigen symbool (balconyPrims)
    && !PLINT_ONDER.test(s.path) // plint/fundering onder maaiveld: niet in plattegronden (ook niet in de kelder)
    && !/\/Dak\/(?:[^/]*\/)*[^/]*(Goot|HWA|Boeiboord|Kantpan|Daktrim|Windveer|Hemelwater)[^/]*$/.test(s.path)); // dak in plattegrond: alleen de dakvlakken
  const near = -zc, far = -(z0 - 200);
  const prims = [];
  // floor surfaces first, then the tile hatch, then everything standing on the floor (sanitair etc.)
  const pf = D.projFaces(solids, view, near, far, 'plan');
  const isFloor = (f) => f.solid.bbox[5] <= z0 + 30;
  prims.push(...pf.filter(isFloor).map((f) => f.prim));
  const tileRe = new RegExp(cfg.tegelRuimtes || 'badkamer|toilet', 'i');
  for (const r of model.rooms) {
    const rz = r.pts[0][2];
    if (rz < z0 - 50 || rz > z0 + 300 || !tileRe.test(r.name)) continue;
    prims.push({ t: 'path', loops: [r.pts.map((p) => [p[0], p[1]])], hatch: 'tegel', stroke: null, layer: 'TEGELWERK' });
  }
  prims.push(...pf.filter((f) => !isFloor(f)).map((f) => f.prim));
  prims.push(...meubelPrims(cfg, level));
  prims.push(...balconyPrims(model, M, z0));
  const cut = D.cutPrims(solids, view, -zc, M, 'DOORSNEDE', { hatch: { dak: 'kapsnede' } });
  const wallLoops = [];
  for (const p of cut) if (p.t === 'path' && (p.stroke || p.hatch) && /DOORSNEDE-(gevel|binnenwand|kzst|hsb)$/.test(p.layer)) wallLoops.push(...p.loops);
  // keuken en sanitair vóór de wanden tekenen: de wandlijn ligt altijd boven de lijn van de keuken
  prims.push(...SYM.kitchenBlocks(model, z0, wallLoops, cfg.keukenDiepte || 600));
  prims.push(...SYM.sanitairSymbols(model, z0, wallLoops));
  prims.push(...SYM.liftSymbols(model, z0));
  prims.push(...cut);
  const lvRooms = model.rooms.filter((r) => r.pts[0][2] >= z0 - 50 && r.pts[0][2] <= z0 + 300).map((r) => ({ name: r.name, loop: r.pts.map((p) => [p[0], p[1]]) }));
  if (cfg.doorSwings) prims.push(...SYM.doorSwings(model, z0, wallLoops, lvRooms));
  else prims.push(...SYM.doorWallLines(model, z0, wallLoops));
  // standaard: elk deurblad als smalle wig op kier (zonder draaiboog), boven de wandlijnen; "deuren": "opening" = alleen witte opening
  if (!cfg.doorSwings && cfg.deuren !== 'opening') prims.push(...SYM.doorAjar(model, z0, wallLoops, lvRooms, cfg.deurHoek || 15));
  // hoogtelijnen onder de kap: stippellijn waar de onderkant dak op <h> boven deze vloer ligt
  const levelRooms = model.rooms.filter((r) => r.pts[0][2] >= z0 - 50 && r.pts[0][2] <= z0 + 300);
  const hLabels = [];
  let kapDims = [], kapBox = null;
  let kapKetenY = null, kapKetenX = null;
  if (levelRooms.length) {
    const rb = D.bboxOf([{ t: 'path', loops: levelRooms.map((r) => r.pts.map((p) => [p[0], p[1]])) }]);
    const maatH = cfg.kapMaat === undefined ? 2600 : cfg.kapMaat; // hoogte waarvan de breedte tussen de lijnen gemaatvoerd wordt
    const maatY = [], maatX = [];
    for (const h of cfg.kapHoogtes || [2300, 2600]) {
      const zh = z0 + h;
      for (const s of model.solids.filter((x) => x.cat === 'dak')) {
        if (zh < s.bbox[2] || zh > s.bbox[5]) continue;
        const under = { faces: s.faces.filter((f) => f.n && f.n[2] * (s.flip ? -1 : 1) < -0.3) };
        for (const [a, b] of G.cutSolid(under, view, -zh)) {
          // clip to the floor area of this level
          const ax = Math.max(Math.min(a[0], b[0]), rb[0]), bx = Math.min(Math.max(a[0], b[0]), rb[2]);
          const ay = Math.max(Math.min(a[1], b[1]), rb[1]), by = Math.min(Math.max(a[1], b[1]), rb[3]);
          if (bx - ax < 100 && by - ay < 100) continue;
          if (a[1] < rb[1] - 1 && b[1] < rb[1] - 1 || a[1] > rb[3] + 1 && b[1] > rb[3] + 1) continue;
          const horiz = Math.abs(b[0] - a[0]) >= Math.abs(b[1] - a[1]);
          const p0 = horiz ? [ax, a[1]] : [a[0], ay], p1 = horiz ? [bx, a[1]] : [a[0], by];
          prims.push(ln([p0, p1], { lw: 0.13, dash: [3, 1.2], stroke: '#8a8a8a', layer: 'HOOGTELIJNEN' }));
          hLabels.push({ p0, p1, horiz, str: h + ' mm' });
          if (h === maatH) { if (horiz) maatY.push(p0[1]); else maatX.push(p0[0]); }
        }
      }
    }
    // maat tussen de twee lijnen op maatH (bijv. de 1800-eis voor een slaapkamer onder de kap)
    const uniq = (a) => [...new Set(a.map(Math.round))].sort((p, q) => p - q);
    const my = uniq(maatY), mx = uniq(maatX);
    // maat bij de eindgevel (links), op de eerste plek vrij van meubels en wanden
    const fb = prims.filter((p) => p.layer === 'MEUBILAIR' || p.layer === 'SANITAIR').map((p) => D.bboxOf([p]));
    for (const r of lvRooms) if (tileRe.test(r.name)) fb.push(D.bboxOf([{ t: 'path', loops: [r.loop] }])); // niet door badkamer/toilet
    const wl = []; for (const p of prims) if (p.t === 'path' && /DOORSNEDE-(gevel|binnenwand|kzst|hsb)$/.test(p.layer || '')) wl.push(...p.loops);
    const freeAt = (pos, lo, hi, vert) => {
      const box = vert ? [pos - 2.4 * S, lo, pos + 0.4 * S, hi] : [lo, pos - 0.4 * S, hi, pos + 2.4 * S];
      if (fb.some((b) => box[2] > b[0] && box[0] < b[2] && box[3] > b[1] && box[1] < b[3])) return false;
      for (let t = 0; t <= 1; t += 0.05) { const q = vert ? [pos, lo + (hi - lo) * t] : [lo + (hi - lo) * t, pos]; if (wl.some((L) => G.pointInPoly(q, L))) return false; }
      return true;
    };
    // geen vrije plek: kies de positie die de minste meubels kruist (en niet in een wand ligt)
    const hits = (pos, lo, hi, vert) => {
      const box = vert ? [pos - 2.4 * S, lo, pos + 0.4 * S, hi] : [lo, pos - 2.4 * S, hi, pos + 0.4 * S];
      let n = 0; for (const b of fb) if (box[2] > b[0] && box[0] < b[2] && box[3] > b[1] && box[1] < b[3]) n += Math.min(b[2] - b[0], b[3] - b[1]) < 3 * S ? 1 : 3;
      for (let t = 0; t <= 1; t += 0.05) for (const off of [0, -1.2 * S, -2.4 * S, 0.5 * S]) { const q = vert ? [pos + off, lo + (hi - lo) * t] : [lo + (hi - lo) * t, pos + off]; if (wl.some((L) => G.pointInPoly(q, L))) return Infinity; }
      return n;
    };
    const pick = (lo, hi, a, b, vert) => {
      for (let o = 3; o < 40; o += 0.5) if (freeAt(a + o * S, lo, hi, vert)) return a + o * S;
      // blijf binnen de ruimte aan de eindgevel (bijv. slaapkamer 1)
      const mid = (lo + hi) / 2, probe = vert ? [a + 4 * S, mid] : [mid, a + 4 * S];
      const room = lvRooms.find((r) => G.pointInPoly(probe, r.loop));
      const rbb = room ? D.bboxOf([{ t: 'path', loops: [room.loop] }]) : null;
      const lim = rbb ? (vert ? rbb[2] : rbb[3]) - 0.6 * S : Infinity;
      let best = a + 5 * S, bs = Infinity;
      for (let o = 3; o < 40 && a + o * S <= lim; o += 0.5) { const h = hits(a + o * S, lo, hi, vert); if (h < bs) { bs = h; best = a + o * S; } }
      return best;
    };
    if (my.length >= 2) { const pos = pick(my[0], my[my.length - 1], rb[0], rb[2], true); kapDims = dimChain([my[0], my[my.length - 1]], pos, false, 1); kapBox = [pos - 2.4 * S, my[0], pos + 0.6 * S, my[my.length - 1]]; }
    if (mx.length >= 2) { const pos = pick(mx[0], mx[mx.length - 1], rb[1], rb[3], false); kapDims = dimChain([mx[0], mx[mx.length - 1]], pos, true, 1); kapBox = [mx[0], pos - 0.6 * S, mx[mx.length - 1], pos + 2.4 * S]; }
    // cfg.kapMaatBuiten: de breedte tussen de 2600-lijnen als keten buiten de plattegrond i.p.v. erin
    if (cfg.kapMaatBuiten) { kapDims = []; kapBox = null; if (my.length >= 2) kapKetenY = [my[0], my[my.length - 1]]; if (mx.length >= 2) kapKetenX = [mx[0], mx[mx.length - 1]]; }
    prims.push(...kapDims);
  }
  const stairPrims = SYM.stairLines(model, z0, zc);
  prims.push(...stairPrims);
  prims.push(...SYM.stairUpper(model, z0, zc)); // treden van de trap die op deze verdieping aankomt
  // dakramen (groepen onder /Dakramen/) boven deze verdieping: gestippelde omtrek in de plattegrond
  {
    const nextZ = Math.min(Infinity, ...cfg.levels.map((l) => l.z).filter((z) => z > z0));
    const dr = {};
    for (const s of model.solids) {
      const m = /^(.*\/Dakramen\/[^/]+)/.exec(s.path);
      if (!m || s.bbox[5] < z0 + 300 || s.bbox[2] >= nextZ) continue;
      const b = dr[m[1]] || (dr[m[1]] = [Infinity, Infinity, -Infinity, -Infinity]);
      b[0] = Math.min(b[0], s.bbox[0]); b[1] = Math.min(b[1], s.bbox[1]); b[2] = Math.max(b[2], s.bbox[3]); b[3] = Math.max(b[3], s.bbox[4]);
    }
    for (const b of Object.values(dr)) prims.push(ln([[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]], [b[0], b[1]]], { lw: 0.18, dash: [2, 1], stroke: '#000', layer: 'DAKRAAM' }));
  }
  const stairBoxes = model.solids.filter((s) => s.cat === 'trap' && (Math.abs(s.bbox[2] - z0) < 120 || (z0 - s.bbox[5] > -20 && z0 - s.bbox[5] < 400 && z0 - s.bbox[2] > 1000))).map((s) => [s.bbox[0], s.bbox[1], s.bbox[3], s.bbox[4]]);
  // één gezamenlijke trap-bbox alleen bij één trap per laag (bij meerdere trappen zou die het hele blok beslaan)
  if (stairPrims.length && stairBoxes.length <= 1) { const b = D.bboxOf(stairPrims); stairBoxes.push(b); }
  // meest centrale punt van een ruimte (grootste afstand tot de randen) waar de stempel vrij van de trap staat
  const segDist = (p, a, b) => {
    const dx = b[0] - a[0], dy = b[1] - a[1], l2 = dx * dx + dy * dy;
    const t = l2 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2)) : 0;
    return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
  };
  // meubels (uit de meubel-DXF) als obstakel: de stempel zoekt eerst een plek vrij van trap én meubels
  const furnBoxes = prims.filter((p) => p.layer === 'MEUBILAIR' || p.layer === 'SANITAIR').map((p) => D.bboxOf([p]));
  if (kapBox) furnBoxes.push(kapBox);
  const hitAny = (boxes, x, y, hw, hh) => boxes.some((sb) => x + hw > sb[0] && x - hw < sb[2] && y + hh > sb[1] && y - hh < sb[3]);
  const centralPoint = (L, rb, hw, hh) => centralPoint0(L, rb, hw, hh, true) || centralPoint0(L, rb, hw, hh, false);
  const centralPoint0 = (L, rb, hw, hh, avoidFurn) => {
    let best = null, bd = -1;
    const st = Math.max(50, Math.min(rb[2] - rb[0], rb[3] - rb[1]) / 40);
    for (let x = rb[0] + st / 2; x < rb[2]; x += st) for (let y = rb[1] + st / 2; y < rb[3]; y += st) {
      const p = [x, y];
      if (!G.pointInPoly(p, L)) continue;
      if (hitAny(stairBoxes, x, y, hw, hh) || (avoidFurn && hitAny(furnBoxes, x, y, hw, hh))) continue;
      let d = Infinity;
      for (let i = 0; i < L.length; i++) d = Math.min(d, segDist(p, L[i], L[(i + 1) % L.length]));
      if (avoidFurn && d < hh) continue; // uitwijken voor meubels alleen als de stempel dan nog in de ruimte past
      if (d > bd) { bd = d; best = p; }
    }
    return best;
  };
  const [x0, y0, , x1, y1] = M.bb;
  // rooms
  const roomList = [];
  for (const r of model.rooms) {
    const rz = r.pts[0][2];
    if (rz < z0 - 50 || rz > z0 + 300) continue;
    const L = r.pts.map((p) => [p[0], p[1]]);
    const area = Math.abs(G.polyArea2(L)) / 1e6;
    let c = G.centroid2(L);
    const rb = D.bboxOf([{ t: 'path', loops: [L] }]);
    // keep the stamp clear of the stair (walking line, arrow): move it to the most central free spot in the room
    const area0 = Math.abs(G.polyArea2(L)) / 1e6;
    const hw = cfg.ruimteStijl === 'nummer' ? 2.2 * S : Math.max(r.name.length * 2.0 * 0.26, (area0.toFixed(1) + ' m2').length * 1.8 * 0.26, String(r.nr).length * 1.8 * 0.26) * S + 0.2 * S, hh = cfg.ruimteStijl === 'nummer' ? 2.2 * S : 4 * S;
    const onStair = hitAny(stairBoxes, c[0], c[1], hw, hh) || hitAny(furnBoxes, c[0], c[1], hw, hh);
    if (!G.pointInPoly(c, L) || onStair) {
      const p = centralPoint(L, rb, hw, hh);
      if (p) c = p; else if (!G.pointInPoly(c, L)) c = [(rb[0] + rb[2]) / 2, (rb[1] + rb[3]) / 2];
    }
    for (const sb of stairBoxes) {
      const hit = c[0] + hw > sb[0] && c[0] - hw < sb[2] && c[1] + hh > sb[1] && c[1] - hh < sb[3];
      if (!hit) continue;
      const right = rb[2] - sb[2], left = sb[0] - rb[0];
      c = [right >= left ? (sb[2] + rb[2]) / 2 : (rb[0] + sb[0]) / 2, c[1]];
    }
    if (cfg.ruimteStijl === 'nummer') {
      // presentatiestijl: alleen het ruimtenummer in de plattegrond, naam en m² in de ruimtestaat naast de tekening
      const lab = ruimteLabel(r.nr);
      prims.push(txt([c[0], c[1] - 1.0 * S], lab, 2.8, { layer: 'RUIMTES', weight: 'bold' }));
      roomList.push({ label: lab, name: r.name, area, nr: r.nr });
    } else {
      prims.push(txt([c[0], c[1] + 1.6 * S], area.toFixed(1).replace('.', '.') + ' m²', 1.8, { layer: 'RUIMTES' }));
      prims.push(txt([c[0], c[1] - 0.6 * S], r.name, 2.0, { layer: 'RUIMTES', weight: 'bold' }));
      prims.push(txt([c[0], c[1] - 2.8 * S], r.nr, 1.8, { layer: 'RUIMTES' }));
    }
  }
  // ---- hoogtelabels onder de kap: vrij van stempels, wanden, maten en meubels ----
  const stampBoxes = prims.filter((p) => p.layer === 'RUIMTES' && p.t === 'text').map((p) => {
    const w = p.str.length * p.size * 0.3 * S; return [p.at[0] - w - 0.3 * S, p.at[1] - 0.5 * S, p.at[0] + w + 0.3 * S, p.at[1] + p.size * S];
  });
  const kapBoxes = kapBox ? [kapBox].map((b) => [b[0] - 0.6 * S, b[1] - 0.6 * S, b[2] + 0.6 * S, b[3] + 0.6 * S]) : [];
  const doorBoxes = prims.filter((p) => /^DEUREN/.test(p.layer || '') && p.t === 'path').map((p) => D.bboxOf([p]));
  const inWall = (x, y) => wallLoops.some((L) => G.pointInPoly([x, y], L));
  const labelPlaced = [];
  const tileLoops = lvRooms.filter((r) => tileRe.test(r.name)).map((r) => r.loop);
  for (const hl of hLabels) {
    const w = hl.str.length * 1.6 * 0.55 * S, hgt = 1.6 * S;
    const dir = hl.horiz ? [1, 0] : [0, 1];
    const L = hl.horiz ? hl.p1[0] - hl.p0[0] : hl.p1[1] - hl.p0[1];
    let done = false;
    for (let t = 2.5 * S; t < L - w && !done; t += 1.0 * S) {
      const x = hl.p0[0] + dir[0] * t, y = hl.p0[1] + dir[1] * t + 0.4 * S;
      const box = [x - 0.2 * S, y - 0.3 * S, x + w + 0.2 * S, y + hgt];
      const hitB = (bs) => bs.some((b) => box[2] > b[0] && box[0] < b[2] && box[3] > b[1] && box[1] < b[3]);
      if (hitB(stampBoxes) || hitB(kapBoxes) || hitB(furnBoxes) || hitB(labelPlaced) || hitB(stairBoxes) || hitB(doorBoxes)) continue;
      let wallHit = false;
      for (let q = 0; q <= 1 && !wallHit; q += 0.1) for (const yy of [box[1], (box[1] + box[3]) / 2, box[3]]) if (inWall(box[0] + (box[2] - box[0]) * q, yy)) { wallHit = true; break; }
      if (wallHit) continue;
      if (tileLoops.some((T) => [[box[0], box[1]], [box[2], box[1]], [box[0], box[3]], [box[2], box[3]]].some((q) => G.pointInPoly(q, T)))) continue;
      // per woning (tussen twee wanden) één label per lijn
      prims.push(txt([x, y], hl.str, 1.6, { anchor: 'start', layer: 'HOOGTELIJNEN', color: '#6a6a6a' }));
      labelPlaced.push(box);
      done = true;
    }
  }
  // ---- binnenmaten per ruimte ----
  if (cfg.binnenmaten !== false) {
    const skip = new RegExp(cfg.binnenmatenNiet || 'toilet|overloop|meterkast|trapkast', 'i');
    const kitchenBoxes = prims.filter((p) => p.layer === 'KEUKEN' && p.t === 'path').map((p) => D.bboxOf([p]));
    const obst = stampBoxes.concat(furnBoxes, kitchenBoxes, stairBoxes, kapBoxes, doorBoxes, labelPlaced);
    const spans = (L, horiz, c) => { // intervallen van de ruimte op lijn c
      const xs = [];
      for (let i = 0; i < L.length; i++) {
        const a = L[i], b = L[(i + 1) % L.length];
        const ka = horiz ? a[1] : a[0], kb = horiz ? b[1] : b[0];
        if ((ka <= c) === (kb <= c)) continue;
        const t = (c - ka) / (kb - ka);
        xs.push(horiz ? a[0] + t * (b[0] - a[0]) : a[1] + t * (b[1] - a[1]));
      }
      xs.sort((p, q) => p - q);
      const iv = [];
      for (let i = 0; i + 1 < xs.length; i += 2) iv.push([xs[i], xs[i + 1]]);
      return iv;
    };
    for (const r of levelRooms) {
      if (skip.test(r.name)) continue;
      const L = r.pts.map((p) => [p[0], p[1]]);
      const rb = D.bboxOf([{ t: 'path', loops: [L] }]);
      for (const horiz of [true, false]) {
        const lo = horiz ? rb[1] : rb[0], hi = horiz ? rb[3] : rb[2];
        let best = null, bestScore = -Infinity;
        for (const off of [4, 6, 8, 10, 12, 14, 16, 20, 24, 30, 36]) for (const sgn of [1, -1]) {
          const c = sgn > 0 ? lo + off * S / 2 : hi - off * S / 2;
          if (c <= lo + 100 || c >= hi - 100) continue;
          const iv = spans(L, horiz, c);
          if (!iv.length) continue;
          const seg = iv.reduce((a, b) => (b[1] - b[0] > a[1] - a[0] ? b : a));
          const d = seg[1] - seg[0];
          if (d < 600) continue;
          const tl = String(Math.round(d)).length * 0.5 * S, mid = (seg[0] + seg[1]) / 2;
          const line = horiz ? [seg[0], c - 0.3 * S, seg[1], c + 0.3 * S] : [c - 0.3 * S, seg[0], c + 0.3 * S, seg[1]];
          const tb = horiz ? (sgn > 0 ? [mid - tl, c, mid + tl, c + 2.4 * S] : [mid - tl, c - 2.4 * S, mid + tl, c])
            : (sgn > 0 ? [c, mid - tl, c + 2.4 * S, mid + tl] : [c - 2.4 * S, mid - tl, c, mid + tl]);
          let hits = 0;
          for (const b of obst) { if (line[2] > b[0] && line[0] < b[2] && line[3] > b[1] && line[1] < b[3]) hits++; if (tb[2] > b[0] && tb[0] < b[2] && tb[3] > b[1] && tb[1] < b[3]) hits += 2; }
          // langste maat (echte binnenmaat), zonder botsingen, dicht bij de wand
          const score = d - hits * 100000 - off * 10;
          if (score > bestScore) { bestScore = score; best = { c, seg, sgn }; }
        }
        if (!best || bestScore < -50000) continue;
        const { c, seg, sgn } = best;
        const P = (u) => (horiz ? [u, c] : [c, u]);
        const tick = 0.6 * S;
        prims.push(ln([P(seg[0]), P(seg[1])], { lw: 0.1, stroke: '#555', layer: 'BINNENMATEN' }));
        for (const u of seg) prims.push(ln([horiz ? [u - tick, c - tick] : [c - tick, u - tick], horiz ? [u + tick, c + tick] : [c + tick, u + tick]], { lw: 0.2, stroke: '#555', layer: 'BINNENMATEN' }));
        const m = (seg[0] + seg[1]) / 2, d = Math.round(seg[1] - seg[0]);
        // maatcijfer aan de kant van de ruimte (niet in de wand)
        const at = horiz ? [m, sgn > 0 ? c + 0.6 * S : c - 2.0 * S] : [sgn > 0 ? c + 1.9 * S : c - 0.6 * S, m];
        prims.push(txt(at, d, 1.6, { rot: horiz ? 0 : 90, layer: 'BINNENMATEN', color: '#333' }));
      }
    }
  }
  // hoofdmaten: een paar grote binnenmaten per verdieping uit project.json (presentatie)
  const hm = cfg.hoofdmaten && cfg.hoofdmaten[level.key];
  if (hm) for (const d of hm) prims.push(...dimChain(d.maten, d.op, d.richting === 'h', 1));
  // dimension chains
  const front = facadeChain(cut, 0, y0), back = facadeChain(cut, 0, y1);
  const west = facadeChain(cut, 1, x0), east = facadeChain(cut, 1, x1);
  const gx = M.gridsX.map((g) => g.pos), gy = M.gridsY.map((g) => g.pos);
  // keep the chains clear of balconies/terraces that stick out of the facade
  const st = { s: 0, n: 0, w: 0, e: 0 };
  for (const s of model.solids) if (/\/Balkons\//.test(s.path)) {
    st.w = Math.max(st.w, x0 - s.bbox[0]); st.e = Math.max(st.e, s.bbox[3] - x1);
    st.s = Math.max(st.s, y0 - s.bbox[1]); st.n = Math.max(st.n, s.bbox[4] - y1);
  }
  const step = 7 * S, oN = 18 * S + st.n, oE = 18 * S + st.e;
  // wandmaten: ketens door de woning met wanddiktes en ruimtematen, buiten de plattegrond getekend.
  // cfg.wandmaatY[level] = lijst y-lijnen (keten onder de voorgevel), cfg.wandmaatX[level] = lijst x-lijnen (keten links).
  // Een item mag ook { op, extra: [coördinaten] } zijn om een punt zonder wand (bijv. erfgrens) mee te nemen.
  const chainLoops = [];
  for (const p of cut) if (p.t === 'path' && (p.stroke || p.hatch || p.fill) && /^DOORSNEDE-/.test(p.layer || '') && !/-(glas|kozijn|trap|dak)$/.test(p.layer)) chainLoops.push(...p.loops);
  const cutChain = (c, horiz, extra) => {
    const iv = [];
    for (const Lw of chainLoops) {
      const xs = [];
      for (let i = 0; i < Lw.length; i++) {
        const a = Lw[i], b = Lw[(i + 1) % Lw.length];
        const ka = horiz ? a[1] : a[0], kb = horiz ? b[1] : b[0];
        if ((ka <= c) === (kb <= c)) continue;
        xs.push(horiz ? a[0] + (c - ka) / (kb - ka) * (b[0] - a[0]) : a[1] + (c - ka) / (kb - ka) * (b[1] - a[1]));
      }
      xs.sort((p, q) => p - q);
      for (let i = 0; i + 1 < xs.length; i += 2) iv.push([xs[i], xs[i + 1]]);
    }
    iv.sort((p, q) => p[0] - q[0]);
    const mg = [];
    for (const x of iv) { if (mg.length && x[0] <= mg[mg.length - 1][1] + 1) mg[mg.length - 1][1] = Math.max(mg[mg.length - 1][1], x[1]); else mg.push([...x]); }
    return mg.flat().concat(extra || []).sort((p, q) => p - q);
  };
  const asList = (v) => (v == null ? [] : Array.isArray(v) ? v : [v]).map((it) => (typeof it === 'number' ? { op: it } : it));
  const wyl = asList(cfg.wandmaatY && cfg.wandmaatY[level.key]), wxl = asList(cfg.wandmaatX && cfg.wandmaatX[level.key]);
  wyl.forEach((it, i) => prims.push(...dimChain(cutChain(it.op, true, it.extra), y0 - 18 * S - st.s - i * step, true, 1)));
  wxl.forEach((it, i) => prims.push(...dimChain(cutChain(it.op, false, it.extra), x0 - 18 * S - st.w - i * step, false, 1)));
  if (kapKetenY) { prims.push(...dimChain(kapKetenY, x0 - 18 * S - st.w - wxl.length * step, false, 1)); wxl.push({}); }
  if (kapKetenX) { prims.push(...dimChain(kapKetenX, y0 - 18 * S - st.s - wyl.length * step, true, 1)); wyl.push({}); }
  const oS = 18 * S + st.s + wyl.length * step, oW = 18 * S + st.w + wxl.length * step;
  // "gevelmaten": false laat de kozijnmaten langs de gevels weg (presentatie); stramien- en totaalmaat blijven
  const fc = cfg.gevelmaten !== false, k1 = fc ? 1 : 0, k2 = k1 + 1;
  if (fc) prims.push(...dimChain(front, y0 - oS, true, 1), ...dimChain(back, y1 + oN, true, 1), ...dimChain(west, x0 - oW, false, 1), ...dimChain(east, x1 + oE, false, 1));
  prims.push(...dimChain([x0, ...gx, x1], y0 - oS - k1 * step, true, 1), ...dimChain([x0, x1], y0 - oS - k2 * step, true, 1));
  prims.push(...dimChain([x0, ...gx, x1], y1 + oN + k1 * step, true, 1), ...dimChain([x0, x1], y1 + oN + k2 * step, true, 1));
  prims.push(...dimChain([y0, ...gy, y1], x0 - oW - k1 * step, false, 1), ...dimChain([y0, y1], x0 - oW - k2 * step, false, 1));
  prims.push(...dimChain([y0, ...gy, y1], x1 + oE + k1 * step, false, 1), ...dimChain([y0, y1], x1 + oE + k2 * step, false, 1));
  // grids with bubbles both ends
  const gS = oS + k2 * step + 6 * S, gN = oN + k2 * step + 6 * S, gW = oW + k2 * step + 6 * S, gE = oE + k2 * step + 6 * S;
  for (const g of M.gridsX) {
    prims.push(ln([[g.pos, y0 - gS], [g.pos, y1 + gN]], { lw: LW.grid, dash: DASHDOT, stroke: '#333', layer: 'STRAMIEN' }));
    prims.push(...bubble([g.pos, y0 - gS - 2.4 * S], g.label), ...bubble([g.pos, y1 + gN + 2.4 * S], g.label));
  }
  for (const g of M.gridsY) {
    prims.push(ln([[x0 - gW, g.pos], [x1 + gE, g.pos]], { lw: LW.grid, dash: DASHDOT, stroke: '#333', layer: 'STRAMIEN' }));
    prims.push(...bubble([x0 - gW - 2.4 * S, g.pos], g.label), ...bubble([x1 + gE + 2.4 * S, g.pos], g.label));
  }
  // section marks
  for (const sec of cfg.sections) {
    let a, b, dir;
    if (sec.axis === 'y') { a = [[x0 - gW - 9 * S, sec.at], [x0 - gW - 5.5 * S, sec.at]]; b = [[x1 + gE + 5.5 * S, sec.at], [x1 + gE + 9 * S, sec.at]]; dir = [0, sec.look === '+' ? 1 : -1]; }
    else { a = [[sec.at, y0 - gS - 9 * S], [sec.at, y0 - gS - 5.5 * S]]; b = [[sec.at, y1 + gN + 5.5 * S], [sec.at, y1 + gN + 9 * S]]; dir = [sec.look === '+' ? 1 : -1, 0]; }
    for (const seg of [a, b]) {
      prims.push(ln(seg, { lw: 0.5, layer: 'DOORSNEDELIJN' }));
      const m = seg[0];
      const tip = [m[0] + dir[0] * 3 * S, m[1] + dir[1] * 3 * S];
      const side = [dir[1] * 1.5 * S, dir[0] * 1.5 * S];
      prims.push({ t: 'path', loops: [[[m[0] + side[0], m[1] + side[1]], [m[0] - side[0], m[1] - side[1]], tip]], fill: '#000', stroke: '#000', lw: 0.1, layer: 'DOORSNEDELIJN' });
      prims.push(txt([m[0] - dir[0] * 2.5 * S + (sec.axis === 'y' ? 0 : 0), m[1] - dir[1] * 2.5 * S - 0.8 * S], sec.name, 2.2, { layer: 'DOORSNEDELIJN' }));
    }
  }
  return { prims, title: level.name, rooms: roomList, levelName: level.name };
}

// ---------- ELEVATION / SECTION ----------
// plint/fundering tot onder het maaiveld (modelgroep Gevel_Plint_Onder): wel in de gevel, ook al ligt hij onder peil
const PLINT_ONDER = /\/Gevel_Plint_Onder\//;
// prims verticaal verschuiven (staffage op het maaiveld zetten)
function schuif(arr, dz) {
  if (!dz) return arr;
  const P = (q) => [q[0], q[1] + dz];
  return arr.map((p) => {
    if (p.loops) return { ...p, loops: p.loops.map((L) => L.map(P)) };
    if (p.pts) return { ...p, pts: p.pts.map(P) };
    if (p.c) return { ...p, c: P(p.c) };
    if (p.at) return { ...p, at: P(p.at) };
    return p;
  });
}
const napStr = (m) => (m < 0 ? '-' : '+') + Math.abs(m).toFixed(2).replace('.', ',');
// maaiveldhoogtes (t.o.v. peil en NAP) bij de beide gevelhoeken en het laagste punt daartussen
function maaiveldMaten(prof, u0, u1, nap) {
  const out = [], at = (u) => { let b = prof[0]; for (const q of prof) if (Math.abs(q[0] - u) < Math.abs(b[0] - u)) b = q; return b; };
  const pts = [at(u0 + 600), at(u1 - 600)];
  for (const [u, z] of pts) {
    if (Math.abs(z) < 30) continue;
    const s = 1.6 * S;
    // onder de maaiveldlijn (in de grijze band), driehoek met de punt op het maaiveld
    out.push({ t: 'path', loops: [[[u, z], [u - 0.9 * s, z - 1.2 * s], [u + 0.9 * s, z - 1.2 * s]]], fill: '#ffffff', stroke: '#000', lw: 0.13, layer: 'PEILMATEN' });
    const str = 'mv ' + (z >= 0 ? '+' : '-') + Math.abs(Math.round(z)) + ' (NAP ' + napStr(nap + z / 1000) + ')';
    out.push(txt([u, z - 1.2 * s - 2.2 * S], str, 1.6, { layer: 'PEILMATEN' }));
  }
  return out;
}
function elevation(model, M, cfg, side, opts = {}) {
  const view = G.makeView(side);
  const prims = [];
  const sec = opts.section;
  const near = sec ? (sec.look === '+' ? 1 : -1) * sec.at : -Infinity;
  // ground strip
  const ext = [];
  for (const s of model.solids) for (const c of [[s.bbox[0], s.bbox[1]], [s.bbox[3], s.bbox[4]]]) ext.push(G.dot(view.u, [c[0], c[1], 0]));
  const u0 = Math.min(...ext), u1 = Math.max(...ext);
  const solids = model.solids.filter((s) => s.cat !== 'meubel');
  // sfeer (cfg.gevelSfeer !== false): bomen achter en naast het gebouw als lijntekening, brede grijze maaiveldband
  const sfeer = cfg.gevelSfeer !== false;
  const gx0 = u0 - (sfeer ? (sec ? 70 : 45) : 25) * S, gx1 = u1 + (sfeer ? 45 : 25) * S;
  const kleur = cfg.gevelBomen !== 'lijn';
  let grond;
  // maaiveld uit het model (groep /Maaiveld/): profiel langs de gevel (800 voor het gevelvlak) of in het snijvlak
  const T = model.terrein;
  let prof = null, gz = () => MV;
  if (T) {
    const W = (u, d) => [u * view.u[0] + d * view.d[0], u * view.u[1] + d * view.d[1]];
    let dAt;
    if (sec) dAt = () => near;
    else {
      const iv = solids.filter((s) => s.cat === 'gevel' && !s.huid && s.bbox[2] < 500 && (s.bbox[5] > 1 || PLINT_ONDER.test(s.path))).map((s) => {
        const a = G.toView(view, [s.bbox[0], s.bbox[1], 0]), b = G.toView(view, [s.bbox[3], s.bbox[4], 0]);
        return [Math.min(a[0], b[0]), Math.max(a[0], b[0]), Math.min(a[2], b[2])];
      });
      const dmin = Math.min(...iv.map((i) => i[2]));
      dAt = (u) => {
        let best = Infinity;
        for (const i of iv) if (u >= i[0] - 1 && u <= i[1] + 1) best = Math.min(best, i[2]);
        if (!isFinite(best)) { let du = Infinity; for (const i of iv) { const dd = u < i[0] ? i[0] - u : u - i[1]; if (dd < du) { du = dd; best = i[2]; } } }
        return Math.min(best, dmin + 3000) - 800;   // hooguit 3 m achter de voorste gevel (geen sprong naar verre gevels)
      };
    }
    prof = [];
    for (let u = gx0; u < gx1 + 250; u += 250) { const uu = Math.min(u, gx1), [x, y] = W(uu, dAt(uu)), z = T.h(x, y); prof.push([uu, z == null ? MV : Math.round(z)]); }
    gz = (u) => {
      if (u <= prof[0][0]) return prof[0][1];
      for (let i = 1; i < prof.length; i++) if (u <= prof[i][0]) { const [a, za] = prof[i - 1], [b, zb] = prof[i]; return za + (zb - za) * (u - a) / ((b - a) || 1); }
      return prof[prof.length - 1][1];
    };
  }
  const zlo = prof ? Math.min(MV, ...prof.map((q) => q[1])) : MV;
  // staffage (bomen, struiken, mensen) op het maaiveld bij u zetten
  const opGrond = (arr, u) => schuif(arr, gz(u) - MV);
  const STL = kleur ? staffLib(cfg) : null;
  const B = STL ? boomFig(STL) : kleur ? boomKleur : boom, Z = STL ? struikFig(STL) : kleur ? struikKleur : struik;
  if (sfeer) {
    const top = Math.max(...solids.map((s) => s.bbox[5]));
    const w = u1 - u0, seed0 = side.length * 7;
    if (kleur) {
      // lucht: licht grijsblauw aan de horizon dat naar boven en opzij in wit overgaat
      const yt = top + 2200;
      prims.push({ t: 'path', loops: [[[gx0, zlo], [gx1, zlo], [gx1, yt], [gx0, yt]]], fill: '#eef1f3', grad: [[0, '#ffffff'], [0.55, '#f1f3f5'], [1, '#e4e9ec']], stroke: null, layer: 'SFEER' });
      const fw = Math.min(6000, (gx1 - gx0) * 0.12);
      prims.push({ t: 'path', loops: [[[gx0, zlo], [gx0 + fw, zlo], [gx0 + fw, yt], [gx0, yt]]], fill: '#ffffff', grad: [[0, '#ffffff', 1], [1, '#ffffff', 0]], gradDir: 'h', stroke: null, layer: 'SFEER' });
      prims.push({ t: 'path', loops: [[[gx1 - fw, zlo], [gx1, zlo], [gx1, yt], [gx1 - fw, yt]]], fill: '#ffffff', grad: [[0, '#ffffff', 1], [1, '#ffffff', 0]], gradDir: 'hr', stroke: null, layer: 'SFEER' });
    }
    // achter het dak uitstekend
    for (const [f, h, k] of (w > 20000 ? [[0.2, top + 3400, 1], [0.55, top + 2600, 2], [0.84, top + 3100, 3]] : [[0.72, top + 2600, 2]])) prims.push(...opGrond(B(u0 + w * f, h, Math.min(6000, 0.55 * h), seed0 + k, true), u0 + w * f));
    // naast het gebouw
    const ul = sec ? u0 - 5000 : u0 - 2600; // in doorsneden links van de maatketens
    if (w > 20000) prims.push(...opGrond(B(ul, 8600, 4600, seed0 + 4), ul), ...opGrond(B(gx1 - 2200, 7600, 4200, seed0 + 5, false, 'herfst'), gx1 - 2200));
    else { const ub = sec ? u0 - 4800 : u0 - 2400; prims.push(...opGrond(B(ub, 6800, 3600, seed0 + 4), ub)); }
    // maaiveld: zachte grijze band die naar onder wegloopt in wit
    grond = ({ t: 'path', loops: [prof ? [[gx0, zlo - 1800], [gx1, zlo - 1800], ...prof.slice().reverse()] : [[gx0, -1800], [gx1, -1800], [gx1, MV], [gx0, MV]]], fill: '#e0e0e0', grad: [[0, '#d2d4d6'], [0.35, '#e6e7e8'], [1, '#ffffff']], stroke: null, layer: 'MAAIVELD' });
  } else grond = { t: 'path', loops: [prof ? [[gx0, zlo - 450], [gx1, zlo - 450], ...prof.slice().reverse()] : [[u0 - 25 * S, -450], [u1 + 25 * S, -450], [u1 + 25 * S, MV], [u0 - 25 * S, MV]]], fill: '#ebe7de', stroke: null, layer: 'MAAIVELD' };
  if (sec) prims.push(...D.projPrims(solids, view, near, Infinity, 'section'));
  else prims.push(...elevationWithShadows(cfg.gevelOnderMaaiveld ? solids : solids.filter((s) => s.bbox[5] > 1 || PLINT_ONDER.test(s.path)), view, cfg)); // kelder onder maaiveld niet in de gevel (wel de plint tot onder het maaiveld)
  // maaiveld over de voet van het gebouw (alles onder peil 0 valt weg), daarna de schaduwplekjes van bomen
  const gs = prims.filter((p) => p.layer === 'SFEER-GROND');
  for (let i = prims.length - 1; i >= 0; i--) if (prims[i].layer === 'SFEER-GROND') prims.splice(i, 1);
  prims.push(grond, ...gs);
  if (sfeer) prims.push(...opGrond(Z(u0 - 1100, 2000, side.length), u0 - 1100), ...opGrond(Z(u1 + 1500, 2400, side.length + 3), u1 + 1500));
  // mensen voor de schaal (gevels, niet in doorsneden: daar staan ze al binnen)
  if (sfeer && kleur && !sec && !STL) {
    const mens = (u, flip, v) => silhouet(u, gz(u), flip, v).map((p) => ({ ...p, layer: 'SFEER' }));
    if (u1 - u0 > 20000) prims.push(...mens(u0 + (u1 - u0) * 0.37, false, side === 'back' ? 2 : 0), ...mens(u1 + 750, true, 1));
    else prims.push(...mens(u1 + 750, true, side === 'west' ? 1 : 2));
  }
  prims.push(ln(prof || [[gx0, MV], [gx1, MV]], { lw: 0.35, layer: 'MAAIVELD' }));
  if (prof && cfg.peilNAP != null) prims.push(...maaiveldMaten(prof, u0, u1, cfg.peilNAP));
  if (sec) {
    const cut = D.cutPrims(solids, view, near, M, 'DOORSNEDE');
    prims.push(...cut);
    prims.push(...sectionExtras(model, M, view, cut, solids));
  }
  // draairichting van draaiende delen (Draaivleugel_Xmin/Xmax/Ymin/Ymax): gestreepte lijnen die samenkomen aan de scharnierzijde
  if (!sec) {
    let dmin = Infinity;
    for (const g of solids) if (g.cat === 'gevel') for (const c of [[g.bbox[0], g.bbox[1], 0], [g.bbox[3], g.bbox[4], 0]]) dmin = Math.min(dmin, G.toView(view, c)[2]);
    for (const v of solids) {
      const m = /\/Draaivleugel_([XY])(min|max)$/.exec(v.path);
      if (!m) continue;
      const b = v.bbox, ax = m[1] === 'X' ? 0 : 1;
      // alleen de gevel aan de kijkzijde, en alleen als de as van het scharnier in het aanzichtvlak ligt
      if (Math.abs(view.u[ax]) < 0.5) continue;
      const dv = Math.min(G.toView(view, [b[0], b[1], 0])[2], G.toView(view, [b[3], b[4], 0])[2]);
      if (dv - dmin > 800) continue;
      const ua = G.toView(view, [b[0], b[1], 0])[0], ub = G.toView(view, [b[3], b[4], 0])[0];
      const hingeWorld = m[2] === 'min' ? (ax === 0 ? [b[0], b[1], 0] : [b[0], b[1], 0]) : [b[3], b[4], 0];
      const uh = G.toView(view, hingeWorld)[0], uf = Math.abs(uh - ua) < 1 ? ub : ua;
      const inset = 70, z0 = b[2] + inset, z1 = b[5] - inset, zm = (z0 + z1) / 2;
      const uhi = uh + Math.sign(uf - uh) * inset, ufi = uf - Math.sign(uf - uh) * inset;
      prims.push(ln([[ufi, z0], [uhi, zm], [ufi, z1]], { lw: 0.13, dash: [2.5, 1.2], stroke: '#1a1a1a', layer: 'DRAAIRICHTING' }));
    }
    // tuimelende delen uit het model (groep "Tuimelvleugel"): zandloper + draaias
    for (const v of solids) {
      if (!/\/Tuimelvleugel[^/]*$/.test(v.path)) continue;
      const b = v.bbox, thinX = b[3] - b[0] < b[4] - b[1];
      if (thinX ? Math.abs(view.u[1]) < 0.5 : Math.abs(view.u[0]) < 0.5) continue;
      let dlo2 = Infinity, dhi2 = -Infinity;
      for (const g of solids) if (g.cat === 'gevel') for (const c of [[g.bbox[0], g.bbox[1], 0], [g.bbox[3], g.bbox[4], 0]]) { const d = G.toView(view, c)[2]; dlo2 = Math.min(dlo2, d); dhi2 = Math.max(dhi2, d); }
      const dv = (G.toView(view, [b[0], b[1], 0])[2] + G.toView(view, [b[3], b[4], 0])[2]) / 2;
      if (dv > (dlo2 + dhi2) / 2) continue;
      let ua = G.toView(view, [b[0], b[1], 0])[0], ub = G.toView(view, [b[3], b[4], 0])[0];
      if (ua > ub) [ua, ub] = [ub, ua];
      prims.push(...tuimelSym(ua, ub, b[2], b[5]));
    }
    // extra draaiende delen uit project.json (cfg.draaidelen): [{ "pad": regex op het pad van een glasvak,
    // "scharnier": "buiten" (kant van de kozijnrand) | "binnen" | "links" | "rechts" | "boven" | "onder" | "tuimel" }]
    let dlo = Infinity, dhi = -Infinity;
    for (const g of solids) if (g.cat === 'gevel') for (const c of [[g.bbox[0], g.bbox[1], 0], [g.bbox[3], g.bbox[4], 0]]) { const d = G.toView(view, c)[2]; dlo = Math.min(dlo, d); dhi = Math.max(dhi, d); }
    for (const R of cfg.draaidelen || []) {
      const re = new RegExp(R.pad);
      // "groep": true = alle delen onder hetzelfde ouderpad (bijv. de vier profielen van een vleugel) samen als één vlak
      let lijst = solids.filter((v) => re.test(v.path));
      if (R.groep) {
        const gm = new Map();
        for (const v of lijst) {
          const k = v.path.replace(/\/[^/]*$/, '');
          const o = gm.get(k);
          if (!o) gm.set(k, { path: k, bbox: v.bbox.slice() });
          else for (let q = 0; q < 3; q++) { o.bbox[q] = Math.min(o.bbox[q], v.bbox[q]); o.bbox[q + 3] = Math.max(o.bbox[q + 3], v.bbox[q + 3]); }
        }
        lijst = [...gm.values()];
      }
      for (const v of lijst) {
        const b = v.bbox, thinX = b[3] - b[0] < b[4] - b[1];
        if (thinX ? Math.abs(view.u[1]) < 0.5 : Math.abs(view.u[0]) < 0.5) continue;
        // alleen zichtbaar aan de kijkzijde van het gebouw (vóór het midden)
        const dv = (G.toView(view, [b[0], b[1], 0])[2] + G.toView(view, [b[3], b[4], 0])[2]) / 2;
        if (dv > (dlo + dhi) / 2) continue;
        let ua = G.toView(view, [b[0], b[1], 0])[0], ub = G.toView(view, [b[3], b[4], 0])[0];
        if (ua > ub) [ua, ub] = [ub, ua];
        // v33: verborgen achter een gevel die dichter bij de kijker ligt (bijv. loggiaraam achter een penant)
        {
          const umid = (ua + ub) / 2, zmid = (b[2] + b[5]) / 2;
          let dfront = Infinity;
          for (const g of solids) {
            if (g.cat !== 'gevel' || g.bbox[2] > zmid || g.bbox[5] < zmid) continue;
            const p0 = G.toView(view, [g.bbox[0], g.bbox[1], 0]), p1 = G.toView(view, [g.bbox[3], g.bbox[4], 0]);
            if (Math.min(p0[0], p1[0]) > umid || Math.max(p0[0], p1[0]) < umid) continue;
            dfront = Math.min(dfront, p0[2], p1[2]);
          }
          if (dv - dfront > 1500) continue;
        }
        const z0 = b[2] + 40, z1 = b[5] - 40, zm = (z0 + z1) / 2, um = (ua + ub) / 2, i = 40;
        for (let s of (R.scharnier || 'buiten').split('+')) {
        if (s === 'buiten' || s === 'binnen') {
          // kozijngroep = alle delen met hetzelfde ouderpad
          const par = v.path.replace(/\/[^/]*$/, '/');
          let ga = Infinity, gb = -Infinity;
          for (const w of solids) if (w.path.startsWith(par)) for (const x of [G.toView(view, [w.bbox[0], w.bbox[1], 0])[0], G.toView(view, [w.bbox[3], w.bbox[4], 0])[0]]) { ga = Math.min(ga, x); gb = Math.max(gb, x); }
          const links = (ua - ga) < (gb - ub);
          s = (s === 'buiten') === links ? 'links' : 'rechts';
        }
        if (s === 'tuimel') { prims.push(...tuimelSym(ua, ub, b[2], b[5])); continue; }
        let pts;
        if (s === 'links') pts = [[ub - i, z0], [ua + i, zm], [ub - i, z1]];
        else if (s === 'rechts') pts = [[ua + i, z0], [ub - i, zm], [ua + i, z1]];
        else if (s === 'boven') pts = [[ua + i, z0], [um, z1], [ub - i, z0]];
        else pts = [[ua + i, z1], [um, z0], [ub - i, z1]];
        prims.push(ln(pts, { lw: 0.13, dash: [2.5, 1.2], stroke: '#1a1a1a', layer: 'DRAAIRICHTING' }));
        }
      }
    }
  }
  // mensen en heggen uit de bibliotheek als laatste, zodat ze vóór de gevel en de draairichtingslijnen liggen
  if (sfeer && kleur && !sec && STL) prims.push(...staffageGevel(STL, model, view, side, solids, u1, opGrond));
  // grids
  const horiz = side === 'front' || side === 'back';
  const grids = horiz ? M.gridsX : M.gridsY;
  const axis = horiz ? [1, 0, 0] : [0, 1, 0];
  prims.push(...gridLinesVertical(grids, (pos) => G.dot(view.u, axis.map((a) => a * pos)), -12 * S, M.top + 12 * S));
  prims.push(...levelMarks(M.levels, M.nok, u0 - 15 * S, u1 + 25 * S));
  if (cfg.peilNAP != null) prims.push(txt([u1 + 25 * S + 1.6 * S, MV - 2.4 * S], 'P = NAP ' + napStr(cfg.peilNAP), 1.8, { anchor: 'start', layer: 'PEILMATEN' }));
  return { prims, title: opts.title };
}

// ---- sfeer in de gevels: boom en struik als lijntekening (wit gevuld, grijze omtrek), vast per zaadje ----
function rnd(seed) { let x = seed * 9301 + 49297; return () => { x = (x * 9301 + 49297) % 233280; return x / 233280; }; }
// golvende rand: halve cirkels naar buiten tussen opeenvolgende basispunten (tegen de klok in)
function scallop(base, r, closed) {
  const out = [], n = base.length, m = closed ? n : n - 1;
  for (let i = 0; i < m; i++) {
    const P = base[i], Q = base[(i + 1) % n], d = [Q[0] - P[0], Q[1] - P[1]], l = Math.hypot(d[0], d[1]);
    const nn = [d[1] / l, -d[0] / l], rad = (l / 2) * (0.75 + 0.55 * r());
    const M = [(P[0] + Q[0]) / 2, (P[1] + Q[1]) / 2];
    for (let k = 0; k < 8; k++) { const t = Math.PI * k / 8; out.push([M[0] - Math.cos(t) * d[0] / 2 + Math.sin(t) * nn[0] * rad, M[1] - Math.cos(t) * d[1] / 2 + Math.sin(t) * nn[1] * rad]); }
  }
  return out;
}
function boom(uc, h, cw, seed) {
  const r = rnd(seed), st = { stroke: '#8f8f8f', lw: 0.13, layer: 'SFEER' };
  const ry = 0.34 * h, cy = h - ry, rx = cw / 2, n = 15, base = [];
  for (let i = 0; i < n; i++) { const t = 2 * Math.PI * i / n + 0.2 * r(); base.push([uc + 0.86 * rx * Math.cos(t), cy + 0.86 * ry * Math.sin(t)]); }
  const crown = scallop(base, r, true);
  const tw = Math.max(140, 0.028 * h), tb = MV, tt = cy - 0.25 * ry;
  const trunk = [[uc - tw, tb], [uc + tw, tb], [uc + 0.55 * tw, tt], [uc - 0.55 * tw, tt]];
  const out = [{ t: 'path', loops: [crown], fill: '#ffffff', ...st }, { t: 'path', loops: [trunk], fill: '#ffffff', ...st }];
  // takken in de kroon
  for (const [a, l] of [[-0.75, 0.55], [0.6, 0.6], [-0.15, 0.62], [0.25, 0.4]]) out.push({ t: 'line', pts: [[uc, tt], [uc + Math.sin(a) * l * rx * 0.6, tt + 0.3 * l * ry], [uc + Math.sin(a) * l * rx, tt + Math.cos(a) * l * ry]], stroke: '#a5a5a5', lw: 0.1, layer: 'SFEER' });
  return out;
}
function struik(uc, w, seed) {
  const r = rnd(seed + 11), nb = Math.max(3, Math.round(w / 550)), base = [];
  for (let i = 0; i <= nb; i++) { const x = uc - w / 2 + (w * i) / nb; base.push([x, MV + (i === 0 || i === nb ? 0 : 420 + 260 * r())]); }
  // bovenrand van rechts naar links (tegen de klok in) zodat de bogen naar boven wijzen
  const top = scallop(base.slice().reverse(), r, false);
  return [{ t: 'path', loops: [[[uc - w / 2, MV], [uc + w / 2, MV], ...top]], fill: '#ffffff', stroke: '#8f8f8f', lw: 0.13, layer: 'SFEER' }];
}

// ---- bomen en struiken in kleur: kroon uit doorschijnende vlekken (aquarel-achtig), zacht schaduwplekje ----
const PAL = {
  groen: { licht: ['#a3ad84', '#b5bc97', '#93a074'], donker: ['#6f7c58', '#5f6b4c', '#7d8a63'] },
  herfst: { licht: ['#cf9c86', '#d9b19c', '#c48a73'], donker: ['#9c5a4c', '#8d5546', '#b3705e'] },
};
function boomKleur(uc, h, cw, seed, achter, soort = 'groen') {
  const r = rnd(seed), out = [], P = PAL[soort];
  const ry = 0.34 * h, cy = h - ry, rx = cw / 2, a = achter ? 0.55 : 1;
  const stam = '#6b645c', tb = MV, tt = cy - 0.15 * ry, tw = Math.max(90, 0.016 * h);
  out.push({ t: 'path', loops: [ellipse(uc, MV, 0.45 * cw, 160)], fill: '#1e2833', fillOpacity: 0.07 * a, stroke: null, layer: 'SFEER-GROND' });
  out.push({ t: 'path', loops: [[[uc - tw, tb], [uc + tw, tb], [uc + 0.5 * tw, tt], [uc - 0.5 * tw, tt]]], fill: stam, fillOpacity: 0.75 * a, stroke: null, layer: 'SFEER' });
  for (const [ang, l] of [[-0.8, 0.6], [0.65, 0.62], [-0.2, 0.7], [0.3, 0.45], [-0.5, 0.35]]) out.push({ t: 'line', pts: [[uc, tt - 0.1 * ry], [uc + Math.sin(ang) * l * rx * 0.5, tt + 0.35 * l * ry], [uc + Math.sin(ang) * l * rx, tt + Math.cos(ang) * l * ry]], stroke: stam, lw: 0.12, layer: 'SFEER' });
  const n = 120;
  for (let i = 0; i < n; i++) {
    const t = 2 * Math.PI * r(), q = Math.sqrt(r());
    const x = uc + Math.cos(t) * q * rx * 0.78, y = cy + Math.sin(t) * q * ry * 0.78;
    // licht van linksboven: rechtsonder donkerder
    const dk = (x - uc) / rx - (y - cy) / ry > 0.35 + 0.4 * r();
    const pal = dk ? P.donker : P.licht;
    out.push({ t: 'circle', c: [x, y], r: (0.1 + 0.11 * r()) * Math.min(rx, ry), fill: pal[Math.floor(r() * pal.length)], fillOpacity: +((0.16 + 0.2 * r()) * a).toFixed(3), blur: 0.12, grp: 'b' + seed + '_' + uc, layer: 'SFEER' });
  }
  return out;
}
function struikKleur(uc, w, seed) {
  const r = rnd(seed + 11), out = [], P = PAL.groen, n = Math.max(6, Math.round(w / 160));
  out.push({ t: 'path', loops: [ellipse(uc, MV, 0.55 * w, 120)], fill: '#1e2833', fillOpacity: 0.08, stroke: null, layer: 'SFEER-GROND' });
  for (let i = 0; i < n; i++) {
    const x = uc - w / 2 + 0.12 * w + 0.76 * w * r(), rad = 200 + 180 * r(), y = MV + rad * (0.5 + 0.6 * r());
    const pal = r() < 0.45 ? P.donker : P.licht;
    out.push({ t: 'circle', c: [x, y], r: rad, fill: pal[Math.floor(r() * pal.length)], fillOpacity: +(0.32 + 0.25 * r()).toFixed(3), blur: 0.1, grp: 's' + seed + '_' + uc, layer: 'SFEER' });
  }
  return out;
}
// ---- staffage: mensen, bomen en heggen uit de figurenbibliotheek van de gebruiker ----
// assets/staffage.json (maken met tools/maak_staffage.js uit een DXF). Lijnwerk met witte vulling (keuze gebruiker).
// cfg.staffage: ander JSON-bestand, of false = de oude, eigen figuren gebruiken.
let STAF = null;
function staffLib(cfg) {
  if (cfg.staffage === false) return null;
  const f = typeof cfg.staffage === 'string' ? path.resolve(cfg._root || '.', cfg.staffage) : path.join(__dirname, '..', 'assets', 'staffage.json');
  if (!STAF || STAF.f !== f) STAF = { f, fig: fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')).figuren : null };
  return STAF.fig;
}
// figuur k met de voet (midden onder) op [u, z]; o.h / o.w = hoogte/breedte in mm (anders ware grootte), o.flip spiegelt
function figuur(lib, k, u, z, o = {}) {
  const F = lib && lib[k];
  if (!F) return [];
  const sy = o.h ? o.h / F.h : o.w ? o.w / F.w : 1;
  const sx = (o.w && o.h ? o.w / F.w : sy) * (o.flip ? -1 : 1);
  const P = (a) => { const r = []; for (let i = 0; i + 1 < a.length; i += 2) r.push([u + a[i] * sx, z + a[i + 1] * sy]); return r; };
  const layer = o.layer || 'SFEER', stroke = o.stroke || '#2b2b2b', lw = o.lw || 0.1;
  const out = [];
  if (F.vulling.length && !o.geenVulling) out.push({ t: 'path', loops: F.vulling.map(P), fill: '#ffffff', stroke: null, layer });
  for (const L of F.lijnen) {
    // o.knip = [xa, xb]: lijnstukken buiten dit bereik weglaten (naden in een rij heggen)
    if (!o.knip) { out.push({ t: 'line', pts: P(L), stroke, lw, layer }); continue; }
    let cur = [];
    for (const q of P(L)) { if (q[0] >= o.knip[0] && q[0] <= o.knip[1]) cur.push(q); else { if (cur.length > 1) out.push({ t: 'line', pts: cur, stroke, lw, layer }); cur = []; } }
    if (cur.length > 1) out.push({ t: 'line', pts: cur, stroke, lw, layer });
  }
  return out;
}
const BOOMSOORTEN = ['beech_tree_m_front_view', 'chestnut_tree_m_front_view', 'elm_tree_s_front_view'];
function boomFig(lib) {
  // zelfde aanroep als boomKleur: hoogte h, kroonbreedte cw (de boom mag ~30% breder), bomen achter het dak lichter
  // transparante vlakken (groen of herfst) per wolk van jouw kroon, daarover de lijn in zacht grijs (keuze gebruiker)
  return (uc, h, cw, seed, achter, soort = 'groen') => {
    const k = BOOMSOORTEN[seed % BOOMSOORTEN.length], F = lib[k];
    const w = Math.min(F.w * h / F.h, 1.3 * cw), o = { h, w, flip: seed % 2 === 1 };
    const out = [];
    if (!achter) out.push({ t: 'path', loops: [ellipse(uc, MV, 0.4 * w, 140)], fill: '#1e2833', fillOpacity: 0.07, stroke: null, layer: 'SFEER-GROND' });
    out.push(...boomVlakken(F, uc, MV, o, soort, achter));
    return out.concat(figuur(lib, k, uc, MV, { ...o, geenVulling: true, stroke: achter ? '#b4b4b4' : '#8f8f8f', lw: achter ? 0.07 : 0.09 }));
  };
}
function struikFig(lib) {
  return (uc, w, seed) => hegAquarel(lib, 'cicle_bush_front_view', uc, { w, h: Math.min(1100, 0.33 * w), flip: seed % 2 === 1 }, seed, true);
}
// boom in vlakken (keuze gebruiker): de wolken tussen jouw lijnen (F.vlakken, tools/maak_staffage.js) in één kleur
// per boom met 3 dekkingen (licht linksboven, donker rechtsonder: licht van linksboven), echt transparant;
// stam en takken in stamkleur. Gewone vector-vlakken (geen filter/verloop: kleine PDF).
const BOOMKLEUR = { groen: '#7f9158', herfst: '#b8705a' };
function boomVlakken(F, u, z, o, soort, achter) {
  if (!F.vlakken) return [];
  const sy = o.h ? o.h / F.h : 1, sx = (o.w && o.h ? o.w / F.w : sy) * (o.flip ? -1 : 1), a = achter ? 0.6 : 1;
  const P = (arr) => { const r = []; for (let i = 0; i + 1 < arr.length; i += 2) r.push([u + arr[i] * sx, z + arr[i + 1] * sy]); return r; };
  const out = [], col = BOOMKLEUR[soort] || BOOMKLEUR.groen;
  for (const V of F.vlakken) {
    const loops = V.loops.map(P);
    if (V.soort === 'stam') { out.push({ t: 'path', loops, fill: '#6b645c', fillOpacity: +(0.5 * a).toFixed(3), stroke: null, layer: 'SFEER' }); continue; }
    const cx = (V.c[0] * Math.sign(sx)) / (F.w / 2), cy = (V.c[1] - 0.6 * F.h) / (F.h / 2);
    const sc = cx - cy, op = sc < -0.3 ? 0.3 : sc > 0.35 ? 0.56 : 0.42;
    out.push({ t: 'path', loops, fill: col, fillOpacity: +(op * a).toFixed(3), stroke: null, layer: 'SFEER' });
  }
  return out;
}
// heg/struik in één groene tint, naar onder iets donkerder (dekkend verloop: blijft vector), grijze lijn;
// o.knip voor naden in een rij
// Sutherland-Hodgman tegen één halfvlak: houd punten met sgn*(q[ax]-v) >= 0
function clipHalf(L, ax, v, sgn) {
  if (!isFinite(v)) return L;
  const r = [], ins = (q) => sgn * (q[ax] - v) >= 0;
  for (let i = 0; i < L.length; i++) {
    const a = L[i], b = L[(i + 1) % L.length], ia = ins(a), ib = ins(b);
    if (ia) r.push(a);
    if (ia !== ib) { const t = (v - a[ax]) / (b[ax] - a[ax]); r.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]); }
  }
  return r;
}
function hegAquarel(lib, k, uc, o, seed, schaduw) {
  const out = [], F = lib[k];
  if (schaduw) out.push({ t: 'path', loops: [ellipse(uc, MV, 0.5 * o.w, 110)], fill: '#1e2833', fillOpacity: 0.07, stroke: null, layer: 'SFEER-GROND' });
  if (F) {
    const sy = o.h ? o.h / F.h : 1, sx = (o.w && o.h ? o.w / F.w : sy) * (o.flip ? -1 : 1);
    const loops = F.vulling.map((arr) => { const r = []; for (let i = 0; i + 1 < arr.length; i += 2) r.push([uc + arr[i] * sx, MV + arr[i + 1] * sy]); return r; });
    // doorschijnend (eis gebruiker: kozijnen en plint achter de heg blijven leesbaar). Geen transparant verloop
    // (dat rastert Chromium): één vlak + een tweede vlak over de onderste 45% voor de donkerder voet.
    // In een rij wordt elk vlak op zijn knip-bereik afgesneden, anders worden de overlappen dubbel donker.
    const kx = o.knip || [-Infinity, Infinity];
    const vl = loops.map((L) => clipHalf(clipHalf(L, 0, kx[0], 1), 0, kx[1], -1)).filter((L) => L.length > 2);
    const zb = MV + 0.45 * (o.h || F.h);
    const onder = vl.map((L) => clipHalf(L, 1, zb, -1)).filter((L) => L.length > 2);
    out.push({ t: 'path', loops: vl, fill: '#8c9a62', fillOpacity: 0.42, stroke: null, layer: 'SFEER' });
    if (onder.length) out.push({ t: 'path', loops: onder, fill: '#6f7d47', fillOpacity: 0.16, stroke: null, layer: 'SFEER' });
  }
  return out.concat(figuur(lib, k, uc, MV, { ...o, geenVulling: true, stroke: '#8f8f8f', lw: 0.09 }));
}
// tuimelraam (horizontale draaias in het midden): zandloper (diagonalen door het midden) + streep-stip as
function tuimelSym(ua, ub, za, zb) {
  const i = 40, z0 = za + i, z1 = zb - i, zm = (z0 + z1) / 2, st = { lw: 0.12, dash: [1.2, 0.6], stroke: '#1a1a1a', layer: 'DRAAIRICHTING' };
  const L = (pts, o) => ({ t: 'line', pts, ...st, ...o });
  return [L([[ua + i, z1], [ub - i, z0]]), L([[ua + i, z0], [ub - i, z1]]), L([[ua + i, zm], [ub - i, zm]], { dash: [1.6, 0.5, 0.25, 0.5], lw: 0.09 })];
}
function ellipse(cx, cy, rx, ry) { const L = []; for (let i = 0; i < 24; i++) { const t = 2 * Math.PI * i / 24; L.push([cx + rx * Math.cos(t), cy + ry * Math.sin(t)]); } return L; }

// Elevation faces with cast shadows (light from upper left at 45°) on the main facade plane,
// plus reveal shadows inside window/door openings.
function hull(P) {
  const pts = P.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  if (pts.length < 3) return pts;
  const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const lo = [], up = [];
  for (const p of pts) { while (lo.length >= 2 && cr(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop(); lo.push(p); }
  for (let i = pts.length - 1; i >= 0; i--) { const p = pts[i]; while (up.length >= 2 && cr(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop(); up.push(p); }
  return lo.slice(0, -1).concat(up.slice(0, -1));
}
// Gevel met slagschaduw. Elk groot vlak (gevel, dak, dakkapel, goot) ontvangt schaduw van alles wat ervoor
// ligt: de vlakken van de werpers schuiven langs de lichtrichting (SHADOW.dir per mm diepte) naar het vlak
// van de ontvanger; de schaduw komt direct na de ontvanger in de tekenvolgorde, dus wat ervoor ligt blijft schoon.
// Boven elke gevelopening een rollaag (cfg.rollaag, standaard 110 mm hoog; false = geen).
const DIEPTE = { van: 1000, tot: 10000, max: 0.45 };
function elevationWithShadows(solids, view, cfg = {}) {
  const faces = D.projFaces(solids, view, -Infinity, Infinity, 'elev');
  const [sx, sy] = SHADOW.dir, MAXD = SHADOW.maxDepth;
  let dref = Infinity;
  for (const f of faces) if (f.solid.cat === 'gevel') for (const p of f.face.loops[0]) dref = Math.min(dref, G.toView(view, p)[2]);
  const info = faces.map((f) => {
    const VL = f.face.loops.map((L) => L.map((p) => G.toView(view, p)));
    let mind = Infinity, maxd = -Infinity;
    const bb = [Infinity, Infinity, -Infinity, -Infinity];
    for (const p of VL[0]) { mind = Math.min(mind, p[2]); maxd = Math.max(maxd, p[2]); bb[0] = Math.min(bb[0], p[0]); bb[1] = Math.min(bb[1], p[1]); bb[2] = Math.max(bb[2], p[0]); bb[3] = Math.max(bb[3], p[1]); }
    return { f, prim: f.prim, VL, mind, maxd, bb, plane: f.plane, area: Math.abs(G.polyArea2(f.loops[0])) };
  });
  const onPlane = (I) => I.f.solid.cat === 'gevel' && I.VL[0].every((p) => Math.abs(p[2] - dref) < 2);
  const casters = info.filter((I) => !/^(glas|hulp)$/.test(I.f.solid.cat));
  const isRec = (I) => /^(gevel|dak|zink|rollaag)$/.test(I.f.solid.cat) && I.area > 40000;
  const castOn = (R) => {
    const [u0, v0, d0, a, b] = R.plane, den = 1 - a * sx - b * sy;
    if (den < 0.05) return [];
    const polys = [];
    for (const C of casters) {
      if (C === R || C.mind > R.maxd - 3) continue;
      if (C.bb[2] + Math.max(0, sx * MAXD) < R.bb[0] || C.bb[0] + Math.min(0, sx * MAXD) > R.bb[2] || C.bb[3] + Math.max(0, sy * MAXD) < R.bb[1] || C.bb[1] + Math.min(0, sy * MAXD) > R.bb[3]) continue;
      // veegvlak: per rand een vierhoek tussen de rand en zijn schaduw, plus het verschoven vlak (ook voor niet-convexe vlakken exact)
      const L = C.VL[0], S2 = [];
      let any = false;
      for (const p of L) {
        let t = (d0 + a * (p[0] - u0) + b * (p[1] - v0) - p[2]) / den;
        if (t > 3) any = true;
        t = Math.min(MAXD, Math.max(0, t));
        S2.push([p[0] + sx * t, p[1] + sy * t, t]);
      }
      if (!any) continue;
      let hb = [Infinity, Infinity, -Infinity, -Infinity];
      for (const q of S2) hb = [Math.min(hb[0], q[0], C.bb[0]), Math.min(hb[1], q[1], C.bb[1]), Math.max(hb[2], q[0], C.bb[2]), Math.max(hb[3], q[1], C.bb[3])];
      if (hb[2] < R.bb[0] || hb[0] > R.bb[2] || hb[3] < R.bb[1] || hb[1] > R.bb[3]) continue;
      polys.push([S2.map((q) => [q[0], q[1]])]);
      for (let i = 0; i < L.length; i++) {
        const j = (i + 1) % L.length;
        if (S2[i][2] < 1 && S2[j][2] < 1) continue;
        polys.push([[[L[i][0], L[i][1]], [L[j][0], L[j][1]], [S2[j][0], S2[j][1]], [S2[i][0], S2[i][1]]]]);
      }
    }
    return polys;
  };
  // rollaag boven elke kozijnopening in het hoofdgevelvlak (kozijngroepen onder /Kozijnen/, vlak achter de gevel)
  const rh = cfg.rollaag === false ? 0 : (cfg.rollaag && cfg.rollaag.hoogte) || 210;
  const rollagen = (hosts0) => {
    // alleen metselwerk krijgt rollagen (geen zink, beton of plaatmateriaal)
    const metsel = (I) => { const H = HATCH['tex_' + I.f.face.mat]; return H ? /^(wildverband|baksteen|lagen|staand)$/.test(H.tex) : !/zink|beton|glas|staal/i.test(I.f.face.mat || ''); };
    const hosts = hosts0.filter(metsel);
    if (!rh || !hosts.length) return [];
    const groups = {};
    for (const s of solids) {
      const m = /^(.*\/Kozijnen\/[^/]+)/.exec(s.path);
      if (!m || /^(hulp|inbouw)$/.test(s.cat)) continue;
      const g = groups[m[1]] || (groups[m[1]] = [Infinity, -Infinity, -Infinity, Infinity]);
      if (/Kader/i.test(s.mat || '') || /Kader/.test(s.path)) g.kader = true; // kozijn met (dagkant)kader: geen rollaag
      for (const c of [[s.bbox[0], s.bbox[1], s.bbox[2]], [s.bbox[3], s.bbox[4], s.bbox[5]], [s.bbox[0], s.bbox[4], s.bbox[2]], [s.bbox[3], s.bbox[1], s.bbox[5]]]) {
        const q = G.toView(view, c);
        g[0] = Math.min(g[0], q[0]); g[1] = Math.max(g[1], q[0]); g[3] = Math.min(g[3], q[2]);
      }
      g[2] = Math.max(g[2], s.bbox[5]);
    }
    const inside = (I, x, y) => G.pointInPoly([x, y], I.prim.loops[0]) && !I.prim.loops.slice(1).some((H) => G.pointInPoly([x, y], H));
    const out = [], seen = [];
    const mk = (host, x0, x1, y1) => {
      const loops = [[[x0, y1], [x1, y1], [x1, y1 + rh], [x0, y1 + rh]]], h = rollaagHatch(host.f.face.mat);
      return { host, f: { solid: { cat: 'rollaag' } }, prim: { t: 'path', loops, fill: HATCH[h].fill, hatch: h, stroke: '#4a4a4a', lw: LW.projElev, layer: 'ROLLAAG' }, VL: [loops[0].map((q) => [q[0], q[1], host.mind])], mind: host.mind, maxd: host.mind, bb: [x0, y1, x1, y1 + rh], plane: host.plane, area: (x1 - x0) * rh };
    };
    for (const k in groups) {
      const [x0, x1, y1, dm] = groups[k];
      if (x1 - x0 < 300 || groups[k].kader) continue;
      // gevelvlak waar het kozijn in zit: vlak ervoor (max 450 mm) en de rollaag past erin
      const host = hosts.find((I) => dm - I.mind > -150 && dm - I.mind < 450 && inside(I, x0 + 5, y1 + rh + 15) && inside(I, x1 - 5, y1 + rh + 15));
      if (!host) continue;
      if (seen.some((q) => Math.abs(q[0] - x0) < 20 && Math.abs(q[1] - y1) < 20)) continue;
      seen.push([x0, y1]);
      out.push(mk(host, x0, x1, y1));
    }
    // beëindiging van het metselwerk: rollaag langs een vrije, horizontale bovenrand (berging, dakkapel),
    // niet onder een overstekend dak (dakvlak vóór de gevel boven die rand)
    const daken = info.filter((I) => I.f.solid.cat === 'dak');
    for (const I of hosts) {
      if (/plint|trasraam|baksteen|staand|metselwerk/i.test((I.f.face.mat || '') + ' ' + (I.f.solid.path || ''))) continue; // trasraam, staande laag en metselwerkdetails: geen rollaag
      const L = I.prim.loops[0];
      for (let i = 0; i < L.length; i++) {
        const P = L[i], Q = L[(i + 1) % L.length];
        if (Math.abs(P[1] - Q[1]) > 1 || Math.abs(P[0] - Q[0]) < 600) continue;
        const xa = Math.min(P[0], Q[0]), xb = Math.max(P[0], Q[0]), y = P[1], xm = (xa + xb) / 2;
        if (!inside(I, xm, y - 50) || inside(I, xm, y + 60)) continue;
        const onder = daken.some((D) => { const [u0, v0, d0, a, b] = D.plane; return G.pointInPoly([xm, y + 150], D.prim.loops[0]) && d0 + a * (xm - u0) + b * (y + 150 - v0) < I.mind - 3; });
        if (onder) continue;
        if (seen.some((q) => Math.abs(q[0] - xa) < 20 && Math.abs(q[1] - (y - rh)) < 20)) continue;
        seen.push([xa, y - rh]);
        out.push(mk(I, xa, xb, y - rh));
      }
    }
    return out;
  };
  const back = [], front = [], clips = [], recess = [];
  for (const I of info) {
    if (I.mind < dref - 3) { if (I.maxd < dref + 600) front.push(I); else back.push(I); }
    else {
      back.push(I);
      if (onPlane(I)) { clips.push(I.prim.loops); for (const O of I.prim.loops.slice(1)) recess.push(O); }
    }
  }
  // rollagen direct na hun gevelvlak (verticaal, naar de kijker), zodat ze in dezelfde schaduwgroep vallen
  const hosts = info.filter((I) => I.f.solid.cat === 'gevel' && I.plane && Math.abs(I.plane[3]) < 0.01 && Math.abs(I.plane[4]) < 0.01 && I.maxd - I.mind < 2);
  for (const R of rollagen(hosts)) for (const list of [back, front]) { const i = list.indexOf(R.host); if (i >= 0) { list.splice(i + 1, 0, R); break; } }
  // muren die door het dak steken (model): een gevelvlak dat achter een dakvlak ligt waar ze elkaar overlappen,
  // komt vóór dat dakvlak in de tekenvolgorde, zodat het dak het netjes afdekt
  {
    const daken = info.filter((I) => /^(dak|zink)$/.test(I.f.solid.cat) && /\/Dak\//.test(I.f.solid.path || ''));
    const depth = (I, u, v) => { const [u0, v0, d0, a, b] = I.plane; return d0 + a * (u - u0) + b * (v - v0); };
    const order = () => [...back, ...front];
    for (const W of info.filter((I) => I.f.solid.cat === 'gevel')) {
      const targets = [];
      for (const D of daken) {
        if (D.bb[2] < W.bb[0] || D.bb[0] > W.bb[2] || D.bb[3] < W.bb[1] || D.bb[1] > W.bb[3]) continue;
        const xa = Math.max(W.bb[0], D.bb[0]), xb = Math.min(W.bb[2], D.bb[2]), ya = Math.max(W.bb[1], D.bb[1]), yb = Math.min(W.bb[3], D.bb[3]);
        let voor = 0, achter = 0;
        for (let i = 1; i < 8; i++) for (let j = 1; j < 8; j++) {
          const q = [xa + (xb - xa) * i / 8, ya + (yb - ya) * j / 8];
          if (!G.pointInPoly(q, D.prim.loops[0]) || !G.pointInPoly(q, W.prim.loops[0])) continue;
          const dw = depth(W, q[0], q[1]), dd = depth(D, q[0], q[1]);
          if (dd < dw - 5) voor++; else if (dd > dw + 5) achter++;
        }
        if (voor > achter) targets.push(D);
      }
      if (!targets.length) continue;
      const all = order(), wi = all.indexOf(W);
      const T = targets.reduce((m, D) => (all.indexOf(D) < all.indexOf(m) ? D : m));
      if (all.indexOf(T) > wi) continue; // staat al vóór het dak
      // muur + zijn rollagen samen verplaatsen
      const group = [W, ...all.filter((R) => R.host === W)];
      for (const g of group) for (const list of [back, front]) { const i = list.indexOf(g); if (i >= 0) list.splice(i, 1); }
      for (const list of [back, front]) { const j = list.indexOf(T); if (j >= 0) { list.splice(j, 0, ...group); break; } }
    }
  }
  const sc = { color: SHADOW.color, layer: 'SCHADUW', opacity: SHADOW.opacity, blur: SHADOW.blur };
  // luchtperspectief (keuze gebruiker): vlakken verder achter de voorste gevel krijgen een witte waas,
  // oplopend van 0 (tot DIEPTE.van mm achter de gevel) naar DIEPTE.max (vanaf DIEPTE.tot mm)
  const waas = (I) => {
    const t = Math.min(1, Math.max(0, (I.mind - dref - DIEPTE.van) / (DIEPTE.tot - DIEPTE.van)));
    return DIEPTE.max * t * t * (3 - 2 * t);
  };
  const sluier = (I, a) => ({ t: 'shadow', clips: [I.prim.loops], paths: [I.prim.loops], color: '#ffffff', opacity: +a.toFixed(3), layer: 'SCHADUW' });
  const emit = (list) => {
    const out = [];
    let last = null; // laatste schaduwgroep, om aaneengesloten vlakken in hetzelfde vlak samen te nemen
    for (const I of list) {
      const a = waas(I), met = a > 0.01 ? [I.prim, sluier(I, a)] : [I.prim];
      if (!isRec(I)) { out.push(...met); last = null; continue; }
      const polys = castOn(I);
      const key = I.plane ? [Math.round(I.plane[3] * 100), Math.round(I.plane[4] * 100), Math.round((I.plane[2] - I.plane[3] * I.plane[0] - I.plane[4] * I.plane[1]) / 5)].join(',') : null;
      if (last && last.key === key && out[out.length - 1] === last.prim) {
        out.splice(out.length - 1, 0, ...met);
        last.prim.clips.push(I.prim.loops);
        for (const P of polys) last.prim.paths.push(P);
        continue;
      }
      out.push(...met);
      if (!polys.length) { last = null; continue; }
      last = { key, prim: { t: 'shadow', clips: [I.prim.loops], paths: polys, ...sc, opacity: +(sc.opacity * (1 - a)).toFixed(3) } };
      out.push(last.prim);
    }
    // lege groepen weg
    return out;
  };
  const out = emit(back);
  if (clips.length) {
    // donkere zone aan de voet van de gevel (omgevingsschaduw), loopt naar boven weg
    let ua = Infinity, ub = -Infinity;
    for (const ls of clips) for (const L of ls) for (const q of L) { ua = Math.min(ua, q[0]); ub = Math.max(ub, q[0]); }
    out.push({ t: 'shadow', clips, paths: [[[[ua, -200], [ub, -200], [ub, 1300], [ua, 1300]]]], opacity: 1, grad: [[0, SHADOW.color, 0], [1, SHADOW.color, SHADOW.ao]], layer: 'SCHADUW' });
    // verwering: grote, zeer zachte licht/donker-vlekken over de gevel (vast per zaadje)
    const r = rnd(Math.round(ua) % 997 + 5), vl = (n, cy, hy) => { const P = []; for (let i = 0; i < n; i++) P.push([ellipse(ua + (ub - ua) * r(), cy + hy * (r() - 0.5), 1200 + 2200 * r(), 500 + 900 * r())]); return P; };
    out.push({ t: 'shadow', clips, paths: vl(Math.ceil((ub - ua) / 2500), 3500, 7000), opacity: 0.1, color: '#ffffff', blur: 1.6, layer: 'SCHADUW' });
    out.push({ t: 'shadow', clips, paths: vl(Math.ceil((ub - ua) / 3500), 3000, 6000), opacity: 0.05, color: '#3a3020', blur: 1.6, layer: 'SCHADUW' });
  }
  // licht van boven: het hele gebouw (ook het dak) wordt naar boven toe iets lichter
  const all = back.map((I) => I.prim.loops);
  if (all.length) {
    let ya = Infinity, yb = -Infinity, xa = Infinity, xb = -Infinity;
    for (const ls of all) for (const q of ls[0]) { ya = Math.min(ya, q[1]); yb = Math.max(yb, q[1]); xa = Math.min(xa, q[0]); xb = Math.max(xb, q[0]); }
    out.push({ t: 'shadow', clips: all, paths: [[[[xa, ya], [xb, ya], [xb, yb], [xa, yb]]]], opacity: 1, grad: [[0, '#ffffff', 0.16], [0.6, '#ffffff', 0]], layer: 'SCHADUW' });
  }
  const r = SHADOW.recess;
  for (const O of recess) out.push({ t: 'shadow', clips: [[O]], paths: [[O, O.map((p) => [p[0] + sx * r, p[1] + sy * r])]], opacity: SHADOW.opacity, blur: SHADOW.blurRecess, color: SHADOW.color, layer: 'SCHADUW' });
  return out.concat(emit(front));
}

// ---- doorsnede: silhouetten (schaal) en maatvoering (peil, verdiepingen, goot, nok) ----
// mensen als lijnfiguur (wit gevuld, donkere omtrek), naar voorbeeld van de gebruiker; mm, voeten op z = 0
const FIGUREN = [
  // vooraanzicht, staand
  [[-175, 0], [-60, 0], [-55, 60], [-35, 600], [0, 790], [35, 600], [55, 60], [60, 0], [175, 0], [150, 60], [165, 500], [180, 860], [195, 800], [240, 790], [255, 840], [255, 1150], [245, 1370], [200, 1440], [110, 1470], [55, 1490], [50, 1530], [85, 1580], [95, 1650], [80, 1720], [40, 1750], [-40, 1750], [-80, 1720], [-95, 1650], [-85, 1580], [-50, 1530], [-55, 1490], [-110, 1470], [-200, 1440], [-245, 1370], [-255, 1150], [-255, 840], [-240, 790], [-195, 800], [-180, 860], [-165, 500], [-150, 60]],
  // zijaanzicht, lopend naar rechts
  [[-380, 70], [-350, 0], [-220, 0], [-230, 40], [-120, 420], [0, 760], [120, 420], [250, 90], [260, 0], [400, 0], [400, 40], [310, 110], [200, 480], [110, 880], [115, 1000], [150, 1080], [170, 1150], [120, 1300], [90, 1420], [60, 1480], [70, 1530], [95, 1580], [90, 1620], [70, 1700], [20, 1750], [-50, 1745], [-90, 1690], [-95, 1600], [-70, 1540], [-55, 1480], [-110, 1430], [-125, 1300], [-110, 1050], [-120, 900], [-140, 880], [-240, 420]],
  // zijaanzicht, staand (handen in de zakken)
  [[-150, 0], [110, 0], [100, 45], [55, 70], [70, 500], [95, 880], [120, 960], [115, 1100], [105, 1300], [80, 1420], [50, 1480], [60, 1530], [85, 1590], [85, 1660], [60, 1720], [0, 1750], [-60, 1730], [-90, 1660], [-100, 1600], [-85, 1560], [-70, 1530], [-55, 1480], [-100, 1430], [-115, 1300], [-130, 1060], [-100, 1000], [-90, 880], [-80, 500], [-65, 70], [-150, 45]],
];
function chaikin(L, n = 2) {
  for (let k = 0; k < n; k++) {
    const o = [];
    for (let i = 0; i < L.length; i++) { const p = L[i], q = L[(i + 1) % L.length]; o.push([0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]], [0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]]); }
    L = o;
  }
  return L;
}
const SECTIEMENSEN = ['person_standing_b_front_view', 'office_woman_standing_side_view', 'person_standing_a_side_view'];
function silhouet(u, z, flip, variant = 0) {
  const lib = STAF && STAF.fig;
  if (lib && lib[SECTIEMENSEN[variant % 3]]) return figuur(lib, SECTIEMENSEN[variant % 3], u, z, { flip, layer: 'SILHOUET', lw: 0.12 });
  const f = flip ? -1 : 1, F = FIGUREN[variant % FIGUREN.length];
  return [{ t: 'path', loops: [chaikin(F).map((p) => [u + f * p[0], z + p[1]])], fill: '#ffffff', stroke: '#2b2b2b', lw: 0.16, layer: 'SILHOUET' }];
}
// mensen en heggen in de gevels (keuze gebruiker): voorgevel heggen in de voortuinen (onderbroken voor de voordeuren)
// + 4 mensen (bij een voordeur, met hond, fietser, wandelaar rechts); achtergevel 2 in de tuinen; zijgevels 1.
function staffageGevel(lib, model, view, side, solids, uEind, opGrond = (a) => a) {
  const out = [];
  // rijwoningen: groepen Woning_nn; anders (appartementen e.d.) de gevels boven maaiveld als gebouwbreedte
  let woning = solids.filter((s) => /\/Woning_\d+</.test(s.path));
  const algemeen = !woning.length;
  if (algemeen) woning = solids.filter((s) => s.cat === 'gevel' && !s.huid && s.bbox[5] > 1);
  const diep = (s) => Math.min(G.toView(view, [s.bbox[0], s.bbox[1], 0])[2], G.toView(view, [s.bbox[3], s.bbox[4], 0])[2]);
  const voorvlak = woning.reduce((m, s) => Math.min(m, diep(s)), Infinity);
  const uOf = (s) => { const a = G.dot(view.u, [s.bbox[0], s.bbox[1], 0]), b = G.dot(view.u, [s.bbox[3], s.bbox[4], 0]); return [Math.min(a, b), Math.max(a, b)]; };
  let w0 = Infinity, w1 = -Infinity; for (const s of woning) { const [a, b] = uOf(s); w0 = Math.min(w0, a); w1 = Math.max(w1, b); }
  if (!isFinite(w0)) return out;
  const W = w1 - w0, F = (k, u, o) => opGrond(figuur(lib, k, u, MV, o), u);
  if (side === 'front') {
    // voordeuren (kozijn), aaneengesloten deuren samen; vóór elke deur een pad van 1400 vrij
    const deuren = (algemeen
      // voordeuren op maaiveld aan de voorzijde (niet die op galerijen of aan de hof)
      ? solids.filter((s) => /\/Voordeur(\/|$)/.test(s.path) && s.bbox[2] < 200 && diep(s) - voorvlak < 4000) // ook iets teruggelegen entrees
      : woning.filter((s) => /\/Kozijnen\/Voordeur\//.test(s.path))).map(uOf).sort((a, b) => a[0] - b[0]);
    const vrij = [];
    for (const d of deuren) { const l = vrij[vrij.length - 1]; if (l && d[0] < l[1] + 200) l[1] = Math.max(l[1], d[1]); else vrij.push([d[0], d[1]]); }
    let a = w0 + 150;
    // heg als rij stukken van ongeveer ware breedte (1,6 m), niet uitgerekt; om en om gespiegeld
    const heg = (x0, x1) => {
      if (x1 - x0 < 900) return;
      // stukken overlappen 400; de lijnen worden op de naad geknipt zodat de bovenrand doorloopt
      // één vervagingsgroep per rij (kleinere PDF): eerst alle wassen, dan alle vlekken, dan alle lijnen
      const n = Math.max(1, Math.round((x1 - x0) / 1550)), sw = (x1 - x0) / n, rij = [];
      for (let i = 0; i < n; i++) {
        const c = x0 + sw * (i + 0.5), knip = [i === 0 ? -Infinity : c - sw / 2, i === n - 1 ? Infinity : c + sw / 2];
        rij.push(...opGrond(hegAquarel(lib, 'straight_bush_s_front_view', c, { w: sw + (n > 1 ? 400 : 0), h: 850, flip: i % 2 === 1, knip }, 31 + i + Math.round(c / 1000), false), c));
      }
      const g = 'hrij' + Math.round(x0);
      out.push(...rij.filter((p) => p.t === 'path'), ...rij.filter((p) => p.t === 'circle').map((p) => ({ ...p, grp: g })), ...rij.filter((p) => p.t === 'line'));
    };
    for (const [d0, d1] of vrij) { heg(a, d0 - 450); a = d1 + 450; }
    heg(a, w1 - 150);
    const c = vrij.length ? (vrij[0][0] + vrij[0][1]) / 2 : w0 + 0.2 * W;
    out.push(...F('person_standing_b_front_view', c + 150));
    out.push(...F('person_walking_dogs_a_side_view', w0 + 0.58 * W, { flip: true }));
    out.push(...F('person_on_bicycle_g_side_view', w0 + 0.83 * W));
    out.push(...F('woman_walking_a_side_view', uEind + 3400, { flip: true })); // voorbij struik en stam rechts
  } else if (side === 'back') {
    out.push(...F('person_standing_a_side_view', w0 + 0.3 * W));
    out.push(...F('woman_walking_f_side_view', w0 + 0.68 * W, { flip: true }));
  } else {
    out.push(...F(side === 'west' ? 'person_walking_g_side_view' : 'person_standing_c_front_view', uEind + 3400, { flip: true }));
  }
  return out;
}
function sectionExtras(model, M, view, cut, solids) {
  const prims = [];
  const loops = []; for (const p of cut) if (p.t === 'path' && p.loops) loops.push(...p.loops);
  // bereik van het gebouw in de doorsnede
  let ua = Infinity, ub = -Infinity;
  for (const L of loops) for (const q of L) { ua = Math.min(ua, q[0]); ub = Math.max(ub, q[0]); }
  if (!isFinite(ua)) return prims;
  const stairs = solids.filter((s) => s.cat === 'trap').map((s) => { const a = G.toView(view, [s.bbox[0], s.bbox[1], 0])[0], b = G.toView(view, [s.bbox[3], s.bbox[4], 0])[0]; return [Math.min(a, b), s.bbox[2], Math.max(a, b), s.bbox[5]]; });
  const free = (u, z, hgt) => {
    for (let x = u - 300; x <= u + 300; x += 50) for (let y = z + 20; y <= z + hgt; y += 60) if (loops.some((L) => G.pointInPoly([x, y], L))) return false;
    return !stairs.some((b) => u + 400 > b[0] && u - 400 < b[2] && z + hgt > b[1] && z + 20 < b[3]);
  };
  const lv = M.levels.slice().sort((a, b) => a - b);
  const w = ub - ua;
  lv.forEach((z, i) => {
    const fl = z + (i === 0 ? 0 : 0);
    const want = ua + w * (i === 0 ? 0.3 : 0.55);
    for (let k = 0; k < 120; k++) {
      const u = want + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 100;
      if (u < ua + 400 || u > ub - 400) continue;
      // vloerniveau: bovenkant van de doorgesneden vloer bij u
      let top = fl, opVloer = false;
      for (const L of loops) { let lo = Infinity, hi = -Infinity, inX = false; for (const q of L) { if (Math.abs(q[0] - u) < 5000) { lo = Math.min(lo, q[1]); hi = Math.max(hi, q[1]); } } if (G.pointInPoly([u, fl - 20], L) && hi < fl + 400) { top = Math.max(top, hi); opVloer = true; } }
      // alleen op een doorgesneden vloer (niet zwevend of in het maaiveld naast de kelder)
      if (!opVloer) continue;
      if (free(u, top, 1850)) { prims.push(...silhouet(u, top, i % 2 === 1, i % 2 ? 2 : 0)); break; }
    }
  });
  // maatketen links: peil, verdiepingsvloeren, goot, nok
  const dak = model.solids.filter((s) => s.cat === 'dak' && !/(Goot|HWA|Boeiboord|Kantpan|Daktrim|Windveer|Hemelwater)/.test(s.path));
  const maxLv = Math.max(...lv);
  const goot = dak.length ? Math.min(...dak.map((s) => s.bbox[2]).filter((z) => z > maxLv)) : null;
  const vals = [...lv, M.nok];
  if (goot && isFinite(goot) && goot < M.nok - 300) vals.push(Math.round(goot));
  prims.push(...dimChain(vals, ua - 7 * S, false, 1));
  prims.push(...dimChain([0, M.nok], ua - 11 * S, false, 1));
  return prims;
}

module.exports = { plan, elevation, S };
