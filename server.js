#!/usr/bin/env node
/*
 * ARCHIKON WK-POULE 2026
 * Eén bestand, geen dependencies. Starten met:  node server.js
 * Data wordt bewaard in data/data.json
 */
'use strict';

const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const PORT = process.env.PORT || 3000;
const DATA_DIR = process.env.DATA_DIR || path.join(__dirname, 'data');
const DATA_FILE = path.join(DATA_DIR, 'data.json');
const SEED_FILE = process.env.SEED_FILE || path.join(__dirname, 'data', 'matches-seed.json');
const PUBLIC_DIR = path.join(__dirname, 'public');
const ADMIN_CODE = process.env.ADMIN_CODE || 'DOORDACHT2026';

/* ---------- Puntentelling ---------- */
const PUNTEN = {
  exact: 10,      // juiste uitslag
  toto: 5,        // juiste winnaar/gelijkspel, verkeerde score
  winnaar: 25,    // wereldkampioen goed
  topscorer: 15,  // topscorer goed
};

/* ---------- Vertaling teamnamen ---------- */
const TEAM_NL = {
  'Algeria': 'Algerije', 'Argentina': 'Argentinië', 'Australia': 'Australië',
  'Austria': 'Oostenrijk', 'Belgium': 'België', 'Bosnia and Herzegovina': 'Bosnië en Herzegovina',
  'Brazil': 'Brazilië', 'Cabo Verde': 'Kaapverdië', 'Canada': 'Canada',
  'Colombia': 'Colombia', 'Congo DR': 'DR Congo', 'Croatia': 'Kroatië',
  'Curaçao': 'Curaçao', 'Czechia': 'Tsjechië', "Côte d'Ivoire": 'Ivoorkust',
  'Ecuador': 'Ecuador', 'Egypt': 'Egypte', 'England': 'Engeland',
  'France': 'Frankrijk', 'Germany': 'Duitsland', 'Ghana': 'Ghana',
  'Haiti': 'Haïti', 'IR Iran': 'Iran', 'Iraq': 'Irak', 'Japan': 'Japan',
  'Jordan': 'Jordanië', 'Korea Republic': 'Zuid-Korea', 'Mexico': 'Mexico',
  'Morocco': 'Marokko', 'Netherlands': 'Nederland', 'New Zealand': 'Nieuw-Zeeland',
  'Norway': 'Noorwegen', 'Panama': 'Panama', 'Paraguay': 'Paraguay',
  'Portugal': 'Portugal', 'Qatar': 'Qatar', 'Saudi Arabia': 'Saoedi-Arabië',
  'Scotland': 'Schotland', 'Senegal': 'Senegal', 'South Africa': 'Zuid-Afrika',
  'Spain': 'Spanje', 'Sweden': 'Zweden', 'Switzerland': 'Zwitserland',
  'Tunisia': 'Tunesië', 'Türkiye': 'Turkije', 'USA': 'Verenigde Staten',
  'Uruguay': 'Uruguay', 'Uzbekistan': 'Oezbekistan',
};

function vertaalTeam(naam) {
  if (naam in TEAM_NL) return TEAM_NL[naam];
  let m;
  if ((m = naam.match(/^1([A-L])$/))) return `Winnaar groep ${m[1]}`;
  if ((m = naam.match(/^2([A-L])$/))) return `Nr. 2 groep ${m[1]}`;
  if ((m = naam.match(/^3([A-L]+)$/))) return `Nr. 3 groep ${m[1].split('').join('/')}`;
  if (naam === 'To be announced') return 'Nog onbekend';
  return naam;
}

function isPlaceholder(naam) {
  return !(naam in TEAM_NL);
}

function rondeNaam(m) {
  if (m.Group) return `Groep ${m.Group.replace('Group ', '')}`;
  if (m.RoundNumber === 4) return 'Zestiende finales';
  if (m.RoundNumber === 5) return 'Achtste finales';
  if (m.RoundNumber === 6) return 'Kwartfinales';
  if (m.RoundNumber === 7) return 'Halve finales';
  if (m.MatchNumber === 103) return 'Troostfinale';
  return 'Finale';
}

/* ---------- Database (JSON-bestand) ---------- */
let db;

