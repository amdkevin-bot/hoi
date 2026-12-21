# Archikon | Verkoopplattegronden 0.3

Voor Claude Code op een lokale computer met Python 3.11 of nieuwer. Geen SketchUp of Blender nodig.

## Installeren voor alle projecten
Pak de ZIP uit, open PowerShell in de uitgepakte map archikon-verkoopplattegronden en start

    powershell -ExecutionPolicy Bypass -File .\install.ps1

Het script kopieert de skill naar ~/.claude/skills/archikon-verkoopplattegronden, maakt daar de Python-omgeving .venv, installeert requirements.txt, draait een lokale proef, vraagt onzichtbaar om de Google API-key en test de verbinding zonder beeld te maken. Op macOS of Linux gebruik je ./install.sh. Start Claude Code daarna volledig opnieuw. Opnieuw installeren laat je eigen presets (~/.archikon) en projectprofielen (.archikon in elke projectmap) ongemoeid.

## Sleutels
Google: maak op https://aistudio.google.com/apikey een API-key; install.ps1 bewaart die als gebruikersvariabele GEMINI_API_KEY. OpenAI is optioneel: zet een key van https://platform.openai.com/api-keys als gebruikersvariabele OPENAI_API_KEY via Windows > Omgevingsvariabelen voor uw account. Houd sleutels buiten chat en projectmap.

## Zo gebruik je het
Zeg in gewoon Nederlands wat je wilt. Claude vertaalt dat naar instellingen en toont een keuzemenu.

    /archikon-verkoopplattegronden Nieuwe plattegrond: Type-A.pdf pagina 1, begane grond. Laat het keuzemenu zien.
    Visgraat in de woonkamer, lichte rechte planken in de slaapkamers en 60x60 travertin in de badkamer.
    Zon van linksonder, laag en sterk, alleen door de schuifpui van de woonkamer.
    Laat mij zes eiken vloeren zien.            daarna: Gebruik vloer 3.
    Ruimtenamen, oppervlaktes en schaalbalk aan, achtergrond gebroken wit.
    Vervang de bank door een hoekbank van 2800 x 1800 mm in bouclé.
    Gebruik dezelfde inrichting als woningtype A.   Neem de materialen van project Souburg over.
    Sla deze combinatie op als preset Warm Zeeuws.   Herstel de Archikon-standaard.
    Maak een proef.                              daarna, na akkoord op het bedrag: Maak de render.

Drie modi: snel (standaard Archikon Signature, alleen noodzakelijke vragen), interactief (compact menu, standaard bij een nieuw project) en expert (alle instellingen, ook per ruimte en per meubel).

## Wat exact is en wat niet
In het menu staat bij elke instelling hoe ze wordt gestuurd.
- [script]: exact, door het script getekend of afgedwongen. Ruimtenamen, oppervlaktes, schaalbalk, noordpijl, projectnaam, logo, kader, achtergrondkleur, buitenschaduw, kostenlimieten, varianten. Achteraf gratis aan te passen zonder nieuwe render.
- [tekening]: uit de originele tekening, zoals een lijnwerk-overlay. Maatvoering wordt niet nagetekend.
- [AI]: via de prompt naar het beeldmodel. Wordt meestal gevolgd, niet altijd; elke impressie wordt naast de bron gecontroleerd.
- [richtwaarde]: kleurcodes, maten, zonhoogte en referentiepercentages zijn creatieve aanwijzingen zonder garantie.

De uitvoer is een sfeerimpressie, geen schaalvaste technische tekening. Bedragen zijn schattingen; de werkelijke kosten staan bij Google of OpenAI. Alle opdrachten staan in BEDIENING.md.
