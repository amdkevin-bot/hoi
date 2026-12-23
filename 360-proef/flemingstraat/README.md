# Flemingstraat: van SketchUp-model naar 360-tour

Model: `flemingstraat totaal plan.skp` (OneDrive; staat niet in deze repo). Stand: verkenning, nog geen eindbeelden.

1. Model openen via de SketchUp-koppeling en alle zichtbare vlakken uitlezen (materiaal, pad, hoekpunten in mm).
2. `inlezen.py <resultaat> <model.json>`: naar meters, per materiaal en onderdeel.
3. `scene.py`: bouwt de Blender-scene. Elk vlak houdt zijn SketchUp-materiaal, dus een materiaalkaart is mogelijk.
4. `plattegrond.py`: plattegrond door het model op een hoogte door te snijden.
5. `proef.py <model.json> <map> <naam> x y z [belichting]`: snel 360-proefbeeld. Vereist Python 3.11 met `bpy==4.5.18`.

Assen: x langs de voorgevel, y van voor naar achter, z omhoog; nul is de hoek linksvoor van het appartementengebouw.
Voorgestelde standpunten: woonkamer (4,9 ; 2,2 ; 4,6), keuken (2,0 ; 2,9 ; 4,6), slaapkamer (2,2 ; 8,7 ; 4,6), balkon (4,72 ; 12,2 ; 4,58), straat (7,8 ; -10 ; 1,65), hof (13 ; 16,5 ; 1,65).
