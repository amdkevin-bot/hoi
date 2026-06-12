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
Met `PORT=8080 node server.js` kies je een andere poort. Zet de server op een
machine die voor iedereen op kantoor bereikbaar is (of gebruik bijv. Tailscale),
en deel de link.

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