function seedMatches() {
  const seed = JSON.parse(fs.readFileSync(SEED_FILE, 'utf8'));
  return seed
    .sort((a, b) => a.MatchNumber - b.MatchNumber)
    .map((m) => ({
      id: m.MatchNumber,
      ronde: rondeNaam(m),
      groep: m.Group ? m.Group.replace('Group ', '') : null,
      datum: m.DateUtc.replace(' ', 'T'),
      stadion: m.Location,
      thuis: vertaalTeam(m.HomeTeam),
      uit: vertaalTeam(m.AwayTeam),
      teamsBekend: !isPlaceholder(m.HomeTeam) && !isPlaceholder(m.AwayTeam),
      uitslag:
        m.HomeTeamScore != null && m.AwayTeamScore != null
          ? { thuis: m.HomeTeamScore, uit: m.AwayTeamScore }
          : null,
    }));
}

function loadDb() {
  if (fs.existsSync(DATA_FILE)) {
    db = JSON.parse(fs.readFileSync(DATA_FILE, 'utf8'));
    return;
  }
  db = {
    settings: {
      bonusDeadline: '2026-06-15T22:00:00Z', // bonusvragen invullen kan t/m deze datum
      bonusAntwoorden: { winnaar: null, topscorer: null },
    },
    users: [],
    sessions: {},
    matches: seedMatches(),
    voorspellingen: {}, // userId -> { matchId -> {thuis, uit} }
    bonus: {},          // userId -> { winnaar, topscorer }
  };
  saveDb();
}

function saveDb() {
  fs.mkdirSync(DATA_DIR, { recursive: true });
  const tmp = DATA_FILE + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(db, null, 1));
  fs.renameSync(tmp, DATA_FILE);
}

/* ---------- Auth helpers ---------- */
function hashWachtwoord(ww, salt) {
  return crypto.scryptSync(ww, salt, 32).toString('hex');
}

function getUser(req) {
  const cookies = Object.fromEntries(
    (req.headers.cookie || '').split(';').map((c) => {
      const i = c.indexOf('=');
      return [c.slice(0, i).trim(), c.slice(i + 1).trim()];
    })
  );
  const token = cookies.sessie;
  if (!token || !db.sessions[token]) return null;
  return db.users.find((u) => u.id === db.sessions[token]) || null;
}

/* ---------- Punten berekenen ---------- */
function puntenVoorMatch(voorspelling, uitslag) {
  if (!voorspelling || !uitslag) return 0;
  if (voorspelling.thuis === uitslag.thuis && voorspelling.uit === uitslag.uit) return PUNTEN.exact;
  const teken = (a, b) => Math.sign(a - b);
  if (teken(voorspelling.thuis, voorspelling.uit) === teken(uitslag.thuis, uitslag.uit)) return PUNTEN.toto;
  return 0;
}

function normaliseer(s) {
  return (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]/g, '');
}

function bonusPunten(userId) {
  const antwoorden = db.settings.bonusAntwoorden;
  const inzet = db.bonus[userId];
  if (!inzet) return { winnaar: 0, topscorer: 0 };
  return {
    winnaar: antwoorden.winnaar && inzet.winnaar === antwoorden.winnaar ? PUNTEN.winnaar : 0,
    topscorer:
      antwoorden.topscorer && normaliseer(inzet.topscorer) === normaliseer(antwoorden.topscorer)
        ? PUNTEN.topscorer
        : 0,
  };
}

function ranglijst() {
  return db.users
    .map((u) => {
      let punten = 0, exact = 0, toto = 0;
      const mijn = db.voorspellingen[u.id] || {};
      for (const m of db.matches) {
        const p = puntenVoorMatch(mijn[m.id], m.uitslag);
        punten += p;
        if (p === PUNTEN.exact) exact++;
        if (p === PUNTEN.toto) toto++;
      }
      const b = bonusPunten(u.id);
      const aantalVoorspeld = Object.keys(mijn).length;
      return {
        naam: u.naam,
        userId: u.id,
        exact,
        toto,
        bonus: b.winnaar + b.topscorer,
        aantalVoorspeld,
        totaal: punten + b.winnaar + b.topscorer,
      };
    })
    .sort((a, b) => b.totaal - a.totaal || b.exact - a.exact || a.naam.localeCompare(b.naam));
}

