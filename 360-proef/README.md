# 360-proef testkamer

Maatvaste 360-render (equirectangular, 2:1) uit Blender Cycles, met een viewer voor in de browser.

- `basis_360.jpg`: de Blender-render, 3072 x 1536. Niet wijzigen.
- `testkamer.py <breedte> <samples> <uitvoer> <belichting>`: bouwt en rendert de testkamer.
  Vereist Python 3.11 met `bpy==4.5.18`. Gebruikt: `3072 40 <absoluut pad> 0.15`, ruim 11 minuten op 4 CPU-kernen.
- `maak_viewer.py <beeld> <uitvoer.html> viewer_sjabloon.html`: werkt de naad bij en zet het beeld in de viewer.
  Vereist `pillow` en `numpy`.
- `controleer_viewer.js <absoluut pad html> <voorvoegsel>`: vier schermafbeeldingen van de viewer via Playwright.

## Proef met Nano Banana

- `nano_banana_360.jpg`: eindbeeld, 5504 x 2752. `nano_banana_ruw.jpg`: het beeld zoals Nano Banana het teruggaf, nog met balken.
- `nano_banana.py <werkmap> proef` (Flash, 1K) of `<werkmap> groot 4K` (Pro): betaalde stap, met kostenrem van $1 per werkmap.
  Vereist `GEMINI_API_KEY`, `numpy`, `pillow` en `opencv-python-headless`.
- `afwerken.py nano_banana_ruw.jpg <uitvoer.jpg>`: gratis nabewerking (terugsnijden, kleurtoon uit de basis, plafond en naad).
- `maak_vergelijker.py basis_360.jpg nano_banana_360.jpg <uitvoer.html>`: viewer met wisselknop.
- `controleer_vergelijker.js <absoluut pad html> <voorvoegsel>`: test de viewer op desktop- en telefoonformaat.

Kosten van deze proef, berekend uit het gemeten verbruik: $0,07 (proef 1K) + $0,25 (4K) = $0,32.
Op 19 meetpunten binnen ligt het beeld hooguit 1 pixel naast de basis (bij 3072 breed). De tuin wijkt wel af: extra bomen en struiken.

### Tweede ronde: hyperrealistisch

- `nano_banana_hyper_360.jpg`: eindbeeld, 5504 x 2752. Architectuur vast; licht, kleur, stoffen en aankleding vrij.
- `hyper.py <werkmap> <naam> <2K|4K> [voorbeeld]`: betaalde stap. Eerst 2K, daarna 4K met het 2K-beeld als voorbeeld.
- `herstel.py vraag ...` (betaald): losse uitsneden van keuken en eettafel laten corrigeren.
- `herstel.py plaats bron_hyper bron_hyper/hyper4k.jpg <uitvoer.jpg>` (gratis): terugplaatsen, kleur, kunstwerk, plafond en naad.
- `bron_hyper/`: tussenbeelden en `kosten.json` met alle aanroepen. Totaal van beide rondes: $0,96.

Kozijnen, keuken en lamp: hooguit 1 pixel verschil met de basis (bij 3072 breed), de rechter keukenhoek 3. Losse meubels wijken meer af; de stoelen kregen een ander onderstel.
