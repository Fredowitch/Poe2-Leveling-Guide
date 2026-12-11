# PoE2 Leveling Guide – Overlay

Ein kleines Fenster, das beim Spielen von **Path of Exile 2** über dem Spiel liegt und dir sagt,
was als Nächstes dran ist: Zone, Weg durch die Zone, Boss, Händler- und Crafting-Aufgaben,
Ziel-Level. Beim Betreten einer Zone springt der Guide automatisch weiter und **sagt den
nächsten Schritt per Sprache an**. Mit **P** zeigt er dir in deinem Path-of-Building-Baum, welchen
Passivpunkt du als Nächstes setzen solltest, mit rotem Kreis und Pfeil.

> Dieses Tool ist nicht mit Grinding Gear Games verbunden und wird nicht von GGG unterstützt.

## Was das Tool tut und was nicht

| Tut es | Tut es **nicht** |
|---|---|
| Liest die Logdatei `Client.txt`, die das Spiel selbst schreibt (Zonenwechsel, Level-ups) | Liest keinen Arbeitsspeicher, verändert keine Spieldateien |
| Hört Tasten mit, um das **Overlay** zu steuern | Schickt keine Tasten oder Klicks ans Spiel, keine Makros |
| Zeigt Hinweise an | Liest keinen Bildschirm und keine Zwischenablage aus |

