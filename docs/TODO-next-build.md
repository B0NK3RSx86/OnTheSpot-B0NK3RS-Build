# To-do für den nächsten Build (nach 2.0.4)

Vorgemerkt am 11.11.2026.

**Stand 12.11.2026: Alle Punkte in Version 2.1.0 umgesetzt (Deezer-Login gestrichen).** Details in `CHANGELOG-2.1.0.md`. Offen bleibt nur das Messen der Windows-Geschwindigkeit auf einem echten Windows-Rechner und der Test des DJ-Profils in rekordbox 7.

## 1. Vorschau-Funktion in der Suchliste – ✅ erledigt (2.1.0)

- Abspielknopf pro Zeile für eine Hörprobe (meist 30 Sekunden); es spielt immer nur eine Vorschau gleichzeitig.
- Quellen je Dienst:
  - Deezer: Vorschau-Link ist frei in der API enthalten.
  - Apple Music: Vorschau-Links in den Track-Daten.
  - SoundCloud: Stream des Tracks.
  - Tidal / Qobuz: Hörproben teilweise verfügbar, prüfen.
  - Spotify: `preview_url` ist seit Ende 2024 für neue Apps meist leer. Ausweg prüfen: passende Hörprobe über Deezer per ISRC suchen.
- Bei Alben und Playlists: Vorschau des ersten Tracks oder Knopf ausblenden (entscheiden).

## 2. Download und Encoding unter Windows optimieren – ✅ erledigt (2.1.0)

Vorher auf einem echten Windows-Rechner messen, wo die Zeit verloren geht. Kandidaten:

- Die Exe entpackt sich bei jedem Start in einen Temp-Ordner (Onefile). Alternative: Ordner-Version oder Installer, startet deutlich schneller.
- Windows Defender prüft jede Temp- und Zieldatei. Hinweis oder Ausschluss für den Download-Ordner anbieten.
- Temp-Ordner auf dasselbe Laufwerk wie den Zielordner legen, damit Dateien verschoben statt kopiert werden.
- Konvertierung und Tagging in einem ffmpeg-Durchlauf statt zwei.
- Start der ffmpeg-Prozesse unter Windows prüfen (Overhead pro Track).

## 3. Begrenzung der History entfernen – ✅ erledigt (2.1.0)

- Heute: maximal 100 Meldungen (`ui/src/lib/notifications.tsx`), gespeichert im Browser-Speicher.
- Der Browser-Speicher ist auf wenige MB begrenzt. Für eine unbegrenzte History die Meldungen im Backend speichern und in der Ansicht seitenweise nachladen.

## 4. Begrenzung der Event Logs entfernen – ✅ erledigt (2.1.0)

- Heute: Das Backend liefert nur die letzten 100 Zeilen der Logdatei (`/logs` in `api/src/onthespot/main.py`).
- Alle Zeilen verfügbar machen, mit Nachladen beim Scrollen und Filter, damit die Seite bei großen Logs flüssig bleibt.

## 5. ~~Deezer-Login einfügen~~ – gestrichen

Die Anmeldung per ARL ist vorhanden und funktioniert (vom Nutzer am 11.11.2026 getestet).

## 6. Auswahl des Ausgabeformats mit jeweils bester Qualität – ✅ erledigt (2.1.0)

- Heute: zwei Download-Profile in den Settings (MP3 320 kbps, FLAC). Weitere Formate nur über eigene Profile.
- Ziel: gut sichtbare Formatauswahl (z. B. im Such-Dashboard und in der Queue), jedes Format automatisch mit seiner höchsten Qualität:
  - MP3: 320 kbps
  - AAC (.m4a): 256–320 kbps
  - Opus / OGG Vorbis: höchste Stufe
  - FLAC und ALAC: verlustfrei, Bittiefe/Abtastrate der Quelle beibehalten (z. B. 24 bit/96 kHz bei Qobuz oder Tidal)
  - WAV: unkomprimiert
