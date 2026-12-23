/* STRAMIEN — interface: tekenvlak, bediening, voorstellen, 3D en export. */
(function () {
  'use strict';
  var S = window.Stramien;
  var $ = function (id) { return document.getElementById(id); };
  var KEY = 'stramien.v1';
  var GRID = 0.6; // snap in meters

  var TYPE_COLORS = { studio: '#f3f4fc', k2: '#d5d9f5', k3: '#aab2ea', k4: '#7c88dc', k5: '#4f5dcb' };
  var TYPE_INK = { studio: '#1d1d1f', k2: '#1d1d1f', k3: '#1d1d1f', k4: '#ffffff', k5: '#ffffff' };
  var ROOM_COLORS = { woon: '#ffffff', slaap: '#dfe3f7', keuken: '#f4efe2', bad: '#bcc5ef', wc: '#bcc5ef', berging: '#e6e6ea', hal: '#f1f1f4' };
  var ROOM_SHORT = { woon: 'Woon', slaap: 'Slk', keuken: 'Keuken', bad: 'Bad', wc: 'WC', berging: 'Berg.', hal: 'Hal' };

  var state = { P: S.defaults(), view: '2d', color: 'type', labels: true, vrij: false, meubels: true };
  var vb = null;          // viewBox {x,y,w,h}
  var result = null, vars = [];
  var svg = $('canvas');
  var downloads = null;
  var selected = -1;      // gekozen contourpunt

  // ---------- opslag ----------
  function load(saved) {
    try {
      var d = saved && saved.P ? saved : JSON.parse(localStorage.getItem(KEY) || 'null');
      if (d && d.P && S.validSpine(d.P.spine, d.P.depth) && (d.P.mode !== 'contour' || !S.generate(Object.assign(S.defaults(), d.P)).invalid)) {
        var def = S.defaults();
        state.P = Object.assign(def, d.P);
        state.view = d.view || '2d'; state.color = d.color || 'type'; state.labels = d.labels !== false; state.vrij = !!d.vrij; state.meubels = d.meubels !== false;
      }
    } catch (e) { /* zonder opslag werkt alles ook */ }
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* idem */ }
  }

  // ---------- getallen ----------
  function nf(v, d) { return v.toLocaleString('nl-NL', { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }); }
  function r2(v) { return Math.round(v * 100) / 100; }
  function pts(poly) { return poly.map(function (p) { return r2(p.x) + ',' + r2(p.y); }).join(' '); }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); }
  function bboxOf(polys) {
    var b = [Infinity, Infinity, -Infinity, -Infinity];
    polys.forEach(function (poly) {
      poly.forEach(function (p) {
        b[0] = Math.min(b[0], p.x); b[1] = Math.min(b[1], p.y); b[2] = Math.max(b[2], p.x); b[3] = Math.max(b[3], p.y);
      });
    });
    return b;
  }

  // ---------- plattegrond als SVG ----------
  function planSvg(res, o) {
    var out = [], color = o.color, labels = o.labels;
    function serv(r) { out.push('<polygon points="' + pts(r.poly) + '" fill="#e6e6ea" stroke="#1d1d1f" stroke-width=".05"/>'); }
    res.service.forEach(function (r) { if (!r.over) serv(r); });
    res.circ.forEach(function (r) {
      out.push('<polygon points="' + pts(r.poly) + '" fill="' + (r.kind === 'galerij' ? '#fbfbfd' : '#ffffff') + '" stroke="#1d1d1f" stroke-width=".05"' +
        (r.kind === 'galerij' ? ' stroke-dasharray=".4 .25"' : '') + '/>');
    });
    res.service.forEach(function (r) { if (r.over) serv(r); });
    res.units.forEach(function (u) {
      if (u.balkon) out.push('<polygon points="' + pts(u.balkon) + '" fill="#ffffff" stroke="#6b6b70" stroke-width=".07"/>');
    });
    res.units.forEach(function (u) {
      out.push('<polygon points="' + pts(u.poly) + '" fill="' + (color === 'type' ? TYPE_COLORS[u.type] : ROOM_COLORS.hal) + '"/>');
      u.rooms.forEach(function (rm) {
        out.push('<polygon points="' + pts(rm.poly) + '" fill="' + (color === 'type' ? 'none' : ROOM_COLORS[rm.kind]) +
          '" stroke="#1d1d1f" stroke-opacity="' + (color === 'type' ? '.35' : '.8') + '" stroke-width=".06"/>');
      });
    });
    res.cores.forEach(function (c) {
      out.push('<polygon points="' + pts(c.poly) + '" fill="#000f9f"/>');
      out.push('<polygon points="' + pts(c.lift) + '" fill="none" stroke="#fff" stroke-width=".07"/>');
      out.push('<path d="M' + r2(c.lift[0].x) + ' ' + r2(c.lift[0].y) + 'L' + r2(c.lift[2].x) + ' ' + r2(c.lift[2].y) +
        'M' + r2(c.lift[1].x) + ' ' + r2(c.lift[1].y) + 'L' + r2(c.lift[3].x) + ' ' + r2(c.lift[3].y) + '" stroke="#fff" stroke-width=".07"/>');
      out.push('<path d="' + c.treads.map(function (l) {
        return 'M' + r2(l[0].x) + ' ' + r2(l[0].y) + 'L' + r2(l[1].x) + ' ' + r2(l[1].y);
      }).join('') + '" stroke="#fff" stroke-width=".06" fill="none"/>');
    });
    // woningscheidende wanden, kozijnen, voordeuren
    var wins = [], doors = [];
    res.units.forEach(function (u) {
      out.push('<polygon points="' + pts(u.poly) + '" fill="none" stroke="#1d1d1f" stroke-width=".2" stroke-linejoin="miter"/>');
      u.rooms.forEach(function (rm) {
        rm.windows.forEach(function (w) { wins.push('M' + r2(w[0].x) + ' ' + r2(w[0].y) + 'L' + r2(w[1].x) + ' ' + r2(w[1].y)); });
      });
      var d = u.door, dx = d.inward.x - d.p.x, dy = d.inward.y - d.p.y, len = Math.hypot(dx, dy) || 1;
      var nx = -dy / len * 0.35, ny = dx / len * 0.35;
      doors.push('M' + r2(d.p.x + nx) + ' ' + r2(d.p.y + ny) + 'L' + r2(d.p.x - nx) + ' ' + r2(d.p.y - ny) + 'L' + r2(d.inward.x) + ' ' + r2(d.inward.y) + 'Z');
    });
    res.footprints.forEach(function (fp) {
      out.push('<polygon points="' + pts(fp) + '" fill="none" stroke="#1d1d1f" stroke-width=".3" stroke-linejoin="round"/>');
    });
    out.push('<path d="' + wins.join('') + '" stroke="#fff" stroke-width=".34" fill="none"/>');
    out.push('<path d="' + wins.join('') + '" stroke="#000f9f" stroke-width=".12" fill="none"/>');
    out.push('<path d="' + doors.join('') + '" fill="#000f9f"/>');

    if (color === 'kamers' && o.meubels) out.push(furnitureSvg(res));

    if (labels) {
      res.units.forEach(function (u) {
        var b = bboxOf([u.poly]), w = b[2] - b[0], h = b[3] - b[1];
        if (color === 'type') {
          var fs = Math.max(0.55, Math.min(1.15, Math.min(w / 5.2, h / 3)));
          out.push('<text x="' + r2(u.center.x) + '" y="' + r2(u.center.y - fs * 0.15) + '" font-size="' + r2(fs) + '" font-weight="600" text-anchor="middle" fill="' + TYPE_INK[u.type] + '">' + esc(u.naam) + '</text>');
          out.push('<text x="' + r2(u.center.x) + '" y="' + r2(u.center.y + fs * 0.95) + '" font-size="' + r2(fs * 0.8) + '" text-anchor="middle" fill="' + TYPE_INK[u.type] + '">' + nf(u.area) + ' m²</text>');
        } else {
          u.rooms.forEach(function (rm) {
            var rb = bboxOf([rm.poly]), rw = rb[2] - rb[0], rh = rb[3] - rb[1];
            var txt = rm.kind === 'woon' ? u.naam + ' · ' + nf(u.area) + ' m²' : ROOM_SHORT[rm.kind];
            var fs2 = Math.min(0.62, rh / 1.6, rw / (txt.length * 0.52));
            if (fs2 < 0.3) { txt = ROOM_SHORT[rm.kind]; fs2 = Math.min(0.62, rh / 1.6, rw / (txt.length * 0.52)); }
            if (fs2 < 0.28) return;
            out.push('<text x="' + r2((rb[0] + rb[2]) / 2) + '" y="' + r2((rb[1] + rb[3]) / 2 + fs2 * 0.35) + '" font-size="' + r2(fs2) + '" text-anchor="middle" fill="#1d1d1f">' + esc(txt) + '</text>');
          });
        }
      });
    }
    return out.join('');
  }

  // ---------- inrichting (schematisch, alleen in rechthoekige kamers) ----------
  function furnitureSvg(res) {
    var out = [];
    res.units.forEach(function (u) {
      u.rooms.forEach(function (rm) {
        var pl = rm.poly;
        if (pl.length !== 4) return;
        var o = pl[0], ux = pl[1].x - o.x, uy = pl[1].y - o.y, vx = pl[3].x - o.x, vy = pl[3].y - o.y;
        var w = Math.hypot(ux, uy), h = Math.hypot(vx, vy);
        if (w < 0.8 || h < 0.8 || Math.abs(ux * vx + uy * vy) > 0.01 * w * h) return;
        ux /= w; uy /= w; vx /= h; vy /= h;
        function pt(a, b) { return r2(o.x + ux * a + vx * b) + ',' + r2(o.y + uy * a + vy * b); }
        function R(a, b, c, d, fill) {
          out.push('<polygon points="' + pt(a, b) + ' ' + pt(a + c, b) + ' ' + pt(a + c, b + d) + ' ' + pt(a, b + d) + '" fill="' + (fill || '#fff') + '"/>');
        }
        function L(a, b, c, d) { out.push('<path d="M' + pt(a, b).replace(',', ' ') + 'L' + pt(c, d).replace(',', ' ') + '"/>'); }
        function C(a, b, r) { var q = pt(a, b).split(','); out.push('<circle cx="' + q[0] + '" cy="' + q[1] + '" r="' + r + '" fill="#fff"/>'); }
        function counter(a, b, len, alongU) {
          if (len < 1.5) return;
          if (alongU) { R(a, b, len, 0.6); R(a + 0.2, b + 0.1, 0.5, 0.4); C(a + len - 0.55, b + 0.3, 0.13); C(a + len - 0.25, b + 0.3, 0.13); }
          else { R(a, b, 0.6, len); R(a + 0.1, b + 0.2, 0.4, 0.5); C(a + 0.3, b + len - 0.55, 0.13); C(a + 0.3, b + len - 0.25, 0.13); }
        }
        function toilet(a, b) { R(a, b + 0.42, 0.4, 0.18); R(a + 0.03, b, 0.34, 0.42); }
        if (rm.kind === 'slaap') {
          var bw = w >= 2.8 && h >= 3 ? 1.6 : 0.9;
          if (w >= 2.6 && h >= bw + 1.3) {
            var b0 = h - bw - 0.6;
            R(0.08, b0, 2.0, bw); R(0.14, b0 + 0.1, 0.4, bw - 0.2); L(0.75, b0, 0.75, b0 + bw);
          } else if (h >= 2.6 && w >= bw + 0.8) {
            R(0.08, h - 2.5, bw, 2.0); R(0.18, h - 0.96, bw - 0.2, 0.4); L(0.08, h - 1.2, 0.08 + bw, h - 1.2);
          }
          if (h >= 3.3 && w >= 2.4) R(w - 1.3, 0.08, 1.2, 0.6);
        } else if (rm.kind === 'woon') {
          if (w >= 2.8 && h >= 2.6) {
            R(0.3, h - 1.3, 2.2, 0.9); L(0.3, h - 0.62, 2.5, h - 0.62);
            if (h >= 3.4) R(0.9, h - 2.2, 1.0, 0.5);
          }
          if (w >= 4.6 && h >= 3) {
            var tx = w - 1.7, ty = h - 2.5;
            R(tx, ty, 0.9, 1.6);
            [0.2, 1.0].forEach(function (d) { R(tx - 0.45, ty + d, 0.4, 0.4); R(tx + 0.95, ty + d, 0.4, 0.4); });
          }
          if (/keuken/.test(rm.naam) && h >= 3.6) counter(Math.max(0.08, w - 0.08 - Math.min(3, w * 0.55)), 0.08, Math.min(3, w * 0.55), true);
        } else if (rm.kind === 'keuken') {
          if (w >= h) counter(0.08, 0.08, w - 0.16, true); else counter(0.08, 0.08, h - 0.16, false);
        } else if (rm.kind === 'bad') {
          if (w >= 1.5 && h >= 1.5) {
            R(0.06, 0.06, 0.9, 0.9); L(0.06, 0.06, 0.96, 0.96);
            R(w - 0.7, 0.06, 0.6, 0.45);
            if (h >= 2 && w >= 1.7) toilet(w - 0.5, h - 0.68);
          }
        } else if (rm.kind === 'wc') {
          toilet(w / 2 - 0.2, h - 0.68);
        }
      });
    });
    return '<g stroke="#6b6b70" stroke-width=".04" fill="none" stroke-linejoin="round">' + out.join('') + '</g>';
  }

  function dimsSvg(res) {
    var out = [];
    res.bars.concat(res.dimEdges || []).forEach(function (b) {
      var m = { x: (b.poly[0].x + b.poly[1].x) / 2, y: (b.poly[0].y + b.poly[1].y) / 2 };
      var off = 2.2, p = { x: m.x - b.n.x * off, y: m.y - b.n.y * off };
      var ang = Math.atan2(b.a.y, b.a.x) * 180 / Math.PI;
      if (ang > 90) ang -= 180; else if (ang <= -90) ang += 180;
      out.push('<text x="' + r2(p.x) + '" y="' + r2(p.y + 0.3) + '" font-size=".95" fill="#6b6b70" text-anchor="middle"' +
        (Math.abs(ang) > 0.5 ? ' transform="rotate(' + r2(ang) + ' ' + r2(p.x) + ' ' + r2(p.y) + ')"' : '') + '>' + nf(b.L, 1) + ' m</text>');
    });
    return out.join('');
  }

  function handlesSvg() {
    var out = [];
    if (state.P.mode === 'contour') {
      var c = state.P.contour;
      c.forEach(function (p, i) {
        var q = c[(i + 1) % c.length];
        out.push('<circle class="handle mid" data-m="' + i + '" cx="' + r2((p.x + q.x) / 2) + '" cy="' + r2((p.y + q.y) / 2) + '" r=".75" fill="#fff" stroke="#000f9f" stroke-width=".18" stroke-dasharray=".3 .25"/>');
      });
      c.forEach(function (p, i) {
        out.push('<circle class="handle" data-i="' + i + '" cx="' + p.x + '" cy="' + p.y + '" r="1.1" fill="' + (i === selected ? '#000f9f' : '#fff') + '" stroke="#000f9f" stroke-width=".35"/>');
      });
      return out.join('');
    }
    var sp = state.P.spine;
    out.push('<polyline points="' + pts(sp) + '" fill="none" stroke="#000f9f" stroke-width=".12" stroke-dasharray=".5 .4" opacity=".55" pointer-events="none"/>');
    sp.forEach(function (p, i) {
      out.push('<circle class="handle" data-i="' + i + '" cx="' + p.x + '" cy="' + p.y + '" r="1.1" fill="#fff" stroke="#000f9f" stroke-width=".35"/>');
    });
    return out.join('');
  }

  // ---------- 3D (axonometrie) ----------
  var CX = 0.866, CY = 0.5;
  function iso(p, z) { return { x: (p.x - p.y) * CX, y: (p.x + p.y) * CY - z }; }
  function view3d(res) {
    var P = state.P, n = Math.max(1, P.floors | 0), h = P.floorH, out = [];
    for (var k = 0; k < n - 1; k++) {
      var z0 = k * h, z1 = (k + 1) * h, walls = [];
      res.footprints.forEach(function (fp) {
        var sa = 0, e;
        for (e = 0; e < fp.length; e++) sa += fp[e].x * fp[(e + 1) % fp.length].y - fp[(e + 1) % fp.length].x * fp[e].y;
        for (e = 0; e < fp.length; e++) {
          var p = fp[e], q = fp[(e + 1) % fp.length], sg = sa > 0 ? 1 : -1;
          var mx = (p.x + q.x) / 2, my = (p.y + q.y) / 2, nx = (q.y - p.y) * sg, ny = -(q.x - p.x) * sg;
          if (nx + ny <= 0.01) continue;
          walls.push({ d: mx + my, xface: Math.abs(nx) > Math.abs(ny), poly: [iso(p, z0), iso(q, z0), iso(q, z1), iso(p, z1)] });
        }
      });
      walls.sort(function (a, b) { return a.d - b.d; });
      walls.forEach(function (w) {
        out.push('<polygon points="' + pts(w.poly) + '" fill="' + (w.xface ? '#c3c8ea' : '#dcdff3') + '" stroke="#fff" stroke-width=".12" stroke-linejoin="round"/>');
      });
      res.footprints.forEach(function (fp) {
        out.push('<polygon points="' + pts(fp.map(function (p) { return iso(p, z1); })) + '" fill="#eef0fa" stroke="#eef0fa" stroke-width=".1"/>');
      });
    }
    var zt = (n - 1) * h;
    out.push('<g transform="matrix(' + CX + ' ' + CY + ' ' + (-CX) + ' ' + CY + ' 0 ' + (-zt) + ')">' +
      planSvg(res, { color: state.color, labels: false, meubels: state.meubels }) + '</g>');
    return out.join('');
  }
  function bbox3d(res) {
    var P = state.P, zt = (Math.max(1, P.floors | 0) - 1) * P.floorH, polys = [];
    res.footprints.forEach(function (fp) {
      polys.push(fp.map(function (p) { return iso(p, 0); }));
      polys.push(fp.map(function (p) { return iso(p, zt); }));
    });
    return bboxOf(polys);
  }

  // ---------- tekenen ----------
  function fit() {
    if (!result) return;
    var b = state.view === '3d' ? bbox3d(result) : bboxOf(result.footprints);
    var pad = 7, w = b[2] - b[0] + 2 * pad, h = b[3] - b[1] + 2 * pad;
    var r = svg.getBoundingClientRect(), ar = r.width > 0 && r.height > 0 ? r.width / r.height : 1.5;
    if (w / h < ar) { var nw = h * ar; vb = { x: b[0] - pad - (nw - w) / 2, y: b[1] - pad, w: nw, h: h }; }
    else { var nh = w / ar; vb = { x: b[0] - pad, y: b[1] - pad - (nh - h) / 2, w: w, h: nh }; }
    applyVb();
  }
  function applyVb() { svg.setAttribute('viewBox', [vb.x, vb.y, vb.w, vb.h].map(r2).join(' ')); }

  function draw() {
    var inner;
    if (state.view === '3d') {
      inner = view3d(result);
    } else {
      inner = '<defs><pattern id="grid" width="6" height="6" patternUnits="userSpaceOnUse"><path d="M6 0H0V6" fill="none" stroke="#e2e2e6" stroke-width=".06"/></pattern></defs>' +
        '<rect x="-5000" y="-5000" width="10000" height="10000" fill="url(#grid)"/>' +
        planSvg(result, state) + (state.labels ? dimsSvg(result) : '') + handlesSvg();
    }
    svg.innerHTML = inner;
  }

  function thumb(res) {
    var b = bboxOf(res.footprints), pad = 3, out = [];
    res.circ.forEach(function (r) { out.push('<polygon points="' + pts(r.poly) + '" fill="#fff"/>'); });
    res.service.forEach(function (r) { out.push('<polygon points="' + pts(r.poly) + '" fill="#d9d9de"/>'); });
    res.units.forEach(function (u) { out.push('<polygon points="' + pts(u.poly) + '" fill="' + TYPE_COLORS[u.type] + '" stroke="#1d1d1f" stroke-width=".25"/>'); });
    res.cores.forEach(function (c) { out.push('<polygon points="' + pts(c.poly) + '" fill="#000f9f"/>'); });
    return '<svg viewBox="' + [b[0] - pad, b[1] - pad, b[2] - b[0] + 2 * pad, b[3] - b[1] + 2 * pad].map(r2).join(' ') + '" aria-hidden="true">' + out.join('') + '</svg>';
  }

  function isCurrent(def) {
    var P = state.P;
    return P.mode === 'contour' ? Math.abs(def.unitDepth - P.unitDepth) < 0.01 : def.access === P.access && def.flip === P.flip;
  }
  function renderVariants() {
    var P = state.P;
    $('variants').innerHTML = vars.map(function (v, i) {
      var s = v.result.stats, on = isCurrent(v.def);
      return '<button class="card' + (on ? ' on' : '') + '" data-i="' + i + '" aria-pressed="' + on + '">' + thumb(v.result) +
        '<b>' + v.def.naam + '</b><small>' + v.def.sub + '</small>' +
        '<span class="kpi"><strong>' + s.woningen + '</strong> woningen · ' + nf(s.vormfactor * 100) + '% GO/BVO</span></button>';
    }).join('');
  }

  function renderStats() {
    var s = result.stats, P = state.P, rows = [];
    function row(a, b) { rows.push('<tr><td>' + a + '</td><td>' + b + '</td></tr>'); }
    function sep(a) { rows.push('<tr class="sep"><td colspan="2">' + a + '</td></tr>'); }
    sep('Gebouw · ' + s.bouwlagen + ' bouwlagen');
    row('Woningen', nf(s.woningen));
    row('BVO', nf(s.bvo) + ' m²');
    row('GO woningen', nf(s.go) + ' m²');
    row('GO / BVO', nf(s.vormfactor * 100) + '%');
    row('Bouwhoogte', nf(s.hoogte, 1) + ' m');
    sep('Per bouwlaag');
    row('Woningen', nf(s.woningenLaag));
    row('Gem. woninggrootte', nf(s.gemOpp) + ' m²');
    row('Slaapkamers', nf(s.slaapkamersLaag));
    row('Kernen / portieken', nf(s.kernen));
    row('Verkeersruimte', nf(s.verkeerLaag) + ' m²');
    row('Bergingen / techniek', nf(s.bergingLaag) + ' m²');
    sep('Woningmix (gerealiseerd)');
    P.types.forEach(function (t) {
      var pt = s.perType[t.id];
      if (!pt.aantal) return;
      row('<span class="sw" style="display:inline-block;background:' + TYPE_COLORS[t.id] + '"></span> ' + t.naam,
        nf(pt.aantal / s.woningenLaag * 100) + '% · ' + pt.aantal * s.bouwlagen + ' st. · gem. ' + nf(pt.opp / pt.aantal) + ' m²');
    });
    $('stats').innerHTML = rows.join('');
    // doel (genormaliseerd naar 100%) naast wat de vorm nu oplevert
    var mixSum = P.types.reduce(function (a, t) { return a + t.mix; }, 0);
    P.types.forEach(function (t) {
      var el = $('cnt-' + t.id), dl = $('doel-' + t.id);
      if (!el) return;
      dl.textContent = mixSum ? nf(t.mix / mixSum * 100) + '%' : '–';
      el.textContent = s.woningenLaag ? nf(s.perType[t.id].aantal / s.woningenLaag * 100) + '%' : '–';
    });
    var w = $('warn');
    w.hidden = !result.warnings.length;
    w.textContent = result.warnings.join(' ');
  }

  var pending = false;
  function update(refit) {
    vars = S.variants(state.P);
    var cur = vars.filter(function (v) { return isCurrent(v.def); })[0];
    result = cur ? cur.result : S.generate(state.P);
    if (refit || !vb) fit();
    draw(); renderVariants(); renderStats(); save();
  }
  function schedule() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(function () { pending = false; update(false); });
  }

  // ---------- bediening ----------
  var CONTROLS = {
    ctlVorm: [{ k: 'depth', label: 'Gebouwdiepte', min: 9, max: 21, step: 0.3, unit: ' m', d: 1 }],
    ctlContour: [{ k: 'unitDepth', label: 'Woningdiepte (max.)', min: 5.4, max: 10.8, step: 0.3, unit: ' m', d: 1 }],
    ctlGebouw: [
      { k: 'floors', label: 'Bouwlagen', min: 1, max: 20, step: 1, unit: '', d: 0 },
      { k: 'floorH', label: 'Verdiepingshoogte', min: 2.7, max: 3.6, step: 0.05, unit: ' m', d: 2 }
    ],
    ctlOntsluiting: [
      { k: 'corridorW', label: 'Gangbreedte', min: 1.2, max: 2.4, step: 0.1, unit: ' m', d: 1 },
      { k: 'galleryW', label: 'Galerijbreedte', min: 1.2, max: 2.4, step: 0.1, unit: ' m', d: 1 },
      { k: 'maxDist', label: 'Max. loopafstand tot kern', min: 15, max: 45, step: 1, unit: ' m', d: 0 }
    ]
  };

  function buildControls() {
    Object.keys(CONTROLS).forEach(function (box) {
      $(box).innerHTML = CONTROLS[box].map(function (c) {
        return '<div class="ctl"><label for="in-' + c.k + '">' + c.label + '</label><output id="out-' + c.k + '"></output>' +
          '<input type="range" id="in-' + c.k + '" min="' + c.min + '" max="' + c.max + '" step="' + c.step + '"></div>';
      }).join('');
      CONTROLS[box].forEach(function (c) {
        $('in-' + c.k).addEventListener('input', function (e) {
          var v = parseFloat(e.target.value), old = state.P[c.k];
          state.P[c.k] = v;
          if (c.k === 'depth' && !S.validSpine(state.P.spine, v)) { state.P[c.k] = old; e.target.value = old; }
          $('out-' + c.k).textContent = nf(state.P[c.k], c.d) + c.unit;
          if (c.k === 'floors' || c.k === 'floorH') { update(state.view === '3d'); } else schedule();
        });
      });
    });
    $('mix').innerHTML = state.P.types.map(function (t) {
      return '<div class="mixrow"><span class="t"><span class="sw" style="background:' + TYPE_COLORS[t.id] + '"></span>' + t.naam + '</span>' +
        '<input type="number" id="opp-' + t.id + '" min="20" max="250" step="1" aria-label="Oppervlakte ' + t.naam + '">' +
        '<input type="range" id="mix-' + t.id + '" min="0" max="100" step="5" aria-label="Aandeel ' + t.naam + '">' +
        '<span class="cnt doel" id="doel-' + t.id + '"></span><span class="cnt" id="cnt-' + t.id + '"></span></div>';
    }).join('');
    state.P.types.forEach(function (t) {
      $('opp-' + t.id).addEventListener('input', function (e) {
        var v = parseFloat(e.target.value);
        if (v >= 20 && v <= 250) { t.opp = v; schedule(); }
      });
      $('mix-' + t.id).addEventListener('input', function (e) { t.mix = parseFloat(e.target.value); schedule(); });
    });
  }
  function syncControls() {
    Object.keys(CONTROLS).forEach(function (box) {
      CONTROLS[box].forEach(function (c) {
        $('in-' + c.k).value = state.P[c.k];
        $('out-' + c.k).textContent = nf(state.P[c.k], c.d) + c.unit;
      });
    });
    state.P.types.forEach(function (t) { $('opp-' + t.id).value = t.opp; $('mix-' + t.id).value = t.mix; });
    $('chkBalkons').checked = state.P.balkons;
    $('chkLabels').checked = state.labels;
    $('chkVrij').checked = state.vrij;
    setSeg('segMode', state.P.mode);
    document.body.className = 'mode-' + state.P.mode;
    $('chkMeubels').checked = state.meubels;
    setSeg('segAccess', state.P.access); setSeg('segSide', state.P.flip ? 'b' : 'a');
    setSeg('segView', state.view); setSeg('segColor', state.color);
  }
  function setSeg(id, v) {
    Array.prototype.forEach.call($(id).children, function (b) { b.classList.toggle('on', b.dataset.v === v); });
  }

  function tryContour(c) {
    var old = state.P.contour;
    state.P.contour = c;
    if (S.generate(state.P).invalid) { state.P.contour = old; return false; }
    return true;
  }
  function trySpine(sp) {
    if (!S.validSpine(sp, state.P.depth)) return false;
    state.P.spine = sp; return true;
  }
  function addWing(atEnd) {
    var sp = state.P.spine.map(function (p) { return { x: p.x, y: p.y }; });
    var a = atEnd ? sp[sp.length - 2] : sp[1], b = atEnd ? sp[sp.length - 1] : sp[0];
    var dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy), wing = 30;
    var nx = -dy / len, ny = dx / len;
    var opts = [{ x: b.x + nx * wing, y: b.y + ny * wing }, { x: b.x - nx * wing, y: b.y - ny * wing }];
    for (var i = 0; i < 2; i++) {
      var cand = atEnd ? sp.concat([opts[i]]) : [opts[i]].concat(sp);
      if (trySpine(cand) && !S.generate(state.P).warnings.length) { update(true); return; }
    }
    trySpine(sp);
    if (trySpine(atEnd ? sp.concat([opts[0]]) : [opts[0]].concat(sp))) update(true);
  }

  function bind() {
    $('presets').addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      var sp = S.PRESETS[b.dataset.p].map(function (p) { return { x: p.x, y: p.y }; });
      if (!trySpine(sp)) { state.P.depth = 14.4; state.P.spine = sp; syncControls(); }
      update(true);
    });
    $('segMode').addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      state.P.mode = b.dataset.v; selected = -1; syncControls(); update(true);
    });
    $('contours').addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      state.P.contour = S.CONTOURS[b.dataset.p].map(function (p) { return { x: p.x, y: p.y }; });
      selected = -1; update(true);
    });
    $('btnDelPoint').addEventListener('click', function () {
      var c = state.P.contour;
      if (selected < 0 || c.length <= 3) return;
      var next = c.slice(); next.splice(selected, 1);
      if (tryContour(next)) { selected = -1; update(false); }
    });
    $('btnAddStart').addEventListener('click', function () { addWing(false); });
    $('btnAddEnd').addEventListener('click', function () { addWing(true); });
    $('btnRemove').addEventListener('click', function () {
      if (state.P.spine.length > 2 && trySpine(state.P.spine.slice(0, -1))) update(true);
    });
    $('btnReset').addEventListener('click', function () {
      state.P = S.defaults(); state.vrij = false; buildControls(); syncControls(); update(true);
    });
    $('chkBalkons').addEventListener('change', function (e) { state.P.balkons = e.target.checked; update(false); });
    $('chkMeubels').addEventListener('change', function (e) { state.meubels = e.target.checked; update(false); });
    $('chkVrij').addEventListener('change', function (e) { state.vrij = e.target.checked; save(); });
    $('segAccess').addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      state.P.access = b.dataset.v; setSeg('segAccess', state.P.access); update(false);
    });
    $('segSide').addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      state.P.flip = b.dataset.v === 'b'; setSeg('segSide', b.dataset.v); update(false);
    });
    $('chkLabels').addEventListener('change', function (e) { state.labels = e.target.checked; update(false); });
    $('segView').addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      state.view = b.dataset.v; setSeg('segView', state.view); update(true);
    });
    $('segColor').addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      state.color = b.dataset.v; setSeg('segColor', state.color); update(false);
    });
    $('variants').addEventListener('click', function (e) {
      var b = e.target.closest('.card'); if (!b) return;
      var v = vars[+b.dataset.i];
      if (state.P.mode === 'contour') state.P.unitDepth = v.def.unitDepth;
      else { state.P.access = v.def.access; state.P.flip = v.def.flip; }
      syncControls(); update(false);
    });
    $('btnFit').addEventListener('click', fit);
    $('btnSvg').addEventListener('click', function () { saveFile('stramien-plattegrond.svg', exportSvg(), 'image/svg+xml'); });
    $('btnDxf').addEventListener('click', function () { saveFile('stramien-plattegrond.dxf', exportDxf(), 'application/dxf'); });
    window.addEventListener('resize', function () { if (result) fit(); });

    // slepen, verschuiven, zoomen
    var drag = null;
    function world(e) {
      var r = svg.getBoundingClientRect();
      return { x: vb.x + (e.clientX - r.left) / r.width * vb.w, y: vb.y + (e.clientY - r.top) / r.height * vb.h };
    }
    svg.addEventListener('pointerdown', function (e) {
      var h = e.target.closest ? e.target.closest('.handle') : null;
      svg.setPointerCapture(e.pointerId);
      if (h && state.view === '2d' && state.P.mode === 'contour') {
        var c = state.P.contour.slice();
        if (h.dataset.m !== undefined) {
          // nieuw punt midden op een gevelzijde
          var mi = +h.dataset.m, a = c[mi], b2 = c[(mi + 1) % c.length];
          c.splice(mi + 1, 0, { x: (a.x + b2.x) / 2, y: (a.y + b2.y) / 2 });
          state.P.contour = c; selected = mi + 1;
        } else selected = +h.dataset.i;
        drag = { c: selected };
        schedule();
      } else if (h && state.view === '2d') {
        var sp = state.P.spine;
        // per segment: 'h' of 'v' als het recht ligt, anders null (vrije hoek)
        drag = { i: +h.dataset.i, ax: sp.slice(0, -1).map(function (p, k) {
          var dx = Math.abs(sp[k + 1].x - p.x), dy = Math.abs(sp[k + 1].y - p.y);
          return dy < 0.01 ? 'h' : dx < 0.01 ? 'v' : null;
        }) };
      } else {
        drag = { pan: true, cx: e.clientX, cy: e.clientY, x: vb.x, y: vb.y };
        svg.classList.add('pan');
      }
    });
    svg.addEventListener('pointermove', function (e) {
      if (!drag) return;
      if (drag.pan) {
        var r = svg.getBoundingClientRect();
        vb.x = drag.x - (e.clientX - drag.cx) / r.width * vb.w;
        vb.y = drag.y - (e.clientY - drag.cy) / r.height * vb.h;
        applyVb(); return;
      }
      if (drag.c !== undefined) {
        var wc = world(e), cc = state.P.contour.map(function (p) { return { x: p.x, y: p.y }; }), n = cc.length;
        var px = Math.round(wc.x / GRID) * GRID, py = Math.round(wc.y / GRID) * GRID;
        // uitlijnen op de buurpunten, zodat rechte en haakse zijden makkelijk blijven
        [cc[(drag.c + n - 1) % n], cc[(drag.c + 1) % n]].forEach(function (nb) {
          if (Math.abs(px - nb.x) < 0.9) px = nb.x;
          if (Math.abs(py - nb.y) < 0.9) py = nb.y;
        });
        cc[drag.c] = { x: px, y: py };
        if (tryContour(cc)) schedule();
        return;
      }
      var w = world(e), i = drag.i;
      var sp = state.P.spine.map(function (p) { return { x: p.x, y: p.y }; });
      var x = Math.round(w.x / GRID) * GRID, y = Math.round(w.y / GRID) * GRID;
      if (state.vrij) {
        // vrije hoek: richting klikt vast op stappen van 15 graden t.o.v. het buurpunt
        var nb = sp[i > 0 ? i - 1 : i + 1], ddx = w.x - nb.x, ddy = w.y - nb.y, len = Math.hypot(ddx, ddy);
        var ang = Math.atan2(ddy, ddx), step = Math.PI / 12, sn = Math.round(ang / step) * step;
        if (Math.abs(ang - sn) < 0.07) { len = Math.round(len / GRID) * GRID; x = nb.x + Math.cos(sn) * len; y = nb.y + Math.sin(sn) * len; }
        sp[i].x = x; sp[i].y = y;
      } else {
        // haaks: rechte buursegmenten blijven recht, een enkele strook schuift in de lengterichting
        if (sp.length === 2) { if (drag.ax[0] === 'h') y = sp[i].y; else if (drag.ax[0] === 'v') x = sp[i].x; }
        sp[i].x = x; sp[i].y = y;
        if (i > 0) { if (drag.ax[i - 1] === 'h') sp[i - 1].y = y; else if (drag.ax[i - 1] === 'v') sp[i - 1].x = x; }
        if (i < sp.length - 1) { if (drag.ax[i] === 'h') sp[i + 1].y = y; else if (drag.ax[i] === 'v') sp[i + 1].x = x; }
      }
      if (trySpine(sp)) schedule();
    });
    function end() { drag = null; svg.classList.remove('pan'); }
    svg.addEventListener('pointerup', end);
    svg.addEventListener('pointercancel', end);
    svg.addEventListener('dblclick', function (e) {
      var h = e.target.closest ? e.target.closest('.handle') : null;
      if (!h || h.dataset.i === undefined || state.P.mode !== 'contour' || state.P.contour.length <= 3) return;
      var next = state.P.contour.slice(); next.splice(+h.dataset.i, 1);
      if (tryContour(next)) { selected = -1; update(false); }
    });
    svg.addEventListener('wheel', function (e) {
      e.preventDefault();
      var w = world(e), f = Math.pow(1.0015, e.deltaY);
      var nw = Math.max(15, Math.min(1500, vb.w * f)); f = nw / vb.w;
      vb.x = w.x - (w.x - vb.x) * f; vb.y = w.y - (w.y - vb.y) * f; vb.w *= f; vb.h *= f;
      applyVb();
    }, { passive: false });
  }

  // ---------- export ----------
  function exportSvg() {
    var b = bboxOf(result.footprints), pad = 5;
    var w = b[2] - b[0] + 2 * pad, h = b[3] - b[1] + 2 * pad;
    return '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="' +
      [b[0] - pad, b[1] - pad, w, h].map(r2).join(' ') + '" width="' + r2(w * 10) + 'mm" height="' + r2(h * 10) + 'mm" font-family="Barlow, Arial, sans-serif">' +
      '<!-- Stramien · schaal 1:100 -->' + planSvg(result, { color: state.color, labels: state.labels, meubels: state.meubels }) + dimsSvg(result) + '</svg>';
  }

  function exportDxf() {
    var e = [];
    function line(layer, p, q) {
      e.push('0', 'LINE', '8', layer, '10', Math.round(p.x * 1000), '20', Math.round(-p.y * 1000), '11', Math.round(q.x * 1000), '21', Math.round(-q.y * 1000));
    }
    function poly(layer, pl) { for (var i = 0; i < pl.length; i++) line(layer, pl[i], pl[(i + 1) % pl.length]); }
    function text(layer, p, hgt, s) {
      e.push('0', 'TEXT', '8', layer, '10', Math.round(p.x * 1000), '20', Math.round(-p.y * 1000), '40', hgt, '1', s);
    }
    result.footprints.forEach(function (fp) { poly('A-GEVEL', fp); });
    result.circ.forEach(function (r) { poly('A-VERKEER', r.poly); });
    result.service.forEach(function (r) { poly('A-BERGING', r.poly); });
    result.cores.forEach(function (c) {
      poly('A-KERN', c.poly); poly('A-KERN', c.lift);
      c.treads.forEach(function (l) { line('A-KERN', l[0], l[1]); });
    });
    result.units.forEach(function (u) {
      poly('A-WONINGSCHEIDEND', u.poly);
      if (u.balkon) poly('A-BALKON', u.balkon);
      u.rooms.forEach(function (rm) {
        poly('A-BINNENWAND', rm.poly);
        rm.windows.forEach(function (w) { line('A-KOZIJN', w[0], w[1]); });
      });
      text('A-TEKST', { x: u.center.x - 2, y: u.center.y }, 400, u.naam + ' ' + Math.round(u.area) + ' m2');
    });
    return ['0', 'SECTION', '2', 'HEADER', '9', '$INSUNITS', '70', '4', '0', 'ENDSEC', '0', 'SECTION', '2', 'ENTITIES']
      .concat(e, ['0', 'ENDSEC', '0', 'EOF']).join('\n') + '\n';
  }

  function saveFile(name, text, mime) {
    if (downloads) {
      // binnen Claude is .dxf geen toegestane extensie: als .txt bewaren en hernoemen
      var fn = /\.dxf$/.test(name) ? name + '.txt' : name;
      downloads.save({ filename: fn, data: text }).catch(function () { /* geweigerd of niet beschikbaar */ });
      return;
    }
    try {
      var a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([text], { type: mime }));
      a.download = name; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
    } catch (err) { /* download niet mogelijk in deze omgeving */ }
  }

  // ---------- start ----------
  function start(saved) {
    load(saved);
    buildControls(); syncControls(); bind();
    update(true);
    if (window.claude && window.claude.use) {
      window.claude.use('downloads').then(function (d) { downloads = d; }, function () { });
    }
    if (window.claude && window.claude.hot && window.claude.hot.snapshot) {
      window.claude.hot.snapshot(function () { return state; });
    }
  }
  if (window.claude && window.claude.hot && window.claude.hot.ready) window.claude.hot.ready(start);
  else start(window.claude && window.claude.hot && window.claude.hot.data || null);
})();
