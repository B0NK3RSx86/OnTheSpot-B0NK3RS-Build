# OnTheSpot 2.1.0 (angepasste Version)

Build vom 12.11.2026. Baut auf 2.0.4 auf.

## Neu

- **Vorschau in der Suchliste:** Abspielknopf auf dem Cover jeder Track-Zeile, immer nur eine Vorschau gleichzeitig.
  - Deezer, Apple Music und Spotify (falls vorhanden): 30-Sekunden-Hörprobe des Dienstes.
  - Spotify ohne Hörprobe, Tidal, Qobuz: dieselbe Aufnahme über die ISRC bzw. Titel/Interpret bei Deezer.
  - SoundCloud, YouTube Music, Bandcamp: 30 Sekunden aus der Mitte des Tracks, von OnTheSpot als MP3 bereitgestellt.
- **Formatauswahl mit bester Qualität** im Such-Dashboard und in der Download-Queue:
  - Original (ohne Umwandlung), MP3 320, AAC 256 (.m4a), Opus 256, OGG Vorbis q10, FLAC, ALAC, WAV, AIFF.
  - **DJ · rekordbox / Stems:** AIFF 16 bit / 44,1 kHz mit ID3-Tags und Cover, mit Dither beim Reduzieren der Bittiefe.
  - **DJ · Hi-Res:** AIFF in Quellauflösung bis 24 bit / 96 kHz.
  - Hinweistext je Format (z. B. dass verlustbehaftete Quellen durch FLAC nicht besser werden).
  - Eigene Profile bleiben erhalten; die neuen Voreinstellungen werden angehängt.
- **History ohne Begrenzung:** gespeichert in einer Datenbank im Programmordner statt im Browser, Suche über alle Einträge, älteres wird beim Scrollen nachgeladen, Datum + Uhrzeit. Die alte Browser-History wird beim ersten Start übernommen.
- **Event Logs ohne Begrenzung:** komplette Logdatei, neueste zuerst, ältere per Knopf/Scrollen, Filter und Suche über das ganze Log, neue Einträge erscheinen live, Tracebacks gehören zum richtigen Eintrag, "Download full log" lädt die Datei. "Clear all logs" funktioniert jetzt (der Endpunkt fehlte).
- **Beenden-Knopf ("Quit")** oben rechts: bei laufenden Downloads Wahl zwischen "Quit now" und "Quit after running downloads"; die Queue wird gespeichert und beim nächsten Start fortgesetzt; danach zeigt der Browser-Tab "OnTheSpot has been closed". Am Mac schließt sich auch das Terminal-Fenster (sofern macOS das erlaubt).

## Schneller

- **Ein ffmpeg-Durchlauf statt drei:** Umwandeln, Tags und Cover in einem Schritt. Gemessen (6-Minuten-Track): FLAC → FLAC etwa 5-mal schneller, DJ-AIFF etwa 2,6-mal schneller. Unter Windows voraussichtlich mehr, weil dort jeder Prozessstart und Dateizugriff teurer ist (auf echtem Windows noch nicht gemessen).
- **Windows-Ordner-Version** zusätzlich zur Einzeldatei: startet ohne Entpacken, Defender prüft nur einmal.

## Korrigiert

- Gleiches Format wurde trotzdem neu encodiert (Zahl wurde mit Text verglichen) → jetzt verlustfreie Kopie, z. B. MP3 320 → MP3.
- Jede Umwandlung erzwang 44,1 kHz, auch bei FLAC → Hi-Res (24/96) bleibt jetzt erhalten.
- Opus bekam kein Cover (ffmpeg kann das bei Opus nicht) → Cover wird jetzt nachträglich eingebettet.

## Gestrichen

- Deezer-Login: Anmeldung per ARL vorhanden und funktioniert.
