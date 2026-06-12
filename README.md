# ARCHIKON WK-POULE 2026

Een WK-poule voor het kantoor, in de Archikon-huisstijl. Collega's voorspellen
de uitslagen van alle WK-wedstrijden, de wereldkampioen en de topscorer, en
strijden om de eerste plek op de ranglijst.

## Starten

Er zijn geen dependencies nodig, alleen Node.js (18 of nieuwer):

```bash
node server.js
```

De site draait dan op [http://localhost:3000](http://localhost:3000).
Met `PORT=8080 node server.js` kies je een andere poort. Voor de kantoorserver:
zie hieronder.

## De poule online zetten via Render (makkelijkste optie)

Hiermee krijgt de poule een publiek adres met https, bereikbaar voor iedereen —
ook thuis en op de telefoon. Geen server of Docker-kennis nodig; de
configuratie staat al klaar in `render.yaml`.

1. Ga naar [render.com](https://render.com) en maak een account
   (makkelijkst: *Sign in with GitHub*).
2. Klik op **New +** → **Blueprint** en kies deze repository.
3. Render leest `render.yaml` en vraagt om één waarde: vul bij **ADMIN_CODE**
   een zelfbedachte geheime code in (die gebruik jij straks om je als
   beheerder te registreren).
4. Klik **Apply**. Na een paar minuten draait de poule op
   `https://archikon-wk-poule.onrender.com` (de precieze link staat in het
   Render-dashboard).
5. Deel de link met de collega's, registreer jezelf met de beheerderscode en
   je kunt los.

**Kosten:** het *Starter*-abonnement is ± $7 per maand plus een paar dubbeltjes
voor de opslagschijf. Na de WK-finale verwijder je de service gewoon weer.
Het gratis abonnement van Render is helaas niet geschikt: daar is de opslag
tijdelijk, waardoor alle voorspellingen bij elke herstart weggegooid zouden
worden.

**Let op:** iedereen met de link kan een account aanmaken en meespelen. Deel de
link dus alleen binnen kantoor. Het tabblad Beheer is wél beschermd: dat werkt
alleen met de beheerderscode.

*Alternatief met vergelijkbaar gemak:* [Railway](https://railway.com) (deploy
vanuit GitHub, voeg een volume toe gemount op `/app/data`) — handig als jullie
daar al iets mee doen.

## Zelf draaien op de kantoorserver

### Optie 1 — Docker (aanbevolen)

```bash
git clone <deze-repo> wk-poule
cd wk-poule
docker compose up -d --build
```

De poule draait dan op poort 3000 van de server; collega's gaan naar
`http://<naam-of-ip-van-de-server>:3000`. Verander vóór het starten de
`ADMIN_CODE` in `docker-compose.yml` naar een eigen geheime code.

De pouledata staat in het Docker-volume `poule-data` en overleeft dus
herstarten en updates. Back-up maken:

```bash
docker cp archikon-wk-poule:/app/data/data.json ./backup-data.json
```

Updaten na een wijziging in de code:

```bash
git pull && docker compose up -d --build
```

Wil je de data liever als gewoon bestand op de server, vervang dan in
`docker-compose.yml` het volume door een bind-mount, bijv.
`- ./poule-data:/app/data`.

### Optie 2 — systemd (zonder Docker)

Op een Linux-server met Node.js 18+ geïnstalleerd:

```bash
sudo mkdir -p /opt/wk-poule
sudo cp -r server.js package.json public data /opt/wk-poule/
sudo useradd -r -s /usr/sbin/nologin archikon   # of gebruik een bestaande user
sudo chown -R archikon: /opt/wk-poule
sudo cp wk-poule.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now wk-poule
```

Pas eerst in `wk-poule.service` de regels `User`, `WorkingDirectory` en
`ADMIN_CODE` aan. Logs bekijk je met `journalctl -u wk-poule -f`.

### Optie 3 — gewoon los draaien

Voor een avondje testen is dit genoeg (stopt zodra de terminal sluit):

```bash
PORT=3000 node server.js
```

### Tips

- **Vaste link voor collega's**: geef de server een DNS-naam (bijv.
  `wkpoule.intern.archikon.nl`) of deel het vaste IP. Check dat poort 3000
  openstaat in de firewall van de server (`ufw allow 3000` op Ubuntu).
- **Poort 80 / nette URL**: zet er eventueel een reverse proxy voor (nginx,
  Caddy of Traefik) zodat collega's zonder `:3000` kunnen surfen. Voor
  intern gebruik is poort 3000 prima.
- **Back-up**: heel de poule zit in één bestand, `data/data.json`. Kopieer
  dat af en toe ergens heen en je kunt altijd terug.
- **Alleen intern**: de app heeft simpele wachtwoorden en geen https; bedoeld
  voor op het kantoornetwerk, niet om open op internet te zetten.

## Hoe het werkt

- **Meedoen** — iedereen maakt zelf een account aan (naam + wachtwoord).
- **Voorspellen** — per wedstrijd vul je de uitslag na 90 minuten in. Dit kan
  tot de aftrap; daarna staat je inzet vast en kan iedereen elkaars
  inzendingen bekijken.
- **Bonusvragen** — wereldkampioen en topscorer. Invullen kan tot de
  bonusdeadline (standaard 16 juni 2026 00:00 NL-tijd, aanpasbaar via Beheer).
- **Ranglijst** — wordt automatisch bijgewerkt zodra de beheerder uitslagen
  invoert.

### Puntentelling

| Onderdeel                              | Punten |
| -------------------------------------- | ------ |
| Exacte uitslag voorspeld               | 10     |
| Juiste toto (winst/gelijk/verlies)     | 5      |
| Wereldkampioen goed                    | 25     |
| Topscorer goed                         | 15     |

Bij een gelijke stand beslist het aantal exact voorspelde uitslagen.

## Beheer

Wie zich registreert met de **beheerderscode** krijgt het tabblad *Beheer*.
De standaardcode is `DOORDACHT2026` (aan te passen door de server te starten
met `ADMIN_CODE=jouwcode node server.js`). Via Beheer kun je:

- uitslagen invoeren (punten en ranglijst worden direct bijgewerkt);
- bij knock-outwedstrijden de teams invullen zodra die bekend zijn — gebruik
  de Nederlandse landnamen, dan opent de wedstrijd vanzelf voor voorspellingen;
- de juiste antwoorden op de bonusvragen vastleggen;
- de deadline van de bonusvragen verschuiven.

## Data

Alle 104 wedstrijden van het WK 2026 (inclusief de echte loting en het echte
speelschema, en de al gespeelde uitslagen van de openingswedstrijden) staan
voorgeladen via `data/matches-seed.json`. De volledige stand van de poule
(accounts, voorspellingen, uitslagen) wordt bewaard in `data/data.json` —
maak daar af en toe een back-upje van. Verwijder je dit bestand, dan begint
de poule opnieuw vanaf het seed-schema.
