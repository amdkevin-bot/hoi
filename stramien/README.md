# STRAMIEN

Live plattegrondgenerator voor woongebouwen, in de Archikon-huisstijl. Je sleept
een gebouwvorm en Stramien verdeelt die direct in kernen, ontsluiting, woningen
en kamers.

## Starten

Geen installatie nodig: open `index.html` in een browser.

## Wat het doet

- **Vorm**: strook, L, U, Z of een geknikte strook als startpunt; sleep de
  blauwe punten, voeg vleugels toe of haal ze weg, stel de gebouwdiepte in.
  Met *Vrije hoeken* aan versleep je een punt los van de rest en maak je een
  beuk of arm onder een hoek (klikt op stappen van 15°, tot 120° knik).
- **Ontsluiting**: kies zelf middengang, galerij, portiek of binnenkern en de
  zijde van kern, galerij of entree.
- **Voorstellen**: dezelfde acht combinaties naast elkaar, met aantal woningen
  en GO/BVO. Klik om te wisselen.
- **Kernen**: op de knopen waar vleugels aansluiten, en extra kernen zodra de
  loopafstand groter wordt dan de ingestelde maximale afstand.
- **Woningmix**: per type een streefoppervlak en aandeel. De generator vult
  elke strook volgens die mix, zet de grootste woningen op de kop en rekt de
  rest uit tot de strook precies vol is.
- **Kamerindeling**: woonkamer en slaapkamers aan de gevel, natte cellen en
  berging inpandig; enkelzijdig bij corridor, doorzon bij galerij en portiek.
- **3D**: axonometrie met de bouwlagen gestapeld en de bovenste laag open.
- **Kengetallen**: BVO, GO, woningen, slaapkamers, verkeersruimte, mix.
- **Export**: SVG (1:100) en DXF (mm, lagen `A-GEVEL`, `A-WONINGSCHEIDEND`,
  `A-BINNENWAND`, `A-KERN`, `A-KOZIJN`, …).

## Wat het (nog) niet doet

- Vormen zijn opgebouwd uit rechte vleugels met één diepte; geen torens of
  gebogen vormen.
- Hoekwoningen in een niet-haakse knik krijgen het type dat qua oppervlak het
  best past, los van de mix. Past er niets, dan blijft de wig grijs. Bij een
  scherpe knik en grote diepte worden ze nog te groot, en aan de binnenzijde
  van de bocht krijgen ze geen kamerindeling.
- Nog geen bibliotheek met referentieplattegronden: de kamerindeling komt uit
  vaste regels in `generator.js`.
- Alle bouwlagen zijn gelijk; geen afwijkende begane grond of plint.
- Oppervlakten zijn hart-op-hart en dus indicatief, geen NEN 2580.
- Geen toets aan het Bbl (vluchtwegen, daglicht, bergingen). De maximale
  loopafstand is een ontwerpregel, geen brandveiligheidstoets.
- Kamerindelingen zijn schematisch: geen binnendeuren, meubels of schachten.

## Opbouw

- `generator.js` — het rekenwerk, zonder afhankelijkheden. Draait ook in Node:
  `require('./generator.js').generate(params)`.
- `app.js` — tekenvlak, bediening, 3D en export.
- `style.css`, `index.html` — opmaak.
