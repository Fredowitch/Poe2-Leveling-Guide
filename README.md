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

**Variante A – fertige EXE:** Unter *Actions* → letzter Lauf von „Tests & Windows-Build“ →
Artefakt `PoE2LevelingGuide-windows` herunterladen und die EXE starten. Taggst du eine Version
(`v0.1.0`), landet die EXE automatisch unter *Releases*.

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

Tasten reagieren nur, wenn das Spielfenster aktiv ist. Ist der Chat offen (nach Enter),
löst „P“ nichts aus.

## Wie das automatische Abhaken funktioniert

- Betrittst du eine Zone, die zu einem späteren Schritt gehört, springt der Guide dorthin.
  Alles davor gilt als erledigt.
- Stadtbesuche (Händler, Stash) bringen den Guide nicht durcheinander.
- Zurückgehen in alte Zonen ändert nichts.
- Bei Knotenpunkten wie dem Friedhof in Akt 1 (zwei Gruften) wartet der Guide, bis beide
  Gruften besucht sind.
- Boss-Kills stehen nicht zuverlässig in der Logdatei. Bossschritte hakst du mit **F7** ab,
  oder sie werden erledigt, sobald du die nächste Zone der Route betrittst.
- Der Fortschritt wird pro Charakter gespeichert. Den Charakternamen erkennt das Tool an der
  ersten Level-up-Zeile.

## Sprachansagen

Bei jedem neuen Schritt sagt der Guide an, was zu tun ist. Er nennt die Zone, die Aufgabe, den
Weg durch die Zone und die Zusatzaufgaben. Bleibst du länger an einem Schritt, kommt alle paar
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

**Stand der Route:** Alle Akte (1–4) und alle drei Interludes sind enthalten. Zonen, Bosse
und dauerhafte Belohnungen (Passivpunkte, Spirit, Resistenzen) sind gegen Spieldaten von Patch
0.5.5 abgeglichen. Insgesamt bringt die Route 22 Passivpunkte aus Quests. Die
Laufreihenfolge ist eine Empfehlung. In Akt 4 und den Interludes darfst du frei wählen,
der Guide springt dann trotzdem richtig. Stimmt etwas nicht, hilft ein Auszug aus `Client.txt`
mit den `[SCENE] Set Source [...]`-Zeilen.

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
