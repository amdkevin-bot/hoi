# Flemingstraat, Hoogerheide (26.141): van SketchUp-model naar 360-tour buiten

Bron: `flemingstraat totaal plan.skp` (OneDrive; staat niet in deze repo), BGT, 3DBAG en luchtfoto van PDOK, situatietekening van ARCHIKON.

## Stappen
1. Model openen via de SketchUp-koppeling en alle zichtbare vlakken uitlezen; `inlezen.py <resultaat> <model.json>`.
2. `ondergrond.py <x_rd> <y_rd> <straal> <map>`: straat, stoep, groen, lantaarns en luchtfoto (hier 80955 382550 75).
3. `buiten.py <model.json> <map> <uitvoer> <breedte> <samples> x y z [id|top]`: bouwt en rendert de scene. `top` = bovenaanzicht ter controle, `id` = materiaalkaart. Vereist Python 3.11 met `bpy==4.5.18` en `shapely`.
4. `alles.sh`: alle standpunten. Ongeveer 6 minuten per standpunt op 4 kernen.
5. `nano.py vraag|herstel|afwerk <standpunt>`: Nano Banana (betaald), losse correcties (betaald), nabewerking (gratis). Kostenrem: `MAX_USD`.
6. `maak_tour.py <map>` en `controleer_tour.js <map> <voorvoegsel>`: tour met situatiekaart bouwen en testen.

Assen: x langs de voorgevel, y van straat naar achter, z omhoog; nul is een hoek van de voorgevel van de appartementen.

## Geleerd
- Noem in de opdracht alleen gebouwen en onderdelen die vanuit dit standpunt echt zichtbaar zijn. Elk genoemd onderdeel dat niet in beeld is, wordt ergens verzonnen (balkonhekken, extra woonblok).
- Kale vlakken nodigen uit tot verzinnen: geef garages deuren en maak balkonglas echt doorzichtig in het model.
- Bij een correctie de modeltekening als tweede beeld meegeven maakt het beeld vlak; geef liever een uitsnede uit een goed impressiebeeld mee.
- Raamverdeling wordt na afloop exact uit de materiaalkaart teruggelegd (`kozijnen` in `tour/bron/<standpunt>.json`).
- De naad van het beeld op een rustige plek leggen, niet door een gevel.
- Controleer elk standpunt naast het model: verzonnen gebouwen, hekken, kleuren van gevels, ondergrond.

Kosten: $4,20 voor zes standpunten (25 aanroepen, inclusief mislukte pogingen en correcties).
