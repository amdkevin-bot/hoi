# Bediening van de configurator

PY is de Python uit .venv van de skill, S de skillmap. Draai vanuit de projectmap of geef `--project MAP`.
Niveau kiezen met vlaggen vóór de opdracht: geen (project), `--type A`, `--type A --verdieping bg`, `--type A --verdieping bg --ruimte woonkamer`. Het meest specifieke niveau wint.

## instellingen.py
    PY S/instellingen.py [niveau] menu [--modus snel|interactief|expert]
    PY S/instellingen.py [niveau] zet vloer.patroon=visgraat "licht.richting=van linksonder" grafisch.ruimtenamen=aan
    PY S/instellingen.py [niveau] zet vloer.patroon=standaard          terug naar het bovenliggende niveau
    PY S/instellingen.py opties licht.karakter                          alle keuzes van één instelling
    PY S/instellingen.py --type A --verdieping bg bron --bestand T.pdf --pagina 1 --crop 0.1 0.1 0.9 0.9 --schaal 100 --notities feiten.txt
    PY S/instellingen.py --type A --verdieping bg ruimte woonkamer --weergavenaam "Woonkamer" --oppervlakte "32,4 m²" --positie "bottom left" --label 0.35 0.62 --nat nee
    PY S/instellingen.py --type A --verdieping bg --ruimte woonkamer object bank actie=vervangen type=hoekbank afmetingen_mm=2800x1800 stoffering=bouclé kleur="RAL 9010"
    PY S/instellingen.py referenties 1=60 2=20 3=20
    PY S/instellingen.py referenties --bestand foto.jpg --gewicht 50 --kenmerken "English description of what to take from it"
    PY S/instellingen.py preset opslaan|toepassen|lijst [NAAM]
    PY S/instellingen.py [niveau] kopieer --van-project NAAM --van-type A --van-verdieping bg --secties materialen inrichting licht stijl --met-ruimtes
    PY S/instellingen.py [niveau] herstel [--secties licht vloer]
    PY S/instellingen.py [niveau] kies MAP/keuzeblad-vloer.yaml 3
    PY S/instellingen.py kosten        PY S/instellingen.py projecten        PY S/instellingen.py toon

Bij een blad met meerdere woningen maakt `bron --wis LINKS BOVEN RECHTS ONDER` (fracties van de pagina, herhaalbaar) delen van buurwoningen binnen de uitsnede wit.

Waarden mogen in het Nederlands zoals in het menu ("honingkleurig eiken", "aan", "uit"). Instellingen met vrije invoer accepteren ook een eigen omschrijving of kleurcode. Zonrichting: een windrichting op het beeld, een hoek in graden (0 = licht komt van boven, met de klok mee) of "geografisch" met licht.noord_hoek, licht.datum en licht.tijd; het script rekent dan de zonnestand voor de locatie uit. Objectvelden: actie (behouden, vervangen, verwijderen, toevoegen), type, afmetingen_mm, positie, kleur, materiaal, stoffering, houtsoort, afwerking, vorm, stijl, zitplaatsen, omschrijving. Objecttypen staan onderaan catalogus.yaml.

Secties voor kopieer en herstel: materialen, inrichting, licht, stijl, of een sectienaam of losse sleutel (vloer, keuken, badkamer, grafisch, schaduw, buiten, aankleding, presentatie, model).

## keuzeblad.py (lokaal, gratis)
    PY S/keuzeblad.py vloer|keuken|wand|licht|interieur --out MAP
    PY S/keuzeblad.py vloer --titel "Zes eiken vloeren" --optie "vloer.houtkleur=naturel eiken,vloer.patroon=visgraat" --optie "..." --out MAP
Elke --optie is één genummerd vak. De stalen zijn lokaal getekend ter oriëntatie.

## render.py
    PY S/render.py TEKENING.pdf --analyse [--crop ...]       opbouw, schaal en tekstposities
    PY S/render.py --type A --verdieping bg [--out MAP]       lokale proef
    PY S/render.py --type A --verdieping bg --send            betaald, volgens model, kwaliteit en varianten
    PY S/render.py --alle [--send]                            alle typen en verdiepingen met een bron
    PY S/render.py --check [--provider openai|beide]          gratis verbindingstest
    PY S/render.py TEKENING.dxf --hide A-DIMS --crop ...      losse proef zonder vastgelegde bron

Uitvoermap: bron.png, opdracht.txt, stijl-N.png, instellingen.yaml, proef-opmaak.png en na verzending per beeld impressie-MODEL-N-ruw.png (zoals ontvangen), impressie-MODEL-N.png (afgewerkt) en vergelijking-MODEL-N.jpg.

## nabewerking.py (lokaal, gratis)
    PY S/nabewerking.py UITVOERMAP
Past de afwerking opnieuw toe op de ruwe beelden met de instellingen uit instellingen.yaml in die map.

## Modellen, kwaliteit en kosten
Google: GEMINI_API_KEY, model gemini-nano-banana-3. OpenAI: OPENAI_API_KEY, model gpt-image-2.6-sunburst. "Beide" maakt van elk model een beeld. "Automatisch" kiest Google als die sleutel er is, anders OpenAI. Kwaliteit proef, normaal, hoog, maximaal is bij Google 1K, 2K, 4K, 8K. De bedragen in het menu zijn schattingen uit catalogus.yaml (stand december 2026); de werkelijke kosten staan bij de aanbieder. Elke verzonden aanroep komt in .archikon/kosten.yaml en telt mee voor de projectlimiet.

## Bestanden
    S/defaults.yaml                    Archikon Signature, de algemene standaard
    S/catalogus.yaml                   alle instellingen, keuzes, promptfragmenten en prijsschattingen
    S/referenties/                     de drie standaard stijlreferenties
    ~/.archikon/presets/               eigen presets
    ~/.archikon/projecten.yaml         register van projectmappen
    PROJECT/.archikon/project.yaml     projectinstellingen
    PROJECT/.archikon/woningtypen/     per type: instellingen, verdiepingen, bron, ruimtes, objecten
    PROJECT/.archikon/kosten.yaml      logboek van betaalde aanroepen

## Stijlkeuze vooraf
`instellingen.py [--type T] start` toont de vijf beginvragen (weergave, schaduwhoek, vloerafwerking, kleurstijl meubels, wandvulling) met genummerde opties. `instellingen.py start 1 3 2 1 2` past de antwoorden toe; `-` slaat een vraag over, een hoek in graden of eigen omschrijving mag waar dat erbij staat. De vragen staan in `catalogus.yaml` onder `startmenu`.
