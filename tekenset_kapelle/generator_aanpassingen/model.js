// Parse the SketchUp export (see sketchup/export_tekendata.rb / .py) and classify parts.
'use strict';
const fs = require('fs');
const { maakTerrein } = require('./terrein');

function parseExport(file) {
  const text = fs.readFileSync(file, 'utf8');
  const solids = new Map();
  const rooms = [];
  const matcol = {};
  const nums = (s) => s.split(',').map(Number);
  const pts = (arr) => { const o = []; for (let i = 0; i + 2 < arr.length; i += 3) o.push([arr[i], arr[i + 1], arr[i + 2]]); return o; };
  for (const line of text.split(/\r?\n/)) {
    if (!line) continue;
    const t = line[0];
    if (t === 'S') {
      const [id, path, layer] = line.slice(1).split('|');
      solids.set(id, { id, path, layer: layer || '', faces: [] });
    } else if (t === 'F') {
      const parts = line.slice(1).split('|');
      const s = solids.get(parts[0]);
      const loops = [pts(nums(parts[2]))];
      if (parts[3]) for (const l of parts[3].split(';')) if (l) loops.push(pts(nums(l)));
      s.faces.push({ mat: parts[1], loops });
    } else if (t === 'M') {
      const [name, rgba] = line.slice(1).split('|');
      const [r, g, b] = rgba.split(',').map(Number);
      matcol[name] = '#' + [r, g, b].map((v) => v.toString(16).padStart(2, '0')).join('');
    } else if (t === 'R') {
      const [nr, name, coords] = line.slice(1).split('|');
      rooms.push({ nr, name, pts: pts(nums(coords)) });
    }
  }
  const list = [...solids.values()].filter((s) => s.faces.length);
  for (const s of list) {
    const bb = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
    for (const f of s.faces) for (const p of f.loops[0]) for (let k = 0; k < 3; k++) { bb[k] = Math.min(bb[k], p[k]); bb[k + 3] = Math.max(bb[k + 3], p[k]); }
    s.bbox = bb;
    // orientation: signed volume < 0 means the solid's faces wind inward (e.g. mirrored instance)
    let vol = 0;
    for (const f of s.faces) {
      f.n = faceNormal(f);
      const c = f.loops[0][0];
      vol += (c[0] * f.n[0] + c[1] * f.n[1] + c[2] * f.n[2]) * f.n[3];
    }
    s.flip = vol < 0;
    s.mat = dominantMat(s);
    s.cat = classify(s);
    // gevelhuid: dunne metselwerkdetails voor het gevelvlak (plint, staande laag, borstwering, vulling); niet meetellen in maatvoering/stramienen
    s.huid = /_Metselwerk\//.test(s.path);
  }
  // maaiveld (groep /Maaiveld/): geen bouwdeel, alleen als hoogtegegeven voor gevels en doorsneden
  const terrein = maakTerrein(list.filter((s) => s.cat === 'terrein'));
  return { solids: list.filter((s) => s.cat !== 'hulp' && s.cat !== 'terrein'), rooms, matcol, terrein };
}

function dominantMat(s) {
  const area = {};
  for (const f of s.faces) area[f.mat] = (area[f.mat] || 0) + Math.abs(polyArea3(f.loops[0]));
  let best = null, a = -1;
  for (const k in area) if (area[k] > a) { a = area[k]; best = k; }
  return best;
}

function newell(loop) {
  let nx = 0, ny = 0, nz = 0;
  for (let i = 0; i < loop.length; i++) {
    const p = loop[i], q = loop[(i + 1) % loop.length];
    nx += (p[1] - q[1]) * (p[2] + q[2]); ny += (p[2] - q[2]) * (p[0] + q[0]); nz += (p[0] - q[0]) * (p[1] + q[1]);
  }
  return [nx / 2, ny / 2, nz / 2];
}
// unit normal (following outer-loop winding) + net area as 4th component
function faceNormal(f) {
  const N = newell(f.loops[0]);
  const len = Math.hypot(...N) || 1;
  let area = len;
  for (let i = 1; i < f.loops.length; i++) area -= Math.hypot(...newell(f.loops[i]));
  return [N[0] / len, N[1] / len, N[2] / len, area];
}