- Zusätzlich die Option „Original (ohne Umwandlung)“: Datei so speichern, wie der Dienst sie liefert. Kein Qualitätsverlust durch erneutes Encodieren und am schnellsten.
- Hinweis in der Oberfläche: Eine verlustbehaftete Quelle (z. B. Spotify-OGG oder SoundCloud-AAC) wird durch FLAC/WAV nicht besser, nur größer.
- Prüfen, dass jede Konvertierung die Quellqualität nicht künstlich hochrechnet und Tags/Cover in jedem Format korrekt geschrieben werden.

### DJ-Voreinstellung (z. B. für rekordbox mit Stems / Track Separation)

Vorkonfiguriertes Profil „DJ (rekordbox)“, damit Stems sauber funktionieren und die Dateien auf allen Pioneer-Playern laufen:

- **Format: AIFF, 16 bit / 44,1 kHz.** AIFF und WAV spielt laut rekordbox-FAQ jedes Pioneer-Gerät ab; AIFF gilt unter DJs als Standard, weil Titel, Interpret und Cover als Tags mitkommen. 44,1/48 kHz läuft überall, 88,2/96 kHz nur auf den neuen Playern (CDJ-3000/-3000X, CDJ-2000NXS2, OPUS-QUAD, XDJ-AZ).
- **Kein MP3 für Stems:** MP3 hat am Anfang eine kleine Encoder-Stille; rekordbox fügt laut FAQ bei Formaten wie MP3 Stille am Anfang ein. Das kann Beatgrid und Stems verschieben.
- **Keine Lautstärke-Normalisierung, keine Effekte, kein Resampling außer auf 44,1 kHz** – die Datei soll klanglich unverändert bleiben.
- **Verlustfreie Quelle bevorzugen** (Deezer, Qobuz, Tidal): Die Stem-Trennung wird mit verlustfreiem Material sauberer. Bei verlustbehafteter Quelle (Spotify, SoundCloud) trotzdem AIFF schreiben, damit kein zweiter Qualitätsverlust durch erneutes Encodieren entsteht; besser als die Quelle wird es dadurch nicht.
- **Tags vollständig:** Titel, Interpret, Album, Jahr, Genre, Cover, ISRC; Dateinamen ohne Sonderzeichen, die USB-Export stören.
- Optional zweites Profil „DJ Hi-Res“: FLAC/AIFF in Quellauflösung bis 96 kHz für CDJ-3000 und ähnliche Geräte.
- Hinweis in der Oberfläche: In rekordbox unter Preferences > Extensions > STEMS „Analyse: Klangqualität priorisieren“ wählen (braucht laut Pioneer einen schnellen Rechner).
- Vor der Umsetzung mit einer aktuellen rekordbox-7-Version testen: Tags/Cover bei AIFF, Stems-Analyse, USB-Export.

Quellen: [rekordbox FAQ v7 (unterstützte Formate je Gerät)](https://rekordbox.com/en/support/faq/v7/), [rekordbox FAQ STEMS](https://rekordbox.com/pt/support/faq/stems-7/)

## 7. Beenden-Button zum Schließen des Programms – ✅ erledigt (2.1.0)

- Heute lässt sich OnTheSpot nur beenden, indem man das Konsolenfenster (Windows) bzw. Terminal-Fenster (Mac) schließt.
- Ziel: Knopf „Beenden“ in der Oberfläche (z. B. unten in der Seitenleiste).
- Ablauf:
  - Laufen noch Downloads, erst nachfragen (Abfrage direkt in der Seite): „Jetzt beenden“ oder „Nach den laufenden Downloads beenden“.
  - Queue ein letztes Mal speichern, Worker sauber stoppen, Programm beenden.
  - Das Konsolenfenster unter Windows schließt sich dabei mit; am Mac auch das Terminal-Fenster schließen.
  - Browser-Tab zeigt danach „OnTheSpot wurde beendet“ statt einer Fehlerseite.
