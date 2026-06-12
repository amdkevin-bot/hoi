/* ARCHIKON WK-POULE 2026 — frontend */
'use strict';

let state = null;
let actieveTab = 'wedstrijden';
const openAnderen = new Set(); // matchIds waarvan de inzendingen open staan

const $ = (sel) => document.querySelector(sel);

/* element-helper (veilig: alles via textContent, geen innerHTML met data) */
function h(tag, attrs = {}, ...kinderen) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') el.className = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'value') el.value = v;
    else el.setAttribute(k, v);
  }
  for (const kind of kinderen.flat()) {
    if (kind == null) continue;
    el.append(kind.nodeType ? kind : document.createTextNode(kind));
  }
  return el;
}

async function api(pad, body) {
  const res = await fetch(pad, {
    method: body !== undefined ? 'POST' : 'GET',
    headers: { 'Content-Type': 'application/json' },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.fout || 'Er ging iets mis.');
  return data;
}

const fmtDatum = new Intl.DateTimeFormat('nl-NL', {
  weekday: 'short', day: 'numeric', month: 'short',
  hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Amsterdam',
});
const datumNL = (iso) => fmtDatum.format(new Date(iso)).replace(/\./g, '');

/* ---------- laden & navigatie ---------- */
async function laad() {
  state = await api('/api/state');
  render();
}

function render() {
  const main = $('#main');
  main.replaceChildren();

  if (!state.ingelogd) {
    $('#tabs').classList.add('hidden');
    $('#wie').classList.add('hidden');
    $('#uitloggen').classList.add('hidden');
    main.append(renderAuth());
    return;
  }

  $('#tabs').classList.remove('hidden');
  $('#wie').classList.remove('hidden');
  $('#wie').textContent = state.ik.naam;
  $('#uitloggen').classList.remove('hidden');
  $('#tab-beheer').classList.toggle('hidden', !state.ik.isAdmin);

  document.querySelectorAll('.tab').forEach((t) =>
    t.classList.toggle('actief', t.dataset.tab === actieveTab)
  );

  const views = {
    wedstrijden: renderWedstrijden,
    ranglijst: renderRanglijst,
    bonus: renderBonus,
    regels: renderRegels,
    beheer: renderBeheer,
  };
  main.append(views[actieveTab]());
}

/* ---------- inloggen / registreren ---------- */
function renderAuth() {
  let modus = 'login';
  const kaart = h('div', { class: 'auth-kaart' });

  function teken() {
    kaart.replaceChildren();
    kaart.append(h('div', {},
      h('h1', {}, 'WK-Poule 2026'),
      h('p', { class: 'sub' }, modus === 'login' ? '/ Inloggen' : '/ Meedoen'),
      h('label', { for: 'f-naam' }, 'Naam'),
      h('input', { id: 'f-naam', autocomplete: 'username', placeholder: 'Bijv. Kevin' }),
      h('label', { for: 'f-ww' }, 'Wachtwoord'),
      h('input', { id: 'f-ww', type: 'password', autocomplete: modus === 'login' ? 'current-password' : 'new-password' }),
      modus === 'registreer'
        ? [
            h('label', { for: 'f-code' }, 'Beheerderscode (optioneel)'),
            h('input', { id: 'f-code', placeholder: 'Alleen voor de organisator' }),
            h('div', { class: 'veld-hint' }, 'Laat leeg als je gewoon meespeelt.'),
          ]
        : null,
      h('button', { class: 'knop', onclick: verstuur }, modus === 'login' ? 'Inloggen' : 'Account aanmaken'),
      h('div', { class: 'fout', id: 'f-fout' }),
      h('div', { class: 'auth-wissel' },
        modus === 'login' ? 'Nog geen account? ' : 'Al een account? ',
        h('a', { onclick: () => { modus = modus === 'login' ? 'registreer' : 'login'; teken(); } },
          modus === 'login' ? 'Doe mee' : 'Log in')
      )
    ));
    kaart.querySelectorAll('input').forEach((i) =>
      i.addEventListener('keydown', (e) => e.key === 'Enter' && verstuur())
    );
  }

  async function verstuur() {
    const body = {
      naam: $('#f-naam').value,
      wachtwoord: $('#f-ww').value,
    };
    if (modus === 'registreer') body.beheerderscode = $('#f-code').value;
    try {
      await api(modus === 'login' ? '/api/login' : '/api/registreer', body);
      await laad();
    } catch (e) {
      $('#f-fout').textContent = e.message;
    }
  }

  teken();
  return kaart;
}

/* ---------- wedstrijden ---------- */
function renderWedstrijden() {
  const frag = h('div');

  // groepeer op ronde, in volgorde van wedstrijd-id
  const rondes = new Map();
  for (const m of state.matches) {
    if (!rondes.has(m.ronde)) rondes.set(m.ronde, []);
    rondes.get(m.ronde).push(m);
  }

  frag.append(h('p', { class: 'sub' }, '/ Voorspel de uitslag na 90 minuten — invullen kan tot de aftrap'));

  for (const [ronde, matches] of rondes) {
    const blok = h('div', { class: 'fase-blok' }, h('h2', {}, ronde));
    matches.sort((a, b) => new Date(a.datum) - new Date(b.datum));
    for (const m of matches) blok.append(renderMatch(m));
    frag.append(blok);
  }
  return frag;
}

function renderMatch(m) {
  const rij = h('div', { class: 'match' });
  rij.append(
    h('div', { class: 'match-meta' },
      h('div', { class: 'tijd' }, datumNL(m.datum)),
      h('div', {}, m.stadion)
    ),
    h('div', { class: `team thuis${m.teamsBekend ? '' : ' onbekend'}` }, m.thuis)
  );

  if (!m.gesloten && m.teamsBekend) {
    // nog open: invulvelden
    const status = h('div', { class: 'match-status' },
      m.mijnVoorspelling ? h('span', { class: 'ok' }, 'Opgeslagen') : h('span', { class: 'uitslag-label' }, 'Nog niet voorspeld')
    );
    const inThuis = h('input', { type: 'number', min: 0, max: 99, inputmode: 'numeric',
      value: m.mijnVoorspelling ? m.mijnVoorspelling.thuis : '' });
    const inUit = h('input', { type: 'number', min: 0, max: 99, inputmode: 'numeric',
      value: m.mijnVoorspelling ? m.mijnVoorspelling.uit : '' });
    const bewaar = async () => {
      if (inThuis.value === '' || inUit.value === '') return;
      try {
        await api('/api/voorspelling', { matchId: m.id, thuis: Number(inThuis.value), uit: Number(inUit.value) });
        status.replaceChildren(h('span', { class: 'ok' }, 'Opgeslagen ✓'));
      } catch (e) {
        status.replaceChildren(h('span', { class: 'fout' }, e.message));
      }
    };
    inThuis.addEventListener('change', bewaar);
    inUit.addEventListener('change', bewaar);
    rij.append(
      h('div', { class: 'score-mid' }, inThuis, h('span', { class: 'streep' }, '–'), inUit),
      h('div', { class: 'team' }, m.uit),
      status
    );
  } else if (!m.teamsBekend) {
    rij.append(
      h('div', { class: 'score-mid' }, h('span', { class: 'streep' }, '–')),
      h('div', { class: 'team onbekend' }, m.uit),
      h('div', { class: 'match-status uitslag-label' }, 'Teams nog niet bekend')
    );
  } else {
    // gesloten
    const mijn = m.mijnVoorspelling;
    rij.append(
      h('div', { class: 'score-mid' },
        h('span', { class: 'score-vast' }, m.uitslag ? m.uitslag.thuis : '·'),
        h('span', { class: 'streep' }, '–'),
        h('span', { class: 'score-vast' }, m.uitslag ? m.uitslag.uit : '·')
      ),
      h('div', { class: 'team' }, m.uit)
    );
    const status = h('div', { class: 'match-status' });
    if (mijn) status.append(h('div', { class: 'uitslag-label' }, `Jouw inzet: ${mijn.thuis}–${mijn.uit}`));
    else status.append(h('div', { class: 'uitslag-label' }, 'Niet voorspeld'));
    if (m.uitslag && mijn) {
      status.append(h('div', { class: `pt${m.punten ? '' : ' nul'}` }, `${m.punten} ptn`));
    }
    if (m.alleVoorspellingen && m.alleVoorspellingen.length) {
      status.append(h('button', { class: 'toon-anderen', onclick: () => {
        openAnderen.has(m.id) ? openAnderen.delete(m.id) : openAnderen.add(m.id);
        render();
      } }, openAnderen.has(m.id) ? 'Verberg inzendingen' : `Bekijk inzendingen (${m.alleVoorspellingen.length})`));
    }
    rij.append(status);
    if (openAnderen.has(m.id) && m.alleVoorspellingen) {
      const lijst = h('div', { class: 'anderen' });
      for (const v of m.alleVoorspellingen) {
        lijst.append(h('div', {},
          h('span', {}, v.naam),
          h('span', {}, `${v.thuis}–${v.uit}`, v.punten != null ? h('span', { class: 'pt' }, `  +${v.punten}`) : '')
        ));
      }
      rij.append(lijst);
    }
  }
  return rij;
}

/* ---------- ranglijst ---------- */
function renderRanglijst() {
  const frag = h('div');
  frag.append(h('h2', {}, 'Ranglijst'));
  const tbl = h('table', {},
    h('thead', {}, h('tr', {},
      h('th', {}, '#'), h('th', {}, 'Naam'),
      h('th', { class: 'num' }, 'Voorspeld'),
      h('th', { class: 'num' }, 'Exact'),
      h('th', { class: 'num' }, 'Toto'),
      h('th', { class: 'num' }, 'Bonus'),
      h('th', { class: 'num' }, 'Totaal')
    ))
  );
  const body = h('tbody');
  state.ranglijst.forEach((r, i) => {
    body.append(h('tr', { class: r.naam === state.ik.naam ? 'ik' : '' },
      h('td', { class: 'pos' }, `${i + 1}.`),
      h('td', {}, r.naam),
      h('td', { class: 'num' }, `${r.aantalVoorspeld}`),
      h('td', { class: 'num' }, `${r.exact}`),
      h('td', { class: 'num' }, `${r.toto}`),
      h('td', { class: 'num' }, `${r.bonus}`),
      h('td', { class: 'num' }, h('strong', {}, `${r.totaal}`))
    ));
  });
  tbl.append(body);
  frag.append(tbl);
  if (!state.ranglijst.length) frag.append(h('p', {}, 'Nog geen deelnemers.'));
  frag.append(h('div', { class: 'citaat' }, '"Aangenaam doordacht voorspellen."'));
  return frag;
}

/* ---------- bonusvragen ---------- */
function renderBonus() {
  const frag = h('div');
  const b = state.bonus;
  frag.append(h('h2', {}, 'Bonusvragen'));
  frag.append(h('div', { class: 'deadline-balk' },
    b.gesloten
      ? 'De inzendtermijn is gesloten'
      : `Invullen kan t/m ${datumNL(b.deadline)} uur`
  ));

  if (!b.gesloten) {
    const paneel = h('div', { class: 'paneel' });
    const selWin = h('select', { id: 'b-winnaar' },
      h('option', { value: '' }, '— kies een land —'),
      state.teams.map((t) => {
        const o = h('option', { value: t }, t);
        if (b.mijn && b.mijn.winnaar === t) o.selected = true;
        return o;
      })
    );
    const inTop = h('input', { id: 'b-topscorer', placeholder: 'Bijv. Memphis Depay', value: b.mijn?.topscorer || '' });
    const melding = h('div', { class: 'fout' });
    paneel.append(
      h('label', {}, `Wie wordt wereldkampioen? (${state.punten.winnaar} punten)`),
      selWin,
      h('label', {}, `Wie wordt topscorer van het WK? (${state.punten.topscorer} punten)`),
      inTop,
      h('div', {}, h('button', { class: 'knop', style: 'margin-top:20px', onclick: async () => {
        try {
          await api('/api/bonus', { winnaar: selWin.value, topscorer: inTop.value });
          melding.className = 'ok'; melding.textContent = 'Opgeslagen ✓';
        } catch (e) { melding.className = 'fout'; melding.textContent = e.message; }
      } }, 'Opslaan')),
      melding
    );
    frag.append(paneel);
  } else {
    const ant = b.antwoorden;
    if (ant.winnaar || ant.topscorer) {
      frag.append(h('p', {}, h('strong', {}, 'Juiste antwoorden: '),
        `wereldkampioen ${ant.winnaar || 'nog niet bekend'}, topscorer ${ant.topscorer || 'nog niet bekend'}.`));
    }
    const tbl = h('table', {},
      h('thead', {}, h('tr', {}, h('th', {}, 'Naam'), h('th', {}, 'Wereldkampioen'), h('th', {}, 'Topscorer'))));
    const body = h('tbody');
    for (const r of b.alle || []) {
      body.append(h('tr', { class: r.naam === state.ik.naam ? 'ik' : '' },
        h('td', {}, r.naam), h('td', {}, r.winnaar || '—'), h('td', {}, r.topscorer || '—')));
    }
    tbl.append(body);
    frag.append(tbl);
  }
  return frag;
}

/* ---------- spelregels ---------- */
function renderRegels() {
  const p = state.punten;
  return h('div', {},
    h('h2', {}, 'Spelregels'),
    h('ul', { class: 'regels' },
      h('li', {}, 'Voorspel per wedstrijd de uitslag na 90 minuten (plus blessuretijd, dus zonder verlenging en penalty’s).'),
      h('li', {}, 'Voorspellen kan tot de aftrap van de wedstrijd. Daarna staat je inzet vast en kan iedereen elkaars inzendingen zien.'),
      h('li', {}, h('span', { class: 'pt' }, `${p.exact} punten`), ' voor de exact juiste uitslag.'),
      h('li', {}, h('span', { class: 'pt' }, `${p.toto} punten`), ' voor de juiste toto (winst, verlies of gelijkspel) met een andere score.'),
      h('li', {}, h('span', { class: 'pt' }, `${p.winnaar} punten`), ' als je de wereldkampioen goed hebt voorspeld.'),
      h('li', {}, h('span', { class: 'pt' }, `${p.topscorer} punten`), ' als je de topscorer van het toernooi goed hebt voorspeld.'),
      h('li', {}, 'De wedstrijden van de knock-outfase kun je invullen zodra de teams bekend zijn.'),
      h('li', {}, 'Bij een gelijke stand beslist het aantal exact voorspelde uitslagen.')
    ),
    h('div', { class: 'citaat' }, '"Eén goed doordachte voorspelling is meer waard dan tien gokjes."')
  );
}

/* ---------- beheer ---------- */
function renderBeheer() {
  const frag = h('div');
  frag.append(h('h2', {}, 'Beheer'));
  frag.append(h('p', { class: 'sub' }, '/ Alleen zichtbaar voor de beheerder'));

  /* uitslagen invoeren */
  frag.append(h('h3', {}, 'Uitslagen invoeren'));
  const begonnen = state.matches.filter((m) => m.gesloten);
  if (!begonnen.length) frag.append(h('p', {}, 'Nog geen gespeelde wedstrijden.'));
  for (const m of begonnen.sort((a, b) => new Date(b.datum) - new Date(a.datum))) {
    const inT = h('input', { type: 'number', min: 0, value: m.uitslag ? m.uitslag.thuis : '' });
    const inU = h('input', { type: 'number', min: 0, value: m.uitslag ? m.uitslag.uit : '' });
    const status = h('span', { class: 'ok' });
    frag.append(h('div', { class: 'beheer-rij' },
      h('span', { class: 'mnr' }, `#${m.id}`),
      h('span', { class: 'beheer-naam' }, `${m.thuis} – ${m.uit}`, h('span', { class: 'vs' }, ` (${m.ronde})`)),
      inT, h('span', { class: 'vs' }, '–'), inU,
      h('button', { class: 'knop knop-klein', onclick: async () => {
        try {
          await api('/api/beheer/uitslag', { matchId: m.id, thuis: inT.value, uit: inU.value });
          status.textContent = '✓'; await laad();
        } catch (e) { status.className = 'fout'; status.textContent = e.message; }
      } }, 'Opslaan'),
      status
    ));
  }

  /* knock-out teams invullen */
  frag.append(h('h3', {}, 'Knock-out: teams invullen'));
  frag.append(h('p', { class: 'veld-hint' }, 'Gebruik exact de Nederlandse landnamen (bijv. "Nederland", "Verenigde Staten"); dan opent de wedstrijd automatisch voor voorspellingen.'));
  for (const m of state.matches.filter((x) => !x.groep)) {
    const inT = h('input', { type: 'text', value: m.thuis });
    const inU = h('input', { type: 'text', value: m.uit });
    const status = h('span', { class: 'ok' });
    frag.append(h('div', { class: 'beheer-rij' },
      h('span', { class: 'mnr' }, `#${m.id}`),
      h('span', { class: 'vs' }, `${m.ronde} · ${datumNL(m.datum)}`),
      inT, h('span', { class: 'vs' }, '–'), inU,
      h('button', { class: 'knop knop-klein', onclick: async () => {
        try {
          await api('/api/beheer/teams', { matchId: m.id, thuis: inT.value, uit: inU.value });
          status.textContent = '✓'; await laad();
        } catch (e) { status.className = 'fout'; status.textContent = e.message; }
      } }, 'Opslaan'),
      status
    ));
  }

  /* bonus-antwoorden */
  frag.append(h('h3', {}, 'Bonusvragen: juiste antwoorden'));
  const selWin = h('select', {},
    h('option', { value: '' }, '— nog niet bekend —'),
    state.teams.map((t) => {
      const o = h('option', { value: t }, t);
      if (state.bonus.antwoorden.winnaar === t) o.selected = true;
      return o;
    })
  );
  const inTop = h('input', { type: 'text', value: state.bonus.antwoorden.topscorer || '', placeholder: 'Topscorer' });
  const bStatus = h('span', { class: 'ok' });
  frag.append(h('div', { class: 'beheer-rij' },
    selWin, inTop,
    h('button', { class: 'knop knop-klein', onclick: async () => {
      try {
        await api('/api/beheer/bonus-antwoorden', { winnaar: selWin.value, topscorer: inTop.value });
        bStatus.textContent = '✓'; await laad();
      } catch (e) { bStatus.className = 'fout'; bStatus.textContent = e.message; }
    } }, 'Opslaan'),
    bStatus
  ));

  /* deadline bonusvragen */
  frag.append(h('h3', {}, 'Deadline bonusvragen'));
  const dl = new Date(state.bonus.deadline);
  const lokaal = new Date(dl.getTime() - dl.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const inDl = h('input', { type: 'datetime-local', value: lokaal });
  const dStatus = h('span', { class: 'ok' });
  frag.append(h('div', { class: 'beheer-rij' },
    inDl,
    h('button', { class: 'knop knop-klein', onclick: async () => {
      try {
        await api('/api/beheer/deadline', { bonusDeadline: new Date(inDl.value).toISOString() });
        dStatus.textContent = '✓'; await laad();
      } catch (e) { dStatus.className = 'fout'; dStatus.textContent = e.message; }
    } }, 'Opslaan'),
    dStatus
  ));

  return frag;
}

/* ---------- events ---------- */
document.querySelectorAll('.tab').forEach((t) =>
  t.addEventListener('click', () => { actieveTab = t.dataset.tab; render(); })
);
$('#uitloggen').addEventListener('click', async () => {
  await api('/api/logout', {});
  actieveTab = 'wedstrijden';
  await laad();
});

laad().catch((e) => {
  $('#main').replaceChildren(h('p', { class: 'fout' }, e.message));
});
