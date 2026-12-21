# Archikon | Verkoopplattegronden 0.2

Voor Claude Code op een lokale computer met Python 3.11 of nieuwer. Geen SketchUp of Blender nodig.

## Installeren voor alle projecten
Pak de ZIP uit, open PowerShell in de uitgepakte map archikon-verkoopplattegronden en start

    powershell -ExecutionPolicy Bypass -File .\install.ps1

Het script kopieert de skill naar ~/.claude/skills/archikon-verkoopplattegronden, maakt daar de Python-omgeving .venv, installeert requirements.txt, draait een lokale proef op voorbeeld/voorbeeld.pdf, vraagt onzichtbaar om de Google API-key en test de verbinding zonder beeld te maken. Op macOS of Linux gebruik je ./install.sh. Start Claude Code daarna volledig opnieuw.

## Google API-key
Maak op https://aistudio.google.com/apikey een API-key in het juiste Google-project. Controleer facturering, toegang tot het gekozen model en de afspraken over projectdata. install.ps1 bewaart de sleutel als Windows-gebruikersvariabele GEMINI_API_KEY. Handmatig kan het via Windows > Omgevingsvariabelen voor uw account > Nieuw. Houd de sleutel buiten chat en projectmap. Op macOS of Linux geef je de variabele mee via je lokale secret manager.

Gratis controle van sleutel, verbinding en model, zonder beeld en zonder kosten

    python render.py --check

## Gebruik in Claude Code

    /archikon-verkoopplattegronden Maak alleen een lokale proef van pagina 1 van Type-A.pdf. Laat de uitsnede en lichtkeuze zien.

    /archikon-verkoopplattegronden Maak één betaalde 2K-render van dezelfde uitsnede via Google. Gebruik de lange eiken planken parallel aan de tuinpui en laat zacht ochtendlicht via die pui binnenvallen. Vergelijk met de bron.

Een Revit-export met één woning, keuken, sanitair en meubilair werkt het prettigst. Verberg teksten, arceringen, maatvoering en titelblok in Revit. De PDF-route neemt het zichtbare lijnwerk over. DXF gebruikt modelspace en tekent monochroom. Controleer op ontbrekende gekoppelde bestanden, fonts en afwijkende arceringen. Kies bij twijfel de PDF.

## Scriptopties
Gebruik de Python uit .venv in de skillmap (Windows: .venv\Scripts\python.exe) en het volledige pad naar render.py.

    python render.py "Type-A.pdf" --page 1 --crop 0.05 0.03 0.92 0.85
    python render.py "Type-A.dxf" --hide "A-DIMS" --hide "A-TEXT"
    python render.py "Type-A.pdf" --notes "keuzes.txt" --ref "stijl.jpg" --size 2K --send

--crop gebruikt links, boven, rechts, onder als fracties van het blad vanaf linksboven. Laat weg voor het hele blad. Gebruik bij DXF de laagnamen uit de eerste proef. --ref accepteert maximaal drie losse afbeeldingen. --notes is UTF-8. --size kent 1K, 2K, 4K en 8K, een grotere maat kost meer. --out kiest een andere map voor de uitvoer. --model overschrijft de modelnaam, standaard gemini-nano-banana-3. Controleer modelbeschikbaarheid met --check of op https://ai.google.dev/gemini-api/docs/image-generation.

Elke run maakt een aparte Archikon-map naast de bron. Zonder --send blijft alles lokaal. Met --send gaan alleen bron.png, de eventuele verkleinde stijlbeelden en opdracht.txt naar Google. Impressie.png is een rasterbeeld voor sfeer en vergelijking.jpg toont links de bron en rechts de uitvoer. Geen schaalvaste technische tekening. Controleer beeld, projecttoestemming en kosten voor herhaling. Bewaar een geslaagde impressie als stijlreferentie voor het volgende woningtype.