/* ---------- API ---------- */
function api(req, res, url, body) {
  const user = getUser(req);
  const send = (code, obj) => {
    res.writeHead(code, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify(obj));
  };
  const nu = Date.now();
  const route = `${req.method} ${url.pathname}`;

  /* ----- registreren ----- */
  if (route === 'POST /api/registreer') {
    const naam = String(body.naam || '').trim();
    const ww = String(body.wachtwoord || '');
    if (naam.length < 2 || naam.length > 30) return send(400, { fout: 'Naam moet 2 t/m 30 tekens zijn.' });
    if (ww.length < 4) return send(400, { fout: 'Wachtwoord moet minimaal 4 tekens zijn.' });
    if (db.users.some((u) => u.naam.toLowerCase() === naam.toLowerCase()))
      return send(400, { fout: 'Deze naam is al in gebruik.' });
    const salt = crypto.randomBytes(16).toString('hex');
    const u = {
      id: crypto.randomUUID(),
      naam,
      salt,
      hash: hashWachtwoord(ww, salt),
      isAdmin: String(body.beheerderscode || '') === ADMIN_CODE,
      aangemaakt: new Date().toISOString(),
    };
    db.users.push(u);
    const token = crypto.randomBytes(24).toString('hex');
    db.sessions[token] = u.id;
    saveDb();
    res.setHeader('Set-Cookie', `sessie=${token}; HttpOnly; SameSite=Lax; Path=/; Max-Age=31536000`);
    return send(200, { ok: true });
  }

  /* ----- inloggen ----- */
  if (route === 'POST /api/login') {
    const naam = String(body.naam || '').trim();
    const u = db.users.find((x) => x.naam.toLowerCase() === naam.toLowerCase());
    if (!u || hashWachtwoord(String(body.wachtwoord || ''), u.salt) !== u.hash)
      return send(401, { fout: 'Onjuiste naam of wachtwoord.' });
    const token = crypto.randomBytes(24).toString('hex');
    db.sessions[token] = u.id;
    saveDb();
    res.setHeader('Set-Cookie', `sessie=${token}; HttpOnly; SameSite=Lax; Path=/; Max-Age=31536000`);
    return send(200, { ok: true });
  }

  if (route === 'POST /api/logout') {
    const cookies = req.headers.cookie || '';
    const m = cookies.match(/sessie=([a-f0-9]+)/);
    if (m) delete db.sessions[m[1]];
    saveDb();
    res.setHeader('Set-Cookie', 'sessie=; Path=/; Max-Age=0');
    return send(200, { ok: true });
  }

  /* ----- alles voor de app in één call ----- */
  if (route === 'GET /api/state') {
    if (!user) return send(200, { ingelogd: false });
    const bonusDeadline = new Date(db.settings.bonusDeadline).getTime();
    const bonusGesloten = nu >= bonusDeadline;
    const matches = db.matches.map((m) => {
      const gesloten = nu >= new Date(m.datum).getTime();
      const mijn = (db.voorspellingen[user.id] || {})[m.id] || null;
      const out = {
        ...m,
        gesloten,
        mijnVoorspelling: mijn,
        punten: m.uitslag ? puntenVoorMatch(mijn, m.uitslag) : null,
      };
      if (gesloten) {
        out.alleVoorspellingen = db.users
          .map((u2) => {
            const v = (db.voorspellingen[u2.id] || {})[m.id];
            return v ? { naam: u2.naam, thuis: v.thuis, uit: v.uit, punten: m.uitslag ? puntenVoorMatch(v, m.uitslag) : null } : null;
          })
          .filter(Boolean);
      }
      return out;
    });
    return send(200, {
      ingelogd: true,
      ik: { naam: user.naam, isAdmin: !!user.isAdmin },
      punten: PUNTEN,
      teams: Object.values(TEAM_NL).sort((a, b) => a.localeCompare(b, 'nl')),
      matches,
      ranglijst: ranglijst(),
      bonus: {
        deadline: db.settings.bonusDeadline,
        gesloten: bonusGesloten,
        mijn: db.bonus[user.id] || null,
        antwoorden: db.settings.bonusAntwoorden,
        alle: bonusGesloten
          ? db.users.map((u2) => ({ naam: u2.naam, ...(db.bonus[u2.id] || { winnaar: null, topscorer: null }) }))
          : null,
      },
    });
  }

  if (!user) return send(401, { fout: 'Niet ingelogd.' });

  /* ----- voorspelling opslaan ----- */
  if (route === 'POST /api/voorspelling') {
    const m = db.matches.find((x) => x.id === Number(body.matchId));
    if (!m) return send(404, { fout: 'Wedstrijd niet gevonden.' });
    if (nu >= new Date(m.datum).getTime()) return send(400, { fout: 'Deze wedstrijd is al begonnen.' });
    if (!m.teamsBekend) return send(400, { fout: 'De teams zijn nog niet bekend.' });
    const t = Number(body.thuis), u2 = Number(body.uit);
    if (!Number.isInteger(t) || !Number.isInteger(u2) || t < 0 || u2 < 0 || t > 99 || u2 > 99)
      return send(400, { fout: 'Vul een geldige uitslag in (0–99).' });
    db.voorspellingen[user.id] = db.voorspellingen[user.id] || {};
    db.voorspellingen[user.id][m.id] = { thuis: t, uit: u2 };
    saveDb();
    return send(200, { ok: true });
  }

  /* ----- bonusvragen ----- */
  if (route === 'POST /api/bonus') {
    if (nu >= new Date(db.settings.bonusDeadline).getTime())
      return send(400, { fout: 'De deadline voor de bonusvragen is verstreken.' });
    const winnaar = String(body.winnaar || '').trim();
    const topscorer = String(body.topscorer || '').trim().slice(0, 60);
    if (winnaar && !Object.values(TEAM_NL).includes(winnaar)) return send(400, { fout: 'Onbekend team.' });
    db.bonus[user.id] = { winnaar: winnaar || null, topscorer: topscorer || null };
    saveDb();
    return send(200, { ok: true });
  }

  /* ----- beheer ----- */
  if (url.pathname.startsWith('/api/beheer/')) {
    if (!user.isAdmin) return send(403, { fout: 'Alleen voor de beheerder.' });

    if (route === 'POST /api/beheer/uitslag') {
      const m = db.matches.find((x) => x.id === Number(body.matchId));
      if (!m) return send(404, { fout: 'Wedstrijd niet gevonden.' });
      if (body.thuis === null || body.thuis === '' || body.uit === null || body.uit === '') {
        m.uitslag = null;
      } else {
        const t = Number(body.thuis), u2 = Number(body.uit);
        if (!Number.isInteger(t) || !Number.isInteger(u2) || t < 0 || u2 < 0)
          return send(400, { fout: 'Ongeldige uitslag.' });
        m.uitslag = { thuis: t, uit: u2 };
      }
      saveDb();
      return send(200, { ok: true });
    }

    if (route === 'POST /api/beheer/teams') {
      const m = db.matches.find((x) => x.id === Number(body.matchId));
      if (!m) return send(404, { fout: 'Wedstrijd niet gevonden.' });
      m.thuis = String(body.thuis || m.thuis).trim();
      m.uit = String(body.uit || m.uit).trim();
      m.teamsBekend = Object.values(TEAM_NL).includes(m.thuis) && Object.values(TEAM_NL).includes(m.uit);
      saveDb();
      return send(200, { ok: true });
    }

    if (route === 'POST /api/beheer/bonus-antwoorden') {
      db.settings.bonusAntwoorden = {
        winnaar: String(body.winnaar || '').trim() || null,
        topscorer: String(body.topscorer || '').trim() || null,
      };
      saveDb();
      return send(200, { ok: true });
    }

    if (route === 'POST /api/beheer/deadline') {
      const d = new Date(String(body.bonusDeadline || ''));
      if (isNaN(d)) return send(400, { fout: 'Ongeldige datum.' });
      db.settings.bonusDeadline = d.toISOString();
      saveDb();
      return send(200, { ok: true });
    }
  }

  return send(404, { fout: 'Onbekende route.' });
}

