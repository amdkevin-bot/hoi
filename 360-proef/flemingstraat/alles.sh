#!/bin/bash
# alles.sh <model.json> <ogmap>: alle standpunten renderen (Blender) met materiaalkaart
cd "$(dirname "$0")"
while read n x y z; do
  python3.11 buiten.py "$1" "$2" tour/${n}_id.png 5504 1 $x $y $z id 2>&1 | grep -iE "error|line [0-9]"
  python3.11 buiten.py "$1" "$2" tour/${n}_basis.jpg 3072 32 $x $y $z 2>&1 | grep -iE "error|line [0-9]"; echo "klaar $n $(date +%T)"
done <<L
tuin 12.0 33.0 1.65
hof 15.9 16.7 1.65
straat 10.4 -9.2 1.65
hoek 18.4 -2.4 1.65
parkeren 11.5 56.3 1.65
balkon 4.72 12.15 4.58
L