function polyArea3(loop) {
  let nx = 0, ny = 0, nz = 0;
  for (let i = 0; i < loop.length; i++) {
    const p = loop[i], q = loop[(i + 1) % loop.length];
    nx += (p[1] - q[1]) * (p[2] + q[2]); ny += (p[2] - q[2]) * (p[0] + q[0]); nz += (p[0] - q[0]) * (p[1] + q[1]);
  }
  return Math.hypot(nx, ny, nz) / 2;
}

// Category drives cut hatching, elevation colour and the legend.
function classify(s) {
  const p = s.path, m = s.mat || '';
  const has = (x) => p.includes(x);
  if (has('/Maaiveld/')) return 'terrein';
  if (has('/Casco/Gevel_') || has('/Casco/Zijgevel_')) return 'gevel';
  if (has('/Casco/Vloeren/Vloer_BG')) return 'beton_iw';
  if (has('/Casco/Vloeren/')) return 'prefab';
  if (has('/Casco/Trappenhuis_Wanden/')) return 'kzst';
  // roof parts may sit in (unnamed) subgroups: match on the part name anywhere below /Dak/
  if (has('/Dak/')) {
    if (/\/Dakvlak[^/]*$/.test(p)) return 'dak';
    if (/\/Muurplaat[^/]*$/.test(p)) return 'hout';
    if (/\/Nokvorst[^/]*$/.test(p)) return 'kozijn';
    return 'zink';
  }
  if (has('/Binnenwanden/')) return 'binnenwand';
  if (has('/Zolder_Bergingen/')) {
    if (/Knieschot|Gangwand|Scheidingswand/.test(p)) return 'hsb';
    if (/Bergingdeur_\d+$/.test(p)) return 'deur';
    return isFurniture(p) ? 'meubel' : 'inbouw';
  }
  if (has('/Trappenhuis/')) {
    if (/\/Trap_(BG_1e|1e_Zolder)\/Trap_BG_1e$/.test(p) || /\/Trap_[^/]+\/Trap_(Arm|Bordes)[^/]*$/.test(p) || /\/Trap_[^/]+$/.test(p) && m === 'Hout_Eiken') return 'trap';
    if (/Glas/.test(m)) return 'glas';
    if (/Leuning/.test(p)) return 'staal';
    return isFurniture(p) ? 'meubel' : 'inbouw';
  }
  if (has('/Kozijnen/') || has('/Dakramen/')) {
    if (/Glas|Vitrage/i.test(m)) return 'glas';
    if (/Hardsteen|Dorpel/i.test(m)) return 'hardsteen';
    if (/Rollaag|Baksteen/i.test(m)) return 'rollaag';
    if (/Eiken|Hout|Voordeur/i.test(m)) return 'deur';
    if (/Wit_Gelakt|Vensterbank/i.test(m) || /Vensterbank/.test(p)) return 'inbouw';
    if (m === 'Default') return 'hulp'; // materiaalloze hulpvolumes (bijv. sparingsblokken): niet tekenen
    return 'kozijn';
  }
  if (has('/Entree_Buiten/')) return m === 'Hardsteen' ? 'hardsteen' : 'staal';
  if (isFurniture(p)) return 'meubel';
  return 'inbouw'; // keuken, sanitair, vaste kasten: blijven zichtbaar
}

// Los meubilair, planten en verlichting: niet tonen in VO-tekeningen.
function isFurniture(p) {
  return /\/(Slaapkamer|Eetkamer|Woonkamer)\//.test(p) || /Kamerplant|Plant_|Verhuisdoos|Lamp|Deurmat|Kapstok|Vloerkleed/.test(p);
}

module.exports = { parseExport, polyArea3 };
