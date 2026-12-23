# 360-proef testkamer

Maatvaste 360-render (equirectangular, 2:1) uit Blender Cycles, met een viewer voor in de browser.

- `basis_360.jpg`: de Blender-render, 3072 x 1536. Niet wijzigen.
- `testkamer.py <breedte> <samples> <uitvoer> <belichting>`: bouwt en rendert de testkamer.
  Vereist Python 3.11 met `bpy==4.5.18`. Gebruikt: `3072 40 <absoluut pad> 0.15`, ruim 11 minuten op 4 CPU-kernen.
- `maak_viewer.py <beeld> <uitvoer.html> viewer_sjabloon.html`: werkt de naad bij en zet het beeld in de viewer.
  Vereist `pillow` en `numpy`.
- `controleer_viewer.js <absoluut pad html> <voorvoegsel>`: vier schermafbeeldingen van de viewer via Playwright.
