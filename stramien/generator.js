/*
 * STRAMIEN — generator
 * Zet een gebouwvorm (orthogonale as + diepte) om in een verdiepingsplattegrond:
 * kernen, ontsluiting, woningen en kamerindelingen. Geen afhankelijkheden;
 * draait in de browser (window.Stramien) en in Node (module.exports).
 *
 * Alle maten in meters. Schermcoördinaten: x naar rechts, y naar beneden.
 */
(function (root) {
  'use strict';

  var EPS = 1e-6;

  var DEFAULT_TYPES = [
    { id: 'studio', naam: 'Studio', slk: 0, opp: 35, mix: 10 },
    { id: 'k2', naam: '2-kamer', slk: 1, opp: 52, mix: 30 },
    { id: 'k3', naam: '3-kamer', slk: 2, opp: 72, mix: 40 },
    { id: 'k4', naam: '4-kamer', slk: 3, opp: 92, mix: 20 },
    { id: 'k5', naam: '5-kamer', slk: 4, opp: 115, mix: 0 }
  ];

  var PRESETS = {
    strook: [{ x: 0, y: 0 }, { x: 60, y: 0 }],
    l: [{ x: 0, y: 0 }, { x: 54, y: 0 }, { x: 54, y: 36 }],
    u: [{ x: 0, y: 36 }, { x: 0, y: 0 }, { x: 60, y: 0 }, { x: 60, y: 36 }],
    z: [{ x: 0, y: 0 }, { x: 36, y: 0 }, { x: 36, y: 30 }, { x: 72, y: 30 }],
    knik: [{ x: 0, y: 0 }, { x: 45, y: 0 }, { x: 76.2, y: 18 }]
  };

  var CONTOURS = {
    blok: [{ x: 0, y: 0 }, { x: 36, y: 5.4 }, { x: 36, y: 27 }, { x: 0, y: 27 }],
    taps: [{ x: 0, y: 0 }, { x: 54, y: 3 }, { x: 54, y: 21 }, { x: 0, y: 14.4 }],
    hoek: [{ x: 0, y: 0 }, { x: 48, y: 0 }, { x: 48, y: 15 }, { x: 19.8, y: 15 }, { x: 13.2, y: 39 }, { x: -3, y: 36 }],
    punt: [{ x: 0, y: 6 }, { x: 16.8, y: 0 }, { x: 33, y: 9 }, { x: 30, y: 30 }, { x: 6, y: 31.2 }]
  };

  function defaults() {
    return {
      spine: PRESETS.l.map(function (p) { return { x: p.x, y: p.y }; }),
      depth: 14.4,
      access: 'corridor', // 'corridor' (middengang) | 'galerij' | 'portiek' | 'binnenkern'
      flip: false,        // spiegelt galerij-/entreezijde of de kernzijde
      corridorW: 1.8,
      galleryW: 1.5,
      coreW: 5.4,
      portiekW: 3.0,
      maxDist: 30,        // max. loopafstand tot een kern
      floors: 5,
      floorH: 3.0,
      balkons: true,
      types: DEFAULT_TYPES.map(function (t) { return Object.assign({}, t); }),
      mode: 'contour',    // 'contour' (vrije contour) | 'wings' (vleugels)
      contour: CONTOURS.blok.map(function (p) { return { x: p.x, y: p.y }; }),
      unitDepth: 7.2      // gewenste woningdiepte bij een vrije contour
    };
  }

  // ---------- kleine helpers ----------
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function sign(v) { return v > EPS ? 1 : v < -EPS ? -1 : 0; }

  function toWorld(bar, x, y) {
    return { x: bar.o.x + bar.a.x * x + bar.n.x * y, y: bar.o.y + bar.a.y * x + bar.n.y * y };
  }

  function rect(bar, x0, x1, y0, y1) {
    var xa = Math.min(x0, x1), xb = Math.max(x0, x1);
    var ya = Math.min(y0, y1), yb = Math.max(y0, y1);
    return {
      bar: bar.i, x0: xa, x1: xb, y0: ya, y1: yb,
      area: (xb - xa) * (yb - ya),
      poly: [toWorld(bar, xa, ya), toWorld(bar, xb, ya), toWorld(bar, xb, yb), toWorld(bar, xa, yb)]
    };
  }

  // ---------- vorm → stroken ("bars") ----------
  // Haakse hoek: oneven segmenten lopen door over de hoek, even segmenten sluiten erop aan.
  // Vrije hoek: beide stroken worden ingekort en de hoek wordt een wigvormige knoop.
  function cornerInfo(spine, i, D) {
    var p = spine[i - 1], c = spine[i], q = spine[i + 1];
    var l1 = Math.hypot(c.x - p.x, c.y - p.y) || 1, l2 = Math.hypot(q.x - c.x, q.y - c.y) || 1;
    var a = { x: (c.x - p.x) / l1, y: (c.y - p.y) / l1 }, b = { x: (q.x - c.x) / l2, y: (q.y - c.y) / l2 };
    var cos = clamp(a.x * b.x + a.y * b.y, -1, 1), phi = Math.acos(cos);
    var right = Math.abs(cos) < 0.005;
    return {
      C: c, aA: a, aB: b, phi: phi, right: right,
      t: right ? D / 2 : D / 2 * Math.tan(phi / 2),
      sOut: -sign(b.x * -a.y + b.y * a.x) // buitenzijde van de bocht, als factor op de normaal
    };
  }

  function buildBars(spine, D) {
    var n = spine.length - 1, bars = [], corners = [], i;
    for (i = 1; i < n; i++) corners[i] = cornerInfo(spine, i, D);
    for (i = 0; i < n; i++) {
      var p = spine[i], q = spine[i + 1];
      var len = Math.hypot(q.x - p.x, q.y - p.y);
      var a = len > EPS ? { x: (q.x - p.x) / len, y: (q.y - p.y) / len } : { x: 1, y: 0 };
      var owner = i % 2 === 1;
      var c0 = corners[i], c1 = corners[i + 1];
      var s0 = !c0 ? 0 : c0.right ? (owner ? -D / 2 : D / 2) : c0.t;
      var s1 = !c1 ? 0 : c1.right ? (owner ? D / 2 : -D / 2) : -c1.t;
      var L = len - s0 + s1;
      bars.push({
        i: i, a: a, n: { x: -a.y, y: a.x },
        o: { x: p.x + a.x * s0, y: p.y + a.y * s0 },
        L: L, D: D, owner: owner,
        free0: !c0 || (c0.right && owner), free1: !c1 || (c1.right && owner),
        attached0: !!c0 && c0.right && !owner, attached1: !!c1 && c1.right && !owner,
        junctions: []
      });
    }
    for (i = 0; i < n; i++) {
      var b = bars[i];
      if (!b.owner) continue;
      if (corners[i] && corners[i].right) {
        var prev = bars[i - 1];
        b.junctions.push({ xc: D / 2, side: sign(-(prev.a.x * b.n.x + prev.a.y * b.n.y)) });
      }
      if (corners[i + 1] && corners[i + 1].right) {
        var next = bars[i + 1];
        b.junctions.push({ xc: b.L - D / 2, side: sign(next.a.x * b.n.x + next.a.y * b.n.y) });
      }
    }
    bars.forEach(function (b) {
      b.poly = [toWorld(b, 0, -D / 2), toWorld(b, b.L, -D / 2), toWorld(b, b.L, D / 2), toWorld(b, 0, D / 2)];
    });
    bars.knots = corners.filter(function (c) { return c && !c.right && c.t > 0.02; });
    return bars;
  }

  function bbox(poly) {
    var xs = poly.map(function (p) { return p.x; }), ys = poly.map(function (p) { return p.y; });
    return [Math.min.apply(0, xs), Math.min.apply(0, ys), Math.max.apply(0, xs), Math.max.apply(0, ys)];
  }
  function polyArea(poly) {
    var s = 0;
    for (var i = 0; i < poly.length; i++) {
      var p = poly[i], q = poly[(i + 1) % poly.length];
      s += p.x * q.y - q.x * p.y;
    }
    return Math.abs(s) / 2;
  }

  function centroid(poly) {
    var x = 0, y = 0;
    poly.forEach(function (p) { x += p.x; y += p.y; });
    return { x: x / poly.length, y: y / poly.length };
  }
  // Houdt het deel van een veelhoek (lokale u,v) links van de schuine lijn u = u0 + (u1-u0)*v/d.
  function clipSlant(poly, u0, u1, d) {
    function inside(p) { return p.u <= u0 + (u1 - u0) * p.v / d + EPS; }
    function cut(p, q) {
      var fp = p.u - (u0 + (u1 - u0) * p.v / d), fq = q.u - (u0 + (u1 - u0) * q.v / d), r = fp / (fp - fq);
      return { u: p.u + (q.u - p.u) * r, v: p.v + (q.v - p.v) * r };
    }
    var out = [];
    for (var i = 0; i < poly.length; i++) {
      var p = poly[i], q = poly[(i + 1) % poly.length], ip = inside(p), iq = inside(q);
      if (ip) out.push(p);
      if (ip !== iq) out.push(cut(p, q));
    }
    return out;
  }
  // Kiest het woningtype dat qua oppervlak het best bij een restvorm past (null = past niet).
  function typeForArea(area, ctx) {
    var best = -1;
    ctx.types.forEach(function (t, ti) {
      if (best < 0 || Math.abs(t.opp - area) < Math.abs(ctx.types[best].opp - area)) best = ti;
    });
    if (best < 0 || area < 0.75 * ctx.types[best].opp) return -1;
    return best;
  }

  // Trapeziumvormige helft van een hoekwoning: u langs de gevel vanaf het strookeinde,
  // v van de entreezijde (v=0) naar de gevel (v=d); de schuine zijde is de deellijn van de hoek.
  function trapRooms(org, du, dv, d, u0, u1, n, facade) {
    function W(p) { return { x: org.x + du.x * p.u + dv.x * p.v, y: org.y + du.y * p.u + dv.y * p.v }; }
    var lay = layoutSingle(u1, d, n), rooms = [], slk = 0;
    lay.rooms.forEach(function (r) {
      var pl = clipSlant([{ u: r[2], v: r[4] }, { u: r[3], v: r[4] }, { u: r[3], v: r[5] }, { u: r[2], v: r[5] }], u0, u1, d);
      if (pl.length < 3) return;
      var poly = pl.map(W), area = polyArea(poly), wins = [];
      if (area < 1.5) return;
      if (r[0] === 'slaap') { if (area < 5) return; slk++; }
      if (facade && WINDOW_KINDS[r[0]] && Math.abs(r[5] - d) < EPS) {
        var a = r[2], b = Math.min(r[3], u1), m = Math.max(0.35, (b - a) * 0.2);
        if (b - a - 2 * m >= 0.5) wins.push([W({ u: a + m, v: d }), W({ u: b - m, v: d })]);
      }
      rooms.push({ kind: r[0], naam: r[1], area: area, poly: poly, windows: wins });
    });
    var du0 = Math.min(lay.door.u, u0 / 2);
    return { rooms: rooms, slk: slk, door: { p: W({ u: du0, v: 0 }), inward: W({ u: du0, v: 0.7 }) }, W: W };
  }

  function pushCornerUnit(ti, poly, rooms, slk, door, ctx) {
    var t = ctx.types[ti];
    ctx.counts[ti]++; ctx.total++;
    var b = bbox(poly);
    var u = {
      id: ++ctx.uid, type: t.id, naam: t.naam, bar: -1, hoek: true,
      area: polyArea(poly), breedte: b[2] - b[0], diepte: b[3] - b[1], slk: slk,
      poly: poly, center: centroid(poly), rooms: rooms, door: door, balkon: null
    };
    ctx.units.push(u);
    return u.area;
  }

  // Hoekknoop bij een vrije hoek: verkeersruimte loopt door, de wig wordt met hoekwoningen
  // gevuld. Past er geen woningtype, dan blijft de wig grijs (berging/techniek).
  function addKnot(k, D, ctx) {
    var P = ctx.P, C = k.C, t = k.t, so = k.sOut, H = D / 2;
    var nA = { x: -k.aA.y * so, y: k.aA.x * so }, nB = { x: -k.aB.y * so, y: k.aB.x * so };
    var mB = { x: -k.aB.x, y: -k.aB.y };
    function PA(s) { return { x: C.x - k.aA.x * t + nA.x * s, y: C.y - k.aA.y * t + nA.y * s }; }
    function PB(s) { return { x: C.x + k.aB.x * t + nB.x * s, y: C.y + k.aB.y * t + nB.y * s }; }
    var O = { x: C.x + k.aA.x * t + nA.x * H, y: C.y + k.aA.y * t + nA.y * H };
    function M(s) { var f = s / H; return { x: C.x + (O.x - C.x) * f, y: C.y + (O.y - C.y) * f }; }
    function len(s) { return t * (1 + s / H); } // lengte van een helft, gemeten op afstand s uit de as
    var kite = [PA(-H), PA(H), O, PB(H)], kiteArea = polyArea(kite), usedArea = 0;
    var side = P.flip ? 1 : -1;
    function strip(s1, s2, kind) {
      var poly = [PA(s1), M(s1), PB(s1), PB(s2), M(s2), PA(s2)];
      var c = { poly: poly, area: polyArea(poly), kind: kind };
      ctx.circ.push(c); usedArea += c.area;
    }
    // woningen tussen entreelijn s1 en de buitengevel
    function outerUnits(s1) {
      var d = H - s1, u0 = len(s1), u1 = 2 * t, half = (u0 + u1) / 2 * d;
      var ti = typeForArea(half, ctx);
      if (ti >= 0) {
        var maxOpp = ctx.types[ctx.types.length - 1].opp;
        // te groot voor één woning: elke helft splitsen in een rechte woning en een hoekwoning
        var um = half > 1.35 * maxOpp ? Math.min(half / (2 * d), u0 * 0.9) : 0;
        var t1 = um ? typeForArea(um * d, ctx) : -1, t2 = um ? typeForArea(half - um * d, ctx) : -1;
        if (t1 < 0 || t2 < 0) um = 0;
        [[PA(s1), k.aA, nA], [PB(s1), mB, nB]].forEach(function (h) {
          var org = h[0], du = h[1], dv = h[2];
          function W(u, v) { return { x: org.x + du.x * u + dv.x * v, y: org.y + du.y * u + dv.y * v }; }
          var tr;
          if (um) {
            tr = trapRooms(org, du, dv, d, um, um, ctx.types[t1].slk, true);
            usedArea += pushCornerUnit(t1, [W(0, 0), W(um, 0), W(um, d), W(0, d)], tr.rooms, tr.slk, tr.door, ctx);
          }
          var tj = um ? t2 : ti;
          tr = trapRooms(W(um, 0), du, dv, d, u0 - um, u1 - um, ctx.types[tj].slk, true);
          usedArea += pushCornerUnit(tj, [W(um, 0), W(u0, 0), W(u1, d), W(um, d)], tr.rooms, tr.slk, tr.door, ctx);
        });
        return true;
      }
      ti = typeForArea(2 * half, ctx);
      if (ti < 0) return false;
      // één hoekwoning over beide helften: wonen aan de ene, slapen aan de andere zijde
      var trA = trapRooms(PA(s1), k.aA, nA, d, u0, u1, 0, true);
      var polyB = [PB(s1), PB(H), O, M(s1)], bed = ctx.types[ti].slk > 0;
      var m = 0.2, w0 = PB(H), wv = { x: O.x - w0.x, y: O.y - w0.y };
      trA.rooms.push({
        kind: bed ? 'slaap' : 'woon', naam: bed ? 'Slaapkamer 1' : 'Woonkamer', area: polyArea(polyB), poly: polyB,
        windows: [[{ x: w0.x + wv.x * m, y: w0.y + wv.y * m }, { x: w0.x + wv.x * (1 - m), y: w0.y + wv.y * (1 - m) }]]
      });
      usedArea += pushCornerUnit(ti, [PA(s1), PA(H), O, PB(H), PB(s1), M(s1)], trA.rooms, bed ? 1 : 0, trA.door, ctx);
      return true;
    }
    // woningen aan de binnenzijde van de bocht, met alleen ramen aan de galerij
    function innerUnits(s1) {
      var half = len(s1) * (s1 + H) / 2;
      function one(ti, poly, e0, e1) {
        var mid = { x: (e0.x + e1.x) / 2, y: (e0.y + e1.y) / 2 }, cc = centroid(poly);
        var l = Math.hypot(cc.x - mid.x, cc.y - mid.y) || 1;
        var w = [{ x: e0.x + (e1.x - e0.x) * 0.2, y: e0.y + (e1.y - e0.y) * 0.2 }, { x: e0.x + (e1.x - e0.x) * 0.8, y: e0.y + (e1.y - e0.y) * 0.8 }];
        var room = { kind: 'woon', naam: 'Woonkamer / keuken', area: polyArea(poly), poly: poly, windows: [w] };
        usedArea += pushCornerUnit(ti, poly, [room], 0,
          { p: e0.x === e1.x && e0.y === e1.y ? mid : { x: e0.x + (e1.x - e0.x) * 0.1, y: e0.y + (e1.y - e0.y) * 0.1 }, inward: { x: mid.x + (cc.x - mid.x) / l * 0.7, y: mid.y + (cc.y - mid.y) / l * 0.7 } }, ctx);
      }
      var ti = typeForArea(half, ctx);
      if (ti >= 0) {
        one(ti, [PA(-H), PA(s1), M(s1)], PA(s1), M(s1));
        one(ti, [PB(-H), M(s1), PB(s1)], M(s1), PB(s1));
        return;
      }
      ti = typeForArea(2 * half, ctx);
      if (ti >= 0) one(ti, [PA(-H), PA(s1), M(s1), PB(s1)], PA(s1), M(s1));
    }

    if (P.access === 'corridor') {
      strip(-P.corridorW / 2, P.corridorW / 2, 'gang');
      outerUnits(P.corridorW / 2);
    } else if (P.access === 'galerij') {
      var g = H - P.galleryW;
      if (so * side > 0) { strip(g, H, 'galerij'); innerUnits(g); }
      else { strip(-H, -g, 'galerij'); outerUnits(-g); }
    } else {
      // portiek / binnenkern: een hoekportiek aan de binnenzijde ontsluit de hoekwoningen
      var h = Math.sqrt(22 * D / (2 * t)), sK = h - H;
      if (h <= 0.55 * D) {
        var snapU = ctx.units.length;
        if (outerUnits(sK)) {
          var cp = [PA(-H), PA(sK), M(sK), PB(sK)], cc = centroid(cp);
          var core = { poly: cp, area: polyArea(cp), kind: 'portiek', treads: [],
            lift: cp.map(function (p) { return { x: cc.x + (p.x - cc.x) * 0.4, y: cc.y + (p.y - cc.y) * 0.4 }; }) };
          ctx.cores.push(core); usedArea += core.area;
        } else ctx.units.length = snapU;
      }
    }
    ctx.service.push({ poly: kite, area: Math.max(0, kiteArea - usedArea) });
    ctx.knots.push({ poly: kite, area: kiteArea });
  }

  // ---------- kernposities langs een strook ----------
  function corePositions(L, fixed, maxDist) {
    var out = [], k, n;
    fixed = fixed.slice().sort(function (a, b) { return a - b; });
    if (!fixed.length) {
      n = Math.max(1, Math.ceil(L / (2 * maxDist) - EPS));
      for (k = 1; k <= n; k++) out.push(L * (2 * k - 1) / (2 * n));
      return out;
    }
    function endStretch(len, from, dir) {
      var m = Math.max(0, Math.ceil((len / maxDist - 1) / 2 - EPS));
      for (var q = 1; q <= m; q++) out.push(from + dir * len * (2 * q) / (2 * m + 1));
    }
    endStretch(fixed[0], fixed[0], -1);
    endStretch(L - fixed[fixed.length - 1], fixed[fixed.length - 1], 1);
    for (k = 0; k < fixed.length - 1; k++) {
      var gap = fixed[k + 1] - fixed[k];
      n = Math.max(0, Math.ceil(gap / (2 * maxDist) - EPS) - 1);
      for (var q = 1; q <= n; q++) out.push(fixed[k] + gap * q / (n + 1));
    }
    return out;
  }

  function freeIntervals(L, blocked) {
    var bs = blocked.slice().sort(function (a, b) { return a[0] - b[0]; });
    var out = [], x = 0;
    bs.forEach(function (b) {
      if (b[0] - x > EPS) out.push([x, b[0]]);
      x = Math.max(x, b[1]);
    });
    if (L - x > EPS) out.push([x, L]);
    return out;
  }

  // ---------- woningbreedtes en verdeling ----------
  var DUAL_MIN = [4.2, 4.8, 5.4, 6.6, 7.8];
  function minWidth(t, dual) {
    if (dual) return DUAL_MIN[Math.min(t.slk, DUAL_MIN.length - 1)];
    return t.slk === 0 ? 4.2 : 3.6 + 2.4 * t.slk;
  }
  function widthFor(t, depth, dual) { return Math.max(t.opp / depth, minWidth(t, dual)); }

  // Vult een lengte met woningen volgens de gevraagde mix (globale tellers in ctx).
  function pack(len, depth, dual, portiekW, ctx) {
    var types = ctx.types, items = [], rem = len, overhead = 0, guard = 0;
    var ws = types.map(function (t) { return widthFor(t, depth, dual); });
    function score(ti) { return ctx.share[ti] * (ctx.total + 1) - ctx.counts[ti]; }
    while (guard++ < 500) {
      var oh = portiekW && items.length % 2 === 0 ? portiekW : 0;
      var best = -1;
      for (var ti = 0; ti < types.length; ti++) {
        if (ws[ti] * 0.92 + oh > rem + EPS) continue;
        if (best < 0 || score(ti) > score(best) + EPS) best = ti;
      }
      if (best < 0) break;
      items.push(best); rem -= ws[best] + oh; overhead += oh;
      ctx.counts[best]++; ctx.total++;
    }
    if (!items.length) return null;
    var avail = len - overhead;
    function sum() { return items.reduce(function (s, ti) { return s + ws[ti]; }, 0); }
    // restlengte: woningen opwaarderen naar een groter type i.p.v. alles uitrekken
    guard = 0;
    while (avail / sum() > 1.12 && guard++ < 50) {
      var pick = -1, pickScore = -Infinity, s = sum();
      for (var k = 0; k < items.length; k++) {
        var up = items[k] + 1;
        if (up >= types.length) continue;
        if (avail / (s - ws[items[k]] + ws[up]) < 0.92) continue;
        var sc = ctx.share[up] * ctx.total - ctx.counts[up];
        if (sc > pickScore) { pickScore = sc; pick = k; }
      }
      if (pick < 0) break;
      ctx.counts[items[pick]]--; items[pick]++; ctx.counts[items[pick]]++;
    }
    var f = avail / sum();
    return items.map(function (ti) { return { ti: ti, w: ws[ti] * f }; });
  }

  // grootste woningen op de kop
  function arrange(items, free0, free1) {
    var s = items.slice().sort(function (a, b) { return b.w - a.w; });
    if (free0 && free1) {
      var left = [], right = [];
      s.forEach(function (it, k) { (k % 2 ? right : left).push(it); });
      return left.concat(right.reverse());
    }
    if (free0) return s;
    if (free1) return s.reverse();
    return items;
  }

  // ---------- kamerindeling ----------
  // Lokale woningcoördinaten: u over de breedte, v over de diepte (v=0 entreezijde, v=d gevel).
  function layoutSingle(w, d, n) {
    var rooms = [];
    var ds = clamp(d * 0.36, 2.1, 3.0);
    if (d - ds < 3.3) ds = Math.max(1.2, d - 3.3);
    var k = Math.max(0, Math.min(n, Math.floor((w - 3.3) / 2.4 + EPS)));
    var bw = k ? clamp((w - Math.max(3.6, w * 0.42)) / k, 2.4, 3.4) : 0;
    var lw = w - k * bw;
    for (var i = 0; i < k; i++) rooms.push(['slaap', 'Slaapkamer ' + (i + 1), lw + i * bw, lw + (i + 1) * bw, ds, d]);
    var hw = clamp(w * 0.25, 1.3, 2.2), bath = clamp(w * 0.3, 1.8, 2.7);
    var rest = w - hw - bath;
    if (rest < 0.9) { bath += rest; rest = 0; }
    // brede woning: het overschot wordt een inpandige keuken i.p.v. een te grote berging
    var extra = rest > 3.4 ? rest - 2.8 : 0;
    rooms.push(['woon', extra ? 'Woonkamer' : 'Woonkamer / keuken', 0, lw, ds, d]);
    rooms.push(['hal', 'Hal', 0, hw, 0, ds]);
    var x = hw;
    if (extra) { rooms.push(['keuken', 'Keuken', x, x + extra, 0, ds]); x += extra; rest -= extra; }
    rooms.push(['bad', 'Badkamer', x, x + bath, 0, ds]);
    x += bath;
    if (rest >= 1.9) { rooms.push(['wc', 'Toilet', x, x + 1.0, 0, ds]); x += 1.0; }
    if (w - x > EPS) rooms.push(['berging', 'Berging', x, w, 0, ds]);
    return { rooms: rooms, slk: k, door: { u: hw / 2, v: 0, side: 'v0' }, living: [0, lw] };
  }

  function layoutDual(w, d, n, sideDoor) {
    var rooms = [], i;
    var df = clamp(d * 0.32, 2.7, 4.2), dm = clamp(d * 0.2, 1.6, 2.6);
    if (d - df - dm < 3.6) { df = d * 0.36; dm = d * 0.2; }
    var hw = clamp(w * 0.2, 1.2, 1.6), fw = w - hw;
    var kf = Math.max(0, Math.min(n, Math.floor(fw / 2.4 + EPS)));
    var kitchen = false;
    if (kf === 0) {
      rooms.push(['keuken', 'Keuken', hw, w, 0, df]); kitchen = true;
    } else {
      var bwf = fw / kf;
      if (bwf > 3.6 && fw - kf * 3.0 >= 1.8) { bwf = 3.0; kitchen = true; }
      for (i = 0; i < kf; i++) rooms.push(['slaap', 'Slaapkamer ' + (i + 1), hw + i * bwf, hw + (i + 1) * bwf, 0, df]);
      if (kitchen) rooms.push(['keuken', 'Keuken', hw + kf * bwf, w, 0, df]);
    }
    var bath = clamp(fw * 0.5, 1.8, 2.8), rest = fw - bath;
    if (rest < 0.9) { bath = fw; rest = 0; }
    rooms.push(['bad', 'Badkamer', hw, hw + bath, df, df + dm]);
    var x = hw + bath;
    if (rest >= 1.9) { rooms.push(['wc', 'Toilet', x, x + 1.0, df, df + dm]); x += 1.0; }
    if (w - x > EPS) rooms.push(['berging', 'Berging', x, w, df, df + dm]);
    var r = n - kf;
    var kb = Math.max(0, Math.min(r, Math.floor((w - 3.6) / 2.4 + EPS)));
    var bwb = kb ? clamp((w - Math.max(3.9, w * 0.5)) / kb, 2.4, 3.3) : 0;
    var lw = w - kb * bwb;
    rooms.push(['woon', kitchen ? 'Woonkamer' : 'Woonkamer / keuken', 0, lw, df + dm, d]);
    for (i = 0; i < kb; i++) rooms.push(['slaap', 'Slaapkamer ' + (kf + i + 1), lw + i * bwb, lw + (i + 1) * bwb, df + dm, d]);
    rooms.push(['hal', 'Hal', 0, hw, 0, df + dm]);
    var door = sideDoor ? { u: 0, v: df + dm / 2, side: 'u0' } : { u: hw / 2, v: 0, side: 'v0' };
    return { rooms: rooms, slk: kf + kb, door: door, living: [0, lw] };
  }

  var WINDOW_KINDS = { woon: 1, slaap: 1, keuken: 1 };

  function makeUnit(bar, x0, x1, yE, yF, ti, o, ctx) {
    var t = ctx.types[ti], w = x1 - x0, d = Math.abs(yF - yE), sg = yF > yE ? 1 : -1;
    var lay = o.dual ? layoutDual(w, d, t.slk, o.sideDoor) : layoutSingle(w, d, t.slk);
    var mirror = o.mirror;
    function P(u, v) { return toWorld(bar, mirror ? x1 - u : x0 + u, yE + sg * v); }
    var fU0 = mirror ? o.fx1 : o.fx0, fU1 = mirror ? o.fx0 : o.fx1;
    function win(a, b, axisU) {
      var len = axisU ? b.u - a.u : b.v - a.v, m = Math.max(0.35, len * 0.2);
      if (len - 2 * m < 0.5) return null;
      return axisU ? [P(a.u + m, a.v), P(b.u - m, b.v)] : [P(a.u, a.v + m), P(b.u, b.v - m)];
    }
    var rooms = lay.rooms.map(function (r) {
      var u0 = r[2], u1 = r[3], v0 = r[4], v1 = r[5], wins = [];
      if (WINDOW_KINDS[r[0]]) {
        if (Math.abs(v1 - d) < EPS) wins.push(win({ u: u0, v: d }, { u: u1, v: d }, true));
        if (o.dual && v0 < EPS) wins.push(win({ u: u0, v: 0 }, { u: u1, v: 0 }, true));
        if (fU0 && u0 < EPS) wins.push(win({ u: 0, v: v0 }, { u: 0, v: v1 }, false));
        if (fU1 && Math.abs(u1 - w) < EPS) wins.push(win({ u: w, v: v0 }, { u: w, v: v1 }, false));
      }
      return {
        kind: r[0], naam: r[1], area: (u1 - u0) * (v1 - v0),
        poly: [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)],
        windows: wins.filter(Boolean)
      };
    });
    var dr = lay.door, dp = P(dr.u, dr.v);
    var din = dr.side === 'v0' ? P(dr.u, dr.v + 0.7) : P(dr.u + 0.7, dr.v);
    var unit = {
      id: ++ctx.uid, type: t.id, naam: t.naam, bar: bar.i,
      area: w * d, breedte: w, diepte: d, slk: lay.slk,
      poly: rect(bar, x0, x1, yE, yF).poly,
      center: toWorld(bar, (x0 + x1) / 2, (yE + yF) / 2),
      rooms: rooms, door: { p: dp, inward: din }, balkon: null
    };
    if (ctx.P.balkons && o.balkon !== false) {
      var b0 = lay.living[0] + 0.3, b1 = Math.min(lay.living[1] - 0.3, b0 + 3.6);
      if (b1 - b0 >= 1.8) unit.balkon = [P(b0, d), P(b1, d), P(b1, d + 1.5), P(b0, d + 1.5)];
    }
    ctx.units.push(unit);
    return unit;
  }

  function addCore(bar, x0, x1, y0, y1, kind, ctx) {
    var r = rect(bar, x0, x1, y0, y1);
    r.kind = kind;
    var w = r.x1 - r.x0, h = r.y1 - r.y0, lines = [], k, m;
    // schematisch: lift (vierkant met kruis) + trap (treden)
    if (w >= h) {
      var lw = Math.min(2.1, w * 0.36);
      r.lift = rect(bar, r.x0 + 0.25, r.x0 + lw, r.y0 + 0.25, r.y1 - 0.25).poly;
      m = Math.max(3, Math.round((w - lw - 0.5) / 0.5));
      for (k = 0; k <= m; k++) {
        var xx = r.x0 + lw + 0.25 + (w - lw - 0.5) * k / m;
        lines.push([toWorld(bar, xx, r.y0 + 0.25), toWorld(bar, xx, r.y1 - 0.25)]);
      }
      lines.push([toWorld(bar, r.x0 + lw + 0.25, (r.y0 + r.y1) / 2), toWorld(bar, r.x1 - 0.25, (r.y0 + r.y1) / 2)]);
    } else {
      var lh = Math.min(2.1, h * 0.36);
      r.lift = rect(bar, r.x0 + 0.25, r.x1 - 0.25, r.y0 + 0.25, r.y0 + lh).poly;
      m = Math.max(3, Math.round((h - lh - 0.5) / 0.5));
      for (k = 0; k <= m; k++) {
        var yy = r.y0 + lh + 0.25 + (h - lh - 0.5) * k / m;
        lines.push([toWorld(bar, r.x0 + 0.25, yy), toWorld(bar, r.x1 - 0.25, yy)]);
      }
      lines.push([toWorld(bar, (r.x0 + r.x1) / 2, r.y0 + lh + 0.25), toWorld(bar, (r.x0 + r.x1) / 2, r.y1 - 0.25)]);
    }
    r.treads = lines;
    ctx.cores.push(r);
    return r;
  }
  function addCirc(bar, x0, x1, y0, y1, kind, ctx) {
    if (Math.abs(x1 - x0) < EPS || Math.abs(y1 - y0) < EPS) return;
    var r = rect(bar, x0, x1, y0, y1); r.kind = kind; ctx.circ.push(r);
  }
  function addService(bar, x0, x1, y0, y1, ctx) {
    if (Math.abs(x1 - x0) < EPS || Math.abs(y1 - y0) < EPS) return;
    ctx.service.push(rect(bar, x0, x1, y0, y1));
  }

  // Vult een strook [a,b] met woningen (en portieken) of, als er niets past, met bergingen.
  function addUnitsStrip(bar, a, b, yE, yF, o, ctx) {
    var depth = Math.abs(yF - yE), P = ctx.P;
    var pw = o.portiek ? P.portiekW : 0;
    var items = pack(b - a, depth, o.dual, pw, ctx);
    if (!items) { addService(bar, a, b, yE, yF, ctx); return; }
    var free0 = a < EPS && bar.free0, free1 = Math.abs(b - bar.L) < EPS && bar.free1;
    items = arrange(items, free0, free1);
    var x = a, sg = yF > yE ? 1 : -1;
    items.forEach(function (it, k) {
      var x1 = x + it.w, last = k === items.length - 1;
      var fx0 = k === 0 && free0, fx1 = last && free1 && !(o.portiek && k % 2 === 0);
      var mirror;
      if (o.portiek) mirror = k % 2 === 0;       // hal aan de portiekzijde
      else if (fx1 && !fx0) mirror = true;        // woonkamer op de kop
      else if (fx0) mirror = false;
      else mirror = k % 2 === 1;
      makeUnit(bar, x, x1, yE, yF, it.ti, { dual: o.dual, fx0: fx0, fx1: fx1, mirror: mirror, sideDoor: !!o.portiek }, ctx);
      x = x1;
      if (o.portiek && k % 2 === 0) {
        var cd = Math.min(depth, 5.6);
        addCore(bar, x, x + pw, yE, yE + sg * cd, 'portiek', ctx);
        addService(bar, x, x + pw, yE + sg * cd, yF, ctx);
        x += pw;
      }
    });
  }

  // Knoop waar een haakse vleugel aansluit (galerij- en portiekontsluiting).
  function junctionBlock(bar, j, mode, galSide, ctx) {
    var P = ctx.P, D = bar.D, s = j.side;
    var x0 = Math.max(0, j.xc - D / 2), x1 = Math.min(bar.L, j.xc + D / 2);
    var yHall;
    if (mode === 'galerij' && galSide === s) {
      yHall = s * (D / 2 - P.galleryW);
    } else {
      addCirc(bar, x0, x1, s * (D / 2 - P.corridorW), s * D / 2, 'hal', ctx);
      yHall = s * (D / 2 - P.corridorW);
    }
    var galOuter = mode === 'galerij' && galSide === -s;
    var yOut = galOuter ? -s * (D / 2 - P.galleryW) : -s * D / 2;
    var avail = Math.abs(yOut - yHall), band = Math.min(5.4, avail);
    var units = !galOuter && avail - band >= 4.2;
    if (!units) band = avail;
    var yBand = yHall - s * band;
    var cw = Math.min(P.coreW, x1 - x0);
    addCore(bar, j.xc - cw / 2, j.xc + cw / 2, yHall, yBand, 'kern', ctx);
    addService(bar, x0, j.xc - cw / 2, yHall, yBand, ctx);
    addService(bar, j.xc + cw / 2, x1, yHall, yBand, ctx);
    if (units) addUnitsStrip(bar, x0, x1, yBand, yOut, { dual: false }, ctx);
    return [x0, x1];
  }

  // Binnenkern: per kern een cluster met twee doorzonwoningen op de flanken en
  // een of twee woningen tegenover de inpandige kern.
  function pickType(ctx, ok) {
    var best = -1;
    for (var ti = 0; ti < ctx.types.length; ti++) {
      if (ok && !ok(ctx.types[ti])) continue;
      var sc = ctx.share[ti] * (ctx.total + 1) - ctx.counts[ti];
      if (best < 0 || sc > ctx.share[best] * (ctx.total + 1) - ctx.counts[best] + EPS) best = ti;
    }
    if (best < 0) return pickType(ctx, null);
    ctx.counts[best]++; ctx.total++;
    return best;
  }
  function addClusters(bar, a, b, side, ctx) {
    var P = ctx.P, D = bar.D, c = P.corridorW, len = b - a;
    var two = D >= 13.2;
    var kb = two ? clamp(D - 11, 4.2, 6.0) : clamp(D - 5.5, 4.2, 6.0);
    var s = two ? (D - kb) / 2 : D - kb;
    var yE = side * D / 2, yF = -side * D / 2;
    function small(t) { return t.slk <= 1; }
    function big(t) { return t.slk >= 1; }
    var clusters = [], used = 0, guard = 0;
    while (guard++ < 200) {
      var snap = { counts: ctx.counts.slice(), total: ctx.total };
      var cl = { A: pickType(ctx, big), B: pickType(ctx, small), C: two ? pickType(ctx, small) : -1, D: pickType(ctx, big) };
      cl.wA = widthFor(ctx.types[cl.A], D, true); cl.wD = widthFor(ctx.types[cl.D], D, true);
      cl.wm = Math.max(P.coreW + 2.4, widthFor(ctx.types[cl.B], s, false), two ? widthFor(ctx.types[cl.C], s, false) : 0);
      cl.len = cl.wA + cl.wm + cl.wD;
      if (used + cl.len * 0.85 > len + EPS) { ctx.counts = snap.counts; ctx.total = snap.total; break; }
      clusters.push(cl); used += cl.len;
    }
    if (!clusters.length) { addUnitsStrip(bar, a, b, yE, yF, { dual: true, portiek: true }, ctx); return; }
    var f = len / used, x = a;
    var free0 = a < EPS && bar.free0, free1 = Math.abs(b - bar.L) < EPS && bar.free1;
    clusters.forEach(function (cl, k) {
      var wA = cl.wA * f, wm = cl.wm * f, wD = cl.wD * f, xm = x + wA, xc = xm + wm / 2;
      var cw = Math.min(P.coreW, wm);
      makeUnit(bar, x, xm, yE, yF, cl.A, { dual: true, sideDoor: true, mirror: true, fx0: k === 0 && free0, fx1: false }, ctx);
      makeUnit(bar, xm + wm, xm + wm + wD, yE, yF, cl.D, { dual: true, sideDoor: true, mirror: false, fx0: false, fx1: k === clusters.length - 1 && free1 }, ctx);
      var y0, y1; // kernband: y0 = zijde met de hal, y1 = overzijde
      if (two) { y0 = side * kb / 2; y1 = -side * kb / 2; }
      else { y0 = side * (D / 2 - kb); y1 = side * D / 2; }
      var yh = y0 + (y1 > y0 ? c : -c);
      addCirc(bar, xm, xm + wm, y0, yh, 'hal', ctx);
      addCore(bar, xc - cw / 2, xc + cw / 2, yh, y1, 'kern', ctx);
      addService(bar, xm, xc - cw / 2, yh, y1, ctx);
      addService(bar, xc + cw / 2, xm + wm, yh, y1, ctx);
      if (two) {
        makeUnit(bar, xm, xm + wm, y0, side * D / 2, cl.B, { dual: false, mirror: false }, ctx);
        makeUnit(bar, xm, xm + wm, y1, -side * D / 2, cl.C, { dual: false, mirror: true }, ctx);
      } else {
        makeUnit(bar, xm, xm + wm, y0, yF, cl.B, { dual: false, mirror: k % 2 === 1 }, ctx);
      }
      x = xm + wm + wD;
    });
  }

  function layoutBar(bar, ctx) {
    var P = ctx.P, D = bar.D, L = bar.L, c = P.corridorW, mode = P.access;
    if (L < 1) return;
    var fixed = bar.junctions.map(function (j) { return j.xc; });
    if (bar.attached0) fixed.push(0);
    if (bar.attached1) fixed.push(L);
    var extra = mode === 'portiek' || mode === 'binnenkern' ? [] : corePositions(L, fixed, P.maxDist);
    var cw = Math.min(P.coreW, L);
    function coreInterval(xk) {
      var a = clamp(xk - cw / 2, 0, L - cw);
      return [a, a + cw];
    }
    function overlaps(iv, list) {
      return list.some(function (b) { return iv[0] < b[1] - EPS && iv[1] > b[0] + EPS; });
    }

    if (mode === 'corridor') {
      addCirc(bar, 0, L, -c / 2, c / 2, 'gang', ctx);
      var coreSide = P.flip ? 1 : -1;
      [1, -1].forEach(function (s) {
        var blocked = [];
        bar.junctions.forEach(function (j) {
          if (j.side !== s) return;
          var x0 = Math.max(0, j.xc - D / 2), x1 = Math.min(L, j.xc + D / 2);
          var coreLeft = j.xc >= L / 2; // kern aan de binnenzijde van de strook
          var ka = [x0, j.xc - c / 2], kb = [j.xc + c / 2, x1];
          var core = coreLeft ? ka : kb, serv = coreLeft ? kb : ka;
          addCore(bar, core[0], core[1], s * c / 2, s * D / 2, 'kern', ctx);
          addService(bar, serv[0], serv[1], s * c / 2, s * D / 2, ctx);
          addCirc(bar, j.xc - c / 2, j.xc + c / 2, s * c / 2, s * D / 2, 'gang', ctx);
          blocked.push([x0, x1]);
        });
        if (s === coreSide) {
          extra.forEach(function (xk) {
            var iv = coreInterval(xk);
            if (overlaps(iv, blocked)) return;
            addCore(bar, iv[0], iv[1], s * c / 2, s * D / 2, 'kern', ctx);
            blocked.push(iv);
          });
        }
        freeIntervals(L, blocked).forEach(function (iv) {
          addUnitsStrip(bar, iv[0], iv[1], s * c / 2, s * D / 2, { dual: false }, ctx);
        });
      });
      return;
    }

    var side = P.flip ? 1 : -1; // galerij- of entreezijde
    var blocked = [];
    var yE, yF = -side * D / 2;
    if (mode === 'galerij') {
      addCirc(bar, 0, L, side * (D / 2 - P.galleryW), side * D / 2, 'galerij', ctx);
      yE = side * (D / 2 - P.galleryW);
    } else {
      yE = side * D / 2;
    }
    bar.junctions.forEach(function (j) { blocked.push(junctionBlock(bar, j, mode, side, ctx)); });
    extra.forEach(function (xk) {
      var iv = coreInterval(xk);
      if (overlaps(iv, blocked)) return;
      var du = Math.abs(yF - yE), cd = Math.min(du, 5.6);
      addCore(bar, iv[0], iv[1], yE, yE - side * cd, 'kern', ctx);
      addService(bar, iv[0], iv[1], yE - side * cd, yF, ctx);
      blocked.push(iv);
    });
    freeIntervals(L, blocked).forEach(function (iv) {
      if (mode === 'binnenkern') addClusters(bar, iv[0], iv[1], side, ctx);
      else addUnitsStrip(bar, iv[0], iv[1], yE, yF, { dual: true, portiek: mode === 'portiek' }, ctx);
    });
  }

  // Overlappen twee convexe veelhoeken? (scheidende-as-test, met kleine tolerantie)
  function polysOverlap(A, B) {
    var polys = [A, B];
    for (var k = 0; k < 2; k++) {
      var pl = polys[k];
      for (var i = 0; i < pl.length; i++) {
        var p = pl[i], q = pl[(i + 1) % pl.length], nx = q.y - p.y, ny = p.x - q.x;
        var len = Math.hypot(nx, ny); if (len < EPS) continue;
        nx /= len; ny /= len;
        var a0 = Infinity, a1 = -Infinity, b0 = Infinity, b1 = -Infinity;
        A.forEach(function (v) { var d = v.x * nx + v.y * ny; a0 = Math.min(a0, d); a1 = Math.max(a1, d); });
        B.forEach(function (v) { var d = v.x * nx + v.y * ny; b0 = Math.min(b0, d); b1 = Math.max(b1, d); });
        if (a1 <= b0 + 0.05 || b1 <= a0 + 0.05) return false;
      }
    }
    return true;
  }

  // Controleert of de vorm bruikbaar is (vleugels lang genoeg, geen te scherpe hoeken).
  var MAX_TURN = 120 * Math.PI / 180;
  function validSpine(spine, D) {
    if (!spine || spine.length < 2) return false;
    var n = spine.length - 1, i, trims = [];
    for (i = 1; i < n; i++) {
      var c = cornerInfo(spine, i, D);
      if (c.phi > MAX_TURN + 1e-9) return false;
      trims[i] = c.t;
    }
    for (i = 0; i < n; i++) {
      var len = Math.hypot(spine[i + 1].x - spine[i].x, spine[i + 1].y - spine[i].y);
      if (len < (trims[i] || 0) + (trims[i + 1] || 0) + 6) return false;
    }
    return true;
  }


  // =====================================================================
  // VRIJE CONTOUR
  // De gevel krimpt naar binnen (rechte-skeletmethode). De zone tussen gevel
  // en binnenlijn wordt per gevelzijde in woningen verdeeld; binnenin komt
  // de gang of ring, en bij een diepe vorm de kern met bergingen.
  // =====================================================================
  function cross(a, b) { return a.x * b.y - a.y * b.x; }
  function signedArea(poly) {
    var s = 0;
    for (var i = 0; i < poly.length; i++) { var p = poly[i], q = poly[(i + 1) % poly.length]; s += p.x * q.y - q.x * p.y; }
    return s / 2;
  }
  function segsCross(a, b, c, d) {
    function o(p, q, r) { return (q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x); }
    var d1 = o(a, b, c), d2 = o(a, b, d), d3 = o(c, d, a), d4 = o(c, d, b);
    return ((d1 > EPS && d2 < -EPS) || (d1 < -EPS && d2 > EPS)) && ((d3 > EPS && d4 < -EPS) || (d3 < -EPS && d4 > EPS));
  }
  function isSimple(poly) {
    var n = poly.length;
    for (var i = 0; i < n; i++) for (var j = i + 1; j < n; j++) {
      if (j === i || (j + 1) % n === i || (i + 1) % n === j) continue;
      if (segsCross(poly[i], poly[(i + 1) % n], poly[j], poly[(j + 1) % n])) return false;
    }
    return true;
  }
  function pointIn(poly, p) {
    var c = false;
    for (var i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      var a = poly[i], b = poly[j];
      if ((a.y > p.y) !== (b.y > p.y) && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x) c = !c;
    }
    return c;
  }
  function areaCentroid(poly) {
    var a = 0, x = 0, y = 0;
    for (var i = 0; i < poly.length; i++) {
      var p = poly[i], q = poly[(i + 1) % poly.length], f = p.x * q.y - q.x * p.y;
      a += f; x += (p.x + q.x) * f; y += (p.y + q.y) * f;
    }
    return Math.abs(a) < EPS ? centroid(poly) : { x: x / (3 * a), y: y / (3 * a) };
  }
  // Houdt het deel van een veelhoek aan de binnenzijde van de lijn door (px,py) met normaal (nx,ny).
  function clipHalf(poly, px, py, nx, ny) {
    var out = [];
    for (var i = 0; i < poly.length; i++) {
      var p = poly[i], q = poly[(i + 1) % poly.length];
      var dp = (p.x - px) * nx + (p.y - py) * ny, dq = (q.x - px) * nx + (q.y - py) * ny;
      if (dp >= -1e-9) out.push(p);
      if ((dp > 1e-9 && dq < -1e-9) || (dp < -1e-9 && dq > 1e-9)) {
        var r = dp / (dp - dq);
        out.push({ x: p.x + (q.x - p.x) * r, y: p.y + (q.y - p.y) * r });
      }
    }
    return out;
  }
  function clipX(poly, a, b) { return clipHalf(clipHalf(poly, a, 0, 1, 0), b, 0, -1, 0); }
  function convexClip(subject, clip) {
    var s = signedArea(clip) > 0 ? 1 : -1, out = subject;
    for (var i = 0; i < clip.length && out.length; i++) {
      var p = clip[i], q = clip[(i + 1) % clip.length];
      out = clipHalf(out, p.x, p.y, -(q.y - p.y) * s, (q.x - p.x) * s);
    }
    return out;
  }

  function contourEdges(pts) {
    var poly = pts.map(function (p) { return { x: p.x, y: p.y }; });
    if (signedArea(poly) < 0) poly.reverse();
    // samenvallende en in elkaars verlengde liggende punten weg
    var clean = [], n = poly.length;
    for (var i = 0; i < n; i++) {
      var a = poly[(i + n - 1) % n], b = poly[i], c = poly[(i + 1) % n];
      var l1 = Math.hypot(b.x - a.x, b.y - a.y), l2 = Math.hypot(c.x - b.x, c.y - b.y);
      if (l1 < 0.05) continue;
      if (l2 > 0.05 && Math.abs(cross({ x: b.x - a.x, y: b.y - a.y }, { x: c.x - b.x, y: c.y - b.y })) / (l1 * l2) < 0.003 &&
        (b.x - a.x) * (c.x - b.x) + (b.y - a.y) * (c.y - b.y) > 0) continue;
      clean.push(b);
    }
    return clean.map(function (p, k) {
      var q = clean[(k + 1) % clean.length], L = Math.hypot(q.x - p.x, q.y - p.y);
      var a = { x: (q.x - p.x) / L, y: (q.y - p.y) / L };
      return { i: k, V0: p, V1: q, a: a, n: { x: -a.y, y: a.x }, L: L };
    });
  }
  function vertexAt(e, f, t) {
    var den = cross(e.a, f.a);
    if (Math.abs(den) < 1e-9) return null;
    var p1 = { x: e.V0.x + e.n.x * t, y: e.V0.y + e.n.y * t }, p2 = { x: f.V0.x + f.n.x * t, y: f.V0.y + f.n.y * t };
    var s = cross({ x: p2.x - p1.x, y: p2.y - p1.y }, f.a) / den;
    return { x: p1.x + e.a.x * s, y: p1.y + e.a.y * s };
  }
  // Laat de gevel tot afstand tEnd naar binnen krimpen. Geeft per gevelzijde het vlak
  // tussen gevel en binnenlijn (faces) en de binnenlijn zelf (wave).
  function shrink(E, tEnd) {
    var act = E.map(function (e) { return e.i; }), t = 0, guard = 0;
    var Lt = E.map(function (e) { return [e.V0]; }), Rt = E.map(function (e) { return [e.V1]; });
    var faces = E.map(function () { return null; });
    while (guard++ < 500) {
      var m = act.length;
      if (m < 3) return { collapsed: true, T: t };
      var best = -1, tm = Infinity, k;
      for (k = 0; k < m; k++) {
        var p = E[act[(k + m - 1) % m]], e = E[act[k]], q = E[act[(k + 1) % m]];
        var A0 = vertexAt(p, e, t), B0 = vertexAt(e, q, t), A1 = vertexAt(p, e, t + 1), B1 = vertexAt(e, q, t + 1);
        if (!A0 || !B0 || !A1 || !B1) return { collapsed: true, T: t };
        var l0 = (B0.x - A0.x) * e.a.x + (B0.y - A0.y) * e.a.y, l1 = (B1.x - A1.x) * e.a.x + (B1.y - A1.y) * e.a.y;
        if (l1 - l0 < -1e-9) { var tc = t + Math.max(0, l0) / (l0 - l1); if (tc < tm) { tm = tc; best = k; } }
      }
      if (best < 0 || tm >= tEnd) break;
      var pe = act[(best + m - 1) % m], ee = act[best], qe = act[(best + 1) % m];
      var X = vertexAt(E[pe], E[ee], tm);
      faces[ee] = [E[ee].V0].concat(Rt[ee], [X], Lt[ee].slice(1).reverse());
      Rt[pe].push(X); Lt[qe].push(X);
      act.splice(best, 1); t = tm;
    }
    var wave = [], mm = act.length;
    for (var w = 0; w < mm; w++) {
      var pp = E[act[(w + mm - 1) % mm]], cur = E[act[w]], nn = E[act[(w + 1) % mm]];
      var A = vertexAt(pp, cur, tEnd), B = vertexAt(cur, nn, tEnd);
      if (!A || !B) return { collapsed: true, T: t };
      faces[act[w]] = [cur.V0].concat(Rt[act[w]], [B, A], Lt[act[w]].slice(1).reverse());
      wave.push(A);
    }
    return { collapsed: false, faces: faces, wave: wave };
  }
  function waveOk(E, t) {
    var r = shrink(E, t);
    return !r.collapsed && r.wave.length >= 3 && signedArea(r.wave) > 0.5 && isSimple(r.wave) ? r : null;
  }
  // Grootste afstand waarover de gevel kan krimpen zonder dat de vorm dichtloopt.
  function maxShrink(E) {
    var lo = 0, hi = 200, i;
    var r = shrink(E, 1e6);
    if (r.collapsed) hi = r.T;
    if (waveOk(E, hi - 0.01)) return hi;
    for (i = 0; i < 30; i++) { var mid = (lo + hi) / 2; if (waveOk(E, mid)) lo = mid; else hi = mid; }
    return lo;
  }

  // Eén woning binnen een gevelvlak. Lokale coördinaten: x langs de gevel, y naar binnen.
  function contourUnit(U, fr, dd, ti, mirror, ctx) {
    var t = ctx.types[ti], bb = bbox(U), x0 = bb[0], x1 = bb[2], w = x1 - x0;
    var lay = layoutSingle(w, dd, t.slk), rooms = [], slk = 0;
    function W(p) { return { x: fr.o.x + fr.a.x * p.x + fr.n.x * p.y, y: fr.o.y + fr.a.y * p.x + fr.n.y * p.y }; }
    lay.rooms.forEach(function (r) {
      var a = mirror ? x1 - r[3] : x0 + r[2], b = mirror ? x1 - r[2] : x0 + r[3];
      var rect = [{ x: a, y: dd - r[5] }, { x: b, y: dd - r[5] }, { x: b, y: dd - r[4] }, { x: a, y: dd - r[4] }];
      var pl = convexClip(rect, U);
      if (pl.length < 3) return;
      var area = polyArea(pl), wins = [];
      if (area < 1.5) return;
      if (r[0] === 'slaap') { if (area < 5) return; slk++; }
      if (WINDOW_KINDS[r[0]]) {
        var xs = pl.filter(function (q) { return Math.abs(q.y) < 0.01 && q.x > -0.01 && q.x < fr.L + 0.01; }).map(function (q) { return q.x; });
        if (xs.length >= 2) {
          var f0 = Math.min.apply(0, xs), f1 = Math.max.apply(0, xs), m = Math.max(0.35, (f1 - f0) * 0.2);
          if (f1 - f0 - 2 * m >= 0.5) wins.push([W({ x: f0 + m, y: 0 }), W({ x: f1 - m, y: 0 })]);
        }
      }
      rooms.push({ kind: r[0], naam: r[1], area: area, poly: pl.map(W), windows: wins });
    });
    // voordeur aan de gangzijde
    var deep = Math.max.apply(0, U.map(function (q) { return q.y; }));
    var ix = U.filter(function (q) { return q.y > deep - 0.01; }).map(function (q) { return q.x; });
    var i0 = Math.min.apply(0, ix), i1 = Math.max.apply(0, ix);
    var dx = mirror ? x1 - lay.door.u : x0 + lay.door.u;
    dx = i1 - i0 > 1 ? clamp(dx, i0 + 0.45, i1 - 0.45) : (i0 + i1) / 2;
    var poly = U.map(W);
    ctx.units.push({
      id: ++ctx.uid, type: t.id, naam: t.naam, bar: -1,
      area: polyArea(poly), breedte: w, diepte: dd, slk: slk,
      poly: poly, center: areaCentroid(poly), rooms: rooms,
      door: { p: W({ x: dx, y: deep }), inward: W({ x: dx, y: deep - 0.7 }) }, balkon: null
    });
  }

  // Vult een deel van een gevelvlak met woningen volgens de mix, verdeeld op oppervlak.
  function fillSegment(S, fr, dd, ctx, firstOfFace, lastOfFace) {
    var area = polyArea(S), W = function (p) { return { x: fr.o.x + fr.a.x * p.x + fr.n.x * p.y, y: fr.o.y + fr.a.y * p.x + fr.n.y * p.y }; };
    if (S.length < 3 || area < 1) return;
    var items = area >= 0.75 * ctx.types[0].opp ? pack(area / dd, dd, false, 0, ctx) : null;
    if (!items) { ctx.service.push({ poly: S.map(W), area: area }); return; }
    var bb = bbox(S), lo = bb[0], hi = bb[2], acc = 0, prev = lo;
    function left(x) { return polyArea(clipHalf(S, x, 0, -1, 0)); }
    items.forEach(function (it, k) {
      var x;
      if (k === items.length - 1) x = hi;
      else {
        acc += it.w * dd;
        var a = prev, b = hi;
        for (var q = 0; q < 40; q++) { var mid = (a + b) / 2; if (left(mid) < acc) a = mid; else b = mid; }
        x = (a + b) / 2;
      }
      var U = clipX(S, prev, x);
      if (U.length >= 3 && polyArea(U) > 1) {
        var mirror = k === items.length - 1 && lastOfFace ? true : k === 0 && firstOfFace ? false : k % 2 === 1;
        contourUnit(U, fr, dd, it.ti, mirror, ctx);
      }
      prev = x;
    });
  }

  function generateContour(P) {
    var ctx = makeCtx(P), warnings = [], c = P.corridorW;
    var E = contourEdges(P.contour || []);
    var outline = E.map(function (e) { return e.V0; });
    function fail(msg) {
      warnings.push(msg);
      return {
        bars: [], knots: [], footprints: outline.length >= 3 ? [outline] : [], dimEdges: [], invalid: true,
        units: [], cores: [], circ: [], service: [], stats: makeStats(P, 0, ctx), warnings: warnings
      };
    }
    if (E.length < 3 || !isSimple(outline)) return fail('De contour kruist zichzelf.');
    var bvo = signedArea(outline), T = maxShrink(E);
    var dd = Math.min(P.unitDepth, T - c / 2);
    if (dd < 3.6) return fail('De vorm is te smal voor woningen aan een gang.');
    var band = waveOk(E, dd);
    if (!band) return fail('De vorm is te smal voor woningen aan een gang.');
    var inner = T > dd + c + 0.3 ? waveOk(E, dd + c) : null;
    if (inner && signedArea(inner.wave) < 12) inner = null;
    var ringLen = 0;
    band.wave.forEach(function (p, i) { var q = band.wave[(i + 1) % band.wave.length]; ringLen += Math.hypot(q.x - p.x, q.y - p.y); });

    // kernen
    var slots = E.map(function () { return []; });
    function pseudoBar(o, a, n) { return { i: -1, o: o, a: a, n: n }; }
    if (inner) {
      var R = inner.wave, n = Math.max(1, Math.round(ringLen / (4 * P.maxDist))), ax = { x: 1, y: 0 }, best = 0;
      R.forEach(function (p, i) {
        var q = R[(i + 1) % R.length], l = Math.hypot(q.x - p.x, q.y - p.y);
        if (l > best) { best = l; ax = { x: (q.x - p.x) / l, y: (q.y - p.y) / l }; }
      });
      var nrm = { x: -ax.y, y: ax.x }, cen = areaCentroid(R);
      var loc = R.map(function (p) { return { x: (p.x - cen.x) * ax.x + (p.y - cen.y) * ax.y, y: (p.x - cen.x) * nrm.x + (p.y - cen.y) * nrm.y }; });
      var lb = bbox(loc), placed = 0;
      for (var k = 1; k <= n; k++) {
        var sx = lb[0] + (lb[2] - lb[0]) * (2 * k - 1) / (2 * n);
        var col = clipX(loc, sx - 0.05, sx + 0.05);
        if (col.length < 3) continue;
        var cb = bbox(col), ch = Math.min(5.4, cb[3] - cb[1] - 0.2), cy = (cb[1] + cb[3]) / 2, done = false;
        for (var cw = P.coreW; cw >= 3 && !done; cw -= 0.6) for (var hh = ch; hh >= 2.6 && !done; hh -= 0.4) {
          var ok = [[-1, -1], [1, -1], [1, 1], [-1, 1]].every(function (s) { return pointIn(loc, { x: sx + s[0] * cw / 2, y: cy + s[1] * hh / 2 }); });
          if (ok) { addCore(pseudoBar(cen, ax, nrm), sx - cw / 2, sx + cw / 2, cy - hh / 2, cy + hh / 2, 'kern', ctx); done = true; placed++; }
        }
      }
      var coreArea = ctx.cores.reduce(function (s, r) { return s + r.area; }, 0), ra = signedArea(R);
      if (!placed && ra <= 90) {
        var cc = areaCentroid(R);
        ctx.cores.push({ poly: R, area: ra, kind: 'kern', treads: [], lift: R.map(function (p) { return { x: cc.x + (p.x - cc.x) * 0.35, y: cc.y + (p.y - cc.y) * 0.35 }; }) });
      } else {
        if (!placed) warnings.push('Geen plek gevonden voor een kern in het binnengebied.');
        ctx.service.push({ poly: R, area: Math.max(0, ra - coreArea), over: true });
      }
      ctx.circ.push({ poly: band.wave, area: signedArea(band.wave) - ra, kind: 'gang' });
    } else {
      // smalle vorm: de kern neemt de plaats in van een stuk gevelzone
      var nc = Math.max(1, Math.ceil(ringLen / 2 / (2 * P.maxDist) - EPS));
      var order = E.slice().sort(function (a, b) { return b.L - a.L; }).filter(function (e) { return e.L >= P.coreW + 9; });
      var per = {}, cnt = 0;
      for (var g = 0; g < nc && order.length; g++) { var ed = order[g % order.length]; per[ed.i] = (per[ed.i] || 0) + 1; }
      Object.keys(per).forEach(function (key) {
        var e = E[+key], F = band.faces[e.i]; if (!F) return;
        var Fl = F.map(function (p) { return { x: (p.x - e.V0.x) * e.a.x + (p.y - e.V0.y) * e.a.y, y: (p.x - e.V0.x) * e.n.x + (p.y - e.V0.y) * e.n.y }; });
        for (var j = 1; j <= per[key]; j++) {
          var uc = e.L * (2 * j - 1) / (2 * per[key]), half = P.coreW / 2;
          var inside = [[uc - half, 0.05], [uc + half, 0.05], [uc + half, dd - 0.05], [uc - half, dd - 0.05]].every(function (q) { return pointIn(Fl, { x: q[0], y: q[1] }); });
          if (!inside) continue;
          slots[e.i].push([uc - half, uc + half]);
          addCore(pseudoBar(e.V0, e.a, e.n), uc - half, uc + half, 0, dd, 'kern', ctx); cnt++;
        }
      });
      if (!cnt) warnings.push('Geen gevelzijde lang genoeg voor een kern.');
      ctx.circ.push({ poly: band.wave, area: signedArea(band.wave), kind: 'gang' });
    }

    // woningen per gevelzijde
    E.forEach(function (e) {
      var F = band.faces[e.i]; if (!F) return;
      var Fl = F.map(function (p) { return { x: (p.x - e.V0.x) * e.a.x + (p.y - e.V0.y) * e.a.y, y: (p.x - e.V0.x) * e.n.x + (p.y - e.V0.y) * e.n.y }; });
      var fr = { o: e.V0, a: e.a, n: e.n, L: e.L }, bb = bbox(Fl), x = bb[0];
      var sl = slots[e.i].slice().sort(function (a, b) { return a[0] - b[0]; });
      sl.forEach(function (s, k) { fillSegment(clipX(Fl, x, s[0]), fr, dd, ctx, k === 0, false); x = s[1]; });
      fillSegment(clipX(Fl, x, bb[2]), fr, dd, ctx, sl.length === 0, true);
    });

    return {
      bars: [], knots: [], footprints: [outline],
      dimEdges: E.map(function (e) { return { poly: [e.V0, e.V1], a: e.a, n: e.n, L: e.L }; }),
      units: ctx.units, cores: ctx.cores, circ: ctx.circ, service: ctx.service,
      stats: makeStats(P, bvo, ctx), warnings: warnings, info: { dEff: dd, ring: !!inner }
    };
  }

  function makeCtx(P) {
    var types = P.types.filter(function (t) { return t.mix > 0; });
    if (!types.length) types = P.types.slice();
    types = types.slice().sort(function (a, b) { return a.opp - b.opp; });
    var mixSum = types.reduce(function (s, t) { return s + (t.mix > 0 ? t.mix : 1); }, 0);
    return {
      P: P, types: types, uid: 0, total: 0,
      counts: types.map(function () { return 0; }),
      share: types.map(function (t) { return (t.mix > 0 ? t.mix : 1) / mixSum; }),
      units: [], cores: [], circ: [], service: [], knots: []
    };
  }
  function makeStats(P, bvo, ctx) {
    var go = ctx.units.reduce(function (s, u) { return s + u.area; }, 0);
    var perType = {};
    P.types.forEach(function (t) { perType[t.id] = { aantal: 0, opp: 0 }; });
    ctx.units.forEach(function (u) { perType[u.type].aantal++; perType[u.type].opp += u.area; });
    var floors = Math.max(1, P.floors | 0);
    return {
      bvoLaag: bvo, goLaag: go, woningenLaag: ctx.units.length,
      kernen: ctx.cores.length,
      verkeerLaag: ctx.circ.reduce(function (s, r) { return s + r.area; }, 0) +
        ctx.cores.reduce(function (s, r) { return s + r.area; }, 0),
      bergingLaag: ctx.service.reduce(function (s, r) { return s + r.area; }, 0),
      vormfactor: bvo > 0 ? go / bvo : 0,
      gemOpp: ctx.units.length ? go / ctx.units.length : 0,
      slaapkamersLaag: ctx.units.reduce(function (s, u) { return s + u.slk; }, 0),
      perType: perType, bouwlagen: floors,
      bvo: bvo * floors, go: go * floors, woningen: ctx.units.length * floors,
      hoogte: floors * P.floorH
    };
  }

  function generate(P) {
    if (P.mode === 'contour') return generateContour(P);
    var ctx = makeCtx(P);
    var bars = buildBars(P.spine, P.depth);
    bars.forEach(function (b) { layoutBar(b, ctx); });
    bars.knots.forEach(function (k) { addKnot(k, P.depth, ctx); });

    var warnings = [];
    for (var i = 0; i < bars.length; i++) {
      for (var j = i + 2; j < bars.length; j++) {
        if (polysOverlap(bars[i].poly, bars[j].poly)) {
          warnings.push('Vleugel ' + (i + 1) + ' en ' + (j + 1) + ' overlappen elkaar.');
        }
      }
    }

    var bvo = bars.reduce(function (s, b) { return s + Math.max(0, b.L) * b.D; }, 0) +
      ctx.knots.reduce(function (s, k) { return s + k.area; }, 0);
    var stats = makeStats(P, bvo, ctx);
    return {
      bars: bars, knots: ctx.knots,
      footprints: bars.map(function (b) { return b.poly; }).concat(ctx.knots.map(function (k) { return k.poly; })),
      units: ctx.units, cores: ctx.cores, circ: ctx.circ, service: ctx.service,
      stats: stats, warnings: warnings
    };
  }

  // Voorstellen: dezelfde vorm met verschillende ontsluitingsprincipes.
  function variants(P) {
    if (P.mode === 'contour') {
      return [6.0, 7.2, 8.4, 9.6].map(function (d) {
        var Q = Object.assign({}, P, { unitDepth: d });
        return { def: { unitDepth: d, naam: 'Diepte ' + String(d.toFixed(1)).replace('.', ','), sub: 'woningdiepte tot ' + String(d.toFixed(1)).replace('.', ',') + ' m' }, params: Q, result: generate(Q) };
      });
    }
    var defs = [
      { access: 'corridor', flip: false, naam: 'Middengang', sub: 'kernen zijde A' },
      { access: 'corridor', flip: true, naam: 'Middengang', sub: 'kernen zijde B' },
      { access: 'galerij', flip: false, naam: 'Galerij', sub: 'galerij zijde A, doorzon' },
      { access: 'galerij', flip: true, naam: 'Galerij', sub: 'galerij zijde B, doorzon' },
      { access: 'portiek', flip: false, naam: 'Portiek', sub: 'entrees zijde A, 2 per portiek' },
      { access: 'portiek', flip: true, naam: 'Portiek', sub: 'entrees zijde B, 2 per portiek' },
      { access: 'binnenkern', flip: false, naam: 'Binnenkern', sub: 'inpandige kern, hal zijde A' },
      { access: 'binnenkern', flip: true, naam: 'Binnenkern', sub: 'inpandige kern, hal zijde B' }
    ];
    return defs.map(function (d) {
      var Q = Object.assign({}, P, { access: d.access, flip: d.flip });
      return { def: d, params: Q, result: generate(Q) };
    });
  }

  var api = {
    defaults: defaults, generate: generate, variants: variants, validSpine: validSpine,
    PRESETS: PRESETS, CONTOURS: CONTOURS, DEFAULT_TYPES: DEFAULT_TYPES
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Stramien = api;
})(typeof window !== 'undefined' ? window : this);