Damit hält sich das Tool an GGGs Regeln für Drittanbieter-Tools
(<https://www.pathofexile.com/developer/docs>, Abschnitt *Third-Party Policy*): Logs dürfen gelesen
werden, solange der Nutzer weiß, was mit den Daten passiert. Eingaben ins Spiel dürfen nicht
automatisch ausgelöst werden, und das Tool löst auch keine aus. Eine ausdrückliche Freigabe
von GGG gibt es nicht. Es ist dasselbe Prinzip, das etablierte Tools wie Exile-Leveling oder
Lailloken UI nutzen.

## Installation

**Variante A – fertige EXE:** Unter *Releases* die neueste `PoE2LevelingGuide.exe`
herunterladen, in einen eigenen Ordner legen und starten. Das musst du nur einmal machen.
Danach aktualisiert sich das Tool selbst (siehe „Updates“).

**Variante B – aus dem Quellcode:** Python 3.11 oder neuer installieren, dann `start.bat`
doppelklicken. Die Datei richtet beim ersten Mal alles ein.

**Wichtig im Spiel:** Anzeigemodus **„Randloses Fenster“** (Windowed Fullscreen). Im echten
Vollbildmodus kann kein Fenster über dem Spiel liegen.

## Erste Schritte

1. Tool starten. Das Overlay erscheint links oben, das Symbol „G“ liegt im Infobereich der Taskleiste.
2. Findet das Tool die `Client.txt` nicht selbst, über ⚙ den Pfad angeben. Die Datei liegt im
   Spielordner unter `logs\Client.txt`, bei Steam z. B.
   `C:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2\logs\Client.txt`.
3. Für den Passivbaum über ⚙ den **Path-of-Building-2-Code** einfügen (in PoB: *Import/Export
   Build* → *Generate* → *Copy*) oder einen **pobb.in-Link**. Ein Bild oder Screenshot geht
   nicht. Der Code enthält die genauen Knoten, ein Bild nicht.
4. Spielsprache **Englisch** wird empfohlen, weil die Route englische Zonennamen nutzt. Für
   viele Zonen sind zusätzlich interne IDs (z. B. `G1_2`) hinterlegt, die sprachunabhängig sind.

## Tasten (änderbar unter ⚙)

| Taste | Funktion |
|---|---|
| **F7** | Aktuellen Schritt abhaken (z. B. Boss erledigt) |
| **F6** | Einen Schritt zurück |
| **F8** | Overlay ein/aus |
| **P** | Passivbaum-Fenster ein/aus (gleiche Taste wie im Spiel) |
| **Esc** | Passivbaum-Fenster schließen |
| **F9** | Ansage wiederholen |
| **F10** | Karte zur aktuellen Zone ein/aus |
| **F11** | Schnellsten Weg durch die aktuelle Zone ansagen |

Tasten reagieren nur, wenn das Spielfenster aktiv ist. Ist der Chat offen (nach Enter),
löst „P“ nichts aus.

## Wie das automatische Abhaken funktioniert

- Betrittst du eine Zone, die zu einem späteren Schritt gehört, springt der Guide dorthin.
  Alles davor gilt als erledigt.
- Kommst du in die Stadt und ist der Stadt-Schritt der nächste (z. B. nach dem ersten Boss),
  springt der Guide dorthin. Ein Abstecher zum Händler mitten in einer Zone ändert nichts.
- Was das Tool nicht sehen kann (Gem abholen, NPC ansprechen), sagt es zusammen mit dem
  Weiterweg an: „… danach weiter nach Clearfell.“ Betrittst du die nächste Zone, ist der
  Schritt automatisch erledigt.
- Stirbst du und wirst in der Stadt wiederbelebt, bleibt der Guide beim aktuellen Schritt.
- Portest du mitten in einer Zone zum Händler und gehst zurück, nimmt der Guide einen
  Stadt-Sprung wieder zurück.
- Logzeilen von vor dem Start des Tools verschieben den Fortschritt nicht.
- Startest du einen neuen Charakter (Flussufer), beginnt der Guide von vorn.
- Zurückgehen in alte Zonen ändert nichts.
- Bei Knotenpunkten wie dem Friedhof in Akt 1 (zwei Gruften) wartet der Guide, bis beide
  Gruften besucht sind.
- Boss-Kills stehen nicht zuverlässig in der Logdatei. Bossschritte hakst du mit **F7** ab,
  oder sie werden erledigt, sobald du die nächste Zone der Route betrittst.
- Der Fortschritt wird pro Charakter gespeichert. Den Charakternamen erkennt das Tool an der
  ersten Level-up-Zeile.

## Karten aus dem Speed-Guide

Für Akt 1 bis 4 kann das Tool zur aktuellen Zone die Karte mit Laufweg aus dem Community-Dokument
„All things POE2 – Campaign Speedrun 100% Completion“ zeigen: Button **🗺 Karte** im Overlay oder
**F10**. Bei Ogham Manor blätterst du mit ◀ ▶ durch die drei Etagen.

Einrichtung: unter ⚙ → *Speed-Guide-PDF* deine PDF-Datei des Dokuments angeben. Im Repository
liegen keine Bilder aus dem Dokument, nur die Koordinaten der Ausschnitte
([`routes/speed_guide_maps.yaml`](routes/speed_guide_maps.yaml)). Gerendert wird aus deiner
lokalen Datei. Wird das Dokument überarbeitet, können Ausschnitte verrutschen. Das Tool warnt,
wenn Titel oder Seitenzahl nicht passen.

Das Anzeigen eines Bildes im Overlay ist dasselbe, wie den Guide auf einem zweiten Bildschirm
offen zu haben. Es liest nichts aus dem Spiel und schickt nichts ans Spiel.

## Sprachansagen

Bei jedem neuen Schritt sagt der Guide an, was zu tun ist. Zuerst kommen die Zone und der
**schnellste Weg** durch die Zone (für Akt 1–4 aus dem Speed-Guide), dann die Aufgabe, die
Zusatzaufgaben und wohin es danach geht. **F11** wiederholt nur den Weg, **F9** die ganze Ansage.
Auch die Erinnerung nennt den Weg noch einmal. Bleibst du länger an einem Schritt, kommt alle paar
Minuten eine Erinnerung. Die Zeit stellst du unter ⚙ ein, 0 schaltet sie ab. Bist du für ein
Gebiet zu hoch oder zu niedrig im Level, sagt er auch das.

Ohne weitere Einrichtung spricht die deutsche Windows-Stimme. Fehlt sie: Windows-Einstellungen →
Zeit und Sprache → Sprache → Deutsch → Sprachausgabe installieren.

**Eigene Stimme, z. B. mit ElevenLabs:**
1. ⚙ → *Sprachzeilen exportieren…*. Du bekommst eine CSV-Datei mit den Spalten `datei;text`.
2. Für jede Zeile eine Audiodatei erzeugen und als `<datei>.mp3` speichern (auch `.wav` oder
   `.ogg`), zum Beispiel `akt_1_06_red_vale.mp3`.
3. Unter ⚙ den Ordner mit diesen Dateien angeben.

Für vorhandene Dateien spielt der Guide deine Aufnahme ab, für fehlende liest die Windows-Stimme
vor. Du kannst also auch nur einen Teil vertonen. Die Schlüssel ergeben sich aus Akt, Nummer
und Zone. Änderst du die Reihenfolge der Route, solltest du neu exportieren.

## Build-Typ

Unter ⚙ → *Build-Typ* wählst du **Martial** (Waffen- oder Angriffsbuild), **Caster** (Zauber
oder Minions) oder **Alle**. Danach richtet sich, welche Aufgaben angezeigt werden. Caster sehen
zum Beispiel keine Schritte zum Armbrust-Craften.

## Passivbaum: woher die Reihenfolge kommt

Path of Building speichert nur, *welche* Knoten am Ende gesetzt sind, nicht die Reihenfolge.
Das Tool plant sie deshalb selbst: vom Startpunkt immer den kürzesten Weg zum nächsten
Notable, Keystone oder Juwelsockel. Hat dein Build mehrere Bäume (z. B. „Lvl 30“, „Lvl 60“),
werden sie nacheinander abgearbeitet. Wird beim Wechsel umgeskillt, erscheint ein Respec-Hinweis.

Wie viele Punkte du schon gesetzt hast, schätzt das Tool aus **Level − 1 + Passivpunkte aus
erledigten Quest-Schritten**. Den tatsächlichen Baum im Spiel kann es nicht auslesen, das
wäre Speicherzugriff. Stimmt die Zahl nicht, korrigierst du sie im Baumfenster mit **−/+**.

Das Fenster zeigt dir den Bereich um den nächsten Knoten. Das Mausrad zoomt, Ziehen verschiebt.
Fährst du mit der Maus über einen Knoten, siehst du seine Werte. Bei Attributknoten steht
dabei, welches Attribut du wählen sollst. Die Baumdaten werden beim ersten Import aus dem
Path-of-Building-2-Projekt geladen und zwischengespeichert.

## Route anpassen

Die Route liegt in [`routes/default.yaml`](routes/default.yaml) und ist von Hand lesbar.
Pro Schritt gibt es Zone, Aufgabe, Weg (`way`), Zusatzaufgaben (`todo`, auch nur für Martial
oder Caster), Boss, Ziel-Level beim Betreten, Passivpunkte, Tipps und optional einen eigenen
Ansagetext (`say`). Eine eigene Route kannst du unter ⚙ auswählen.

Die Wegbeschreibungen fassen gängige Speedrun-Tipps zusammen. GGG baut Layouts mit Patches um.
Passt ein Hinweis nicht mehr, gilt im Zweifel: an einer Wand entlang und weiterlaufen.

**Akt 1–4** folgen in Reihenfolge und Wegbeschreibungen dem Speed-Guide-Dokument (100 % der
Pflichtinhalte). Dazu gehören auch die Wegpunkt-Abstecher, die der Tracker als eigene Schritte
kennt: in Akt 1 Ogham Farmlands vor Freythorn, in Akt 2 die Bone Pits vor der Lightless Passage
und in Akt 3 Molten Vault und Apex of Filth.

**Stand der Route:** Alle Akte (1–4) und alle drei Interludes sind enthalten. Zonen, Bosse
und dauerhafte Belohnungen (Passivpunkte, Spirit, Resistenzen) sind gegen Spieldaten von Patch
0.5.5 abgeglichen. Insgesamt bringt die Route 18 Passivpunkte und 4 Waffenset-Punkte aus Quests. Die
Laufreihenfolge ist eine Empfehlung. In Akt 4 und den Interludes darfst du frei wählen,
der Guide springt dann trotzdem richtig. Stimmt etwas nicht, hilft ein Auszug aus `Client.txt`
mit den `[SCENE] Set Source [...]`-Zeilen.

## Updates

Beim Start fragt das Tool bei GitHub nach einer neuen Release. Gibt es eine, fragt es nach. Bei
„Jetzt aktualisieren“ lädt es die neue EXE, beendet sich, tauscht die Datei aus und startet neu.
Manuell geht das über das Tray-Symbol → *Nach Updates suchen*. Deine Einstellungen und dein
Fortschritt liegen in `%APPDATA%` und bleiben erhalten.

**Solange das Repository privat ist**, braucht die Abfrage ein GitHub-Token. Erstellen unter
GitHub → Settings → Developer settings → Fine-grained tokens, nur für dieses Repository, mit
Berechtigung *Contents: Read-only*. Dann unter ⚙ → *GitHub-Token* eintragen. Das Token wird im
Klartext in `settings.json` gespeichert. Ist das Repository öffentlich, braucht es kein Token.

**Neue Version veröffentlichen (für Entwickler):** `__version__` in `poe2guide/__init__.py`
erhöhen und auf `main` pushen. GitHub Actions baut die EXE und legt automatisch die Release
`v<Version>` an, sobald es sie noch nicht gibt. Änderungen ohne neue Versionsnummer bauen nur
eine Test-EXE (unter *Actions*), ohne Update auszulösen.

## Fehlersuche: Zone nicht erkannt

Jeder Zonenwechsel steht in `%APPDATA%\PoE2LevelingGuide\log.txt`, zum Beispiel
`Zone: Clearfell (G1_2, Lvl 2)`. Springt der Guide nicht, steht dort der Name, den das Spiel
schreibt. Mit dieser Datei oder einem Auszug aus `Client.txt` lässt sich die Route anpassen.

## Dateien

- Einstellungen, Fortschritt, Log: `%APPDATA%\PoE2LevelingGuide\`
- Baumdaten-Cache: `%APPDATA%\PoE2LevelingGuide\cache\`

## Entwicklung

```
pip install -r requirements-dev.txt
python -m pytest
python run.py
```

Aufbau: `logwatch.py` (Log mitlesen), `route.py` (Route und Fortschritt), `pob.py`
(PoB-Import), `tree.py` (Baumdaten), `planner.py` (Reihenfolge), `hotkeys.py`, `ui/` (Qt-Fenster).