/* ---------- Statische bestanden ---------- */
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.ico': 'image/x-icon',
};

function statisch(res, urlPath) {
  let p = urlPath === '/' ? '/index.html' : urlPath;
  const file = path.join(PUBLIC_DIR, path.normalize(p));
  if (!file.startsWith(PUBLIC_DIR) || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
    res.writeHead(404, { 'Content-Type': 'text/plain' });
    return res.end('Niet gevonden');
  }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
  res.end(fs.readFileSync(file));
}

/* ---------- Server ---------- */
loadDb();

http
  .createServer((req, res) => {
    const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
    if (url.pathname.startsWith('/api/')) {
      if (req.method === 'POST') {
        let raw = '';
        req.on('data', (c) => { raw += c; if (raw.length > 1e5) req.destroy(); });
        req.on('end', () => {
          let body = {};
          try { body = JSON.parse(raw || '{}'); } catch {}
          try { api(req, res, url, body); } catch (e) {
            console.error(e);
            res.writeHead(500, { 'Content-Type': 'application/json' });
            res.end(JSON.stringify({ fout: 'Serverfout.' }));
          }
        });
      } else {
        try { api(req, res, url, {}); } catch (e) {
          console.error(e);
          res.writeHead(500, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ fout: 'Serverfout.' }));
        }
      }
      return;
    }
    statisch(res, url.pathname);
  })
  .listen(PORT, () => {
    console.log(`ARCHIKON WK-POULE 2026 draait op http://localhost:${PORT}`);
    console.log(`Beheerderscode voor registratie: ${ADMIN_CODE}`);
  });
